import asyncio
import functools
import io
import logging
import os
import threading
import time
from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from doc_anh import MAX_INPUT_PIXELS, doc_chu
from kho_du_lieu import tra_cuu
from loc_ma import rut_trich_keywords_kwe, tim_ma, tim_so_hieu_hien_thi
from thong_tin_web import tim_thong_tin_web
from tim_kiem_google import tao_link_google_search

load_dotenv()
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())
LOGGER = logging.getLogger("pc-hardware-scanner")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
INDEX_HTML_PATH = os.path.join(STATIC_DIR, "index.html")
MANIFEST_JSON_PATH = os.path.join(STATIC_DIR, "manifest.json")
SW_JS_PATH = os.path.join(STATIC_DIR, "sw.js")


def _lay_gioi_han_mb() -> int:
    try:
        return max(1, int(os.environ.get("MAX_IMAGE_SIZE_MB", "8")))
    except ValueError:
        return 8


MAX_IMAGE_SIZE_MB = _lay_gioi_han_mb()
MAX_IMAGE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024
MAX_IMAGE_PIXELS = MAX_INPUT_PIXELS
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
UPLOAD_CHUNK_SIZE = 1024 * 1024
MAX_MISSING_KEYWORDS = 100
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
_OCR_SEMAPHORE = asyncio.Semaphore(1)

_STATS_LOCK = threading.Lock()
_STATS = {
    "tong_luot_quet": 0,
    "tong_thoi_gian_ms": 0.0,
    "tu_khoa_chua_co_trong_kho": [],
}


def _lay_allowed_origins() -> list[str]:
    raw = os.environ.get("ALLOWED_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["*"]


@functools.lru_cache(maxsize=256)
def _tra_cuu_co_cache(ma_chuan: str) -> dict[str, str] | None:
    """Cache kết quả tra cứu kho.json theo mã linh kiện đã chuẩn hóa."""
    return tra_cuu(ma_chuan)


def _chuan_hoa_ma(ma: str | None) -> str | None:
    if not ma or not isinstance(ma, str):
        return None
    ma_chuan = ma.strip().upper()
    return ma_chuan or None


def _ghi_nhan_thong_ke(elapsed_ms: float, thong_tin_kho: dict[str, str] | None, ma_linh_kien: str | None, keywords_kwe: list[str]) -> None:
    with _STATS_LOCK:
        _STATS["tong_luot_quet"] += 1
        _STATS["tong_thoi_gian_ms"] += elapsed_ms
        if thong_tin_kho is None:
            ung_vien = [ma_linh_kien] if ma_linh_kien else []
            ung_vien.extend(keywords_kwe or [])
            ds_hien_tai: list[str] = _STATS["tu_khoa_chua_co_trong_kho"]
            for item in ung_vien:
                kw = str(item).strip()
                if kw and kw not in ds_hien_tai and len(ds_hien_tai) < MAX_MISSING_KEYWORDS:
                    ds_hien_tai.append(kw)

app = FastAPI(title="Hệ thống Nhận diện Linh kiện AI (RapidOCR + Domain-aware KWE + Regex + RapidFuzz)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_lay_allowed_origins(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def allow_root_service_worker_scope(request, call_next):
    response = await call_next(request)
    if request.url.path == "/static/sw.js":
        response.headers["Service-Worker-Allowed"] = "/"
    return response


os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


async def _doc_file_co_gioi_han(file: UploadFile, max_bytes: int) -> bytes:
    """Đọc tệp tải lên theo từng đoạn và dừng sớm nếu vượt quá giới hạn RAM."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(UPLOAD_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise OverflowError(f"Ảnh vượt quá dung lượng tối đa cho phép ({MAX_IMAGE_SIZE_MB} MB).")
        chunks.append(chunk)
    return b"".join(chunks)


def _kiem_tra_anh_hop_le(image_bytes: bytes) -> tuple[bool, str | None]:
    """Xác thực định dạng (JPG/PNG/WEBP), header và độ phân giải ảnh bằng Pillow."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                return False, "Chỉ hỗ trợ định dạng ảnh JPG, PNG hoặc WEBP."
            w, h = img.size
            if w <= 0 or h <= 0:
                return False, "Kích thước ảnh không hợp lệ."
            if w * h > MAX_IMAGE_PIXELS:
                return False, f"Độ phân giải ảnh vượt quá giới hạn cho phép ({MAX_IMAGE_PIXELS // 1_000_000} MP)."
            img.verify()
        return True, None
    except Image.DecompressionBombError:
        return False, f"Độ phân giải ảnh vượt quá giới hạn cho phép ({MAX_IMAGE_PIXELS // 1_000_000} MP)."
    except (UnidentifiedImageError, OSError, ValueError):
        return False, "Vui lòng tải lên tệp hình ảnh hợp lệ."


@app.get("/")
async def trang_chu():
    if not os.path.isfile(INDEX_HTML_PATH):
        return JSONResponse(
            status_code=404,
            content={"thanh_cong": False, "detail": "Không tìm thấy giao diện static/index.html."},
        )
    return FileResponse(INDEX_HTML_PATH)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/manifest.json")
async def manifest_json():
    if not os.path.isfile(MANIFEST_JSON_PATH):
        return JSONResponse(status_code=404, content={"detail": "Không tìm thấy static/manifest.json."})
    return FileResponse(MANIFEST_JSON_PATH, media_type="application/manifest+json")


@app.get("/sw.js")
async def service_worker_js():
    if not os.path.isfile(SW_JS_PATH):
        return JSONResponse(status_code=404, content={"detail": "Không tìm thấy static/sw.js."})
    return FileResponse(SW_JS_PATH, media_type="application/javascript")


@app.get("/stats")
async def thong_ke():
    with _STATS_LOCK:
        tong = _STATS["tong_luot_quet"]
        tb_ms = round(_STATS["tong_thoi_gian_ms"] / tong, 2) if tong > 0 else 0.0
        chua_co = list(_STATS["tu_khoa_chua_co_trong_kho"])
    return {
        "tong_luot_quet": tong,
        "thoi_gian_xu_ly_tb_ms": tb_ms,
        "tu_khoa_chua_co_trong_kho": chua_co,
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    content_type = (file.content_type or "").lower().strip()
    if content_type and not content_type.startswith("image/") and content_type != "application/octet-stream":
        return JSONResponse(
            status_code=400,
            content={"thanh_cong": False, "detail": "Định dạng tệp không hợp lệ. Vui lòng tải lên tệp hình ảnh."},
        )

    try:
        image_bytes = await _doc_file_co_gioi_han(file, MAX_IMAGE_BYTES)
    except OverflowError as exc:
        return JSONResponse(
            status_code=413,
            content={"thanh_cong": False, "detail": str(exc)},
        )
    except Exception as exc:
        return JSONResponse(
            status_code=400,
            content={"thanh_cong": False, "detail": f"Không thể đọc tệp tải lên: {str(exc)}"},
        )

    if not image_bytes:
        return JSONResponse(
            status_code=400,
            content={"thanh_cong": False, "detail": "Tệp ảnh trống hoặc không hợp lệ."},
        )

    hop_le, ly_do_loi = _kiem_tra_anh_hop_le(image_bytes)
    if not hop_le:
        status_code = 413 if ly_do_loi and "vượt quá" in ly_do_loi else 400
        return JSONResponse(
            status_code=status_code,
            content={"thanh_cong": False, "detail": ly_do_loi},
        )

    bat_dau = time.perf_counter()
    try:
        async with _OCR_SEMAPHORE:
            chu_ocr_raw = await run_in_threadpool(doc_chu, image_bytes)
        chu_ocr = chu_ocr_raw if isinstance(chu_ocr_raw, str) else str(chu_ocr_raw or "")

        if not chu_ocr.strip():
            elapsed_ms = (time.perf_counter() - bat_dau) * 1000.0
            _ghi_nhan_thong_ke(elapsed_ms, None, None, [])
            return {
                "thanh_cong": False,
                "che_do_mau": False,
                "chu_tho_ocr": "",
                "ma_linh_kien": None,
                "keywords_kwe": [],
                "cau_truy_van_google": "",
                "google_search_url": "https://www.google.com",
                "du_lieu_kho": None,
                "du_lieu_web": None,
                "thong_bao": "Không đọc được chữ nào từ ảnh. Vui lòng thử ảnh rõ nét và đủ sáng hơn.",
            }

        # Bước 2: Lọc mã linh kiện và rút trích từ khóa kỹ thuật
        ma_khop = tim_ma(chu_ocr)
        ma_chuan = _chuan_hoa_ma(ma_khop)
        keywords_kwe = rut_trich_keywords_kwe(chu_ocr, top_k=3)

        # Bước 3: Tra cứu kho dữ liệu nội bộ (có cache), tìm thông tin web & tạo truy vấn Google Search
        thong_tin_kho = _tra_cuu_co_cache(ma_chuan) if ma_chuan else None
        ma_linh_kien = (
            thong_tin_kho["ma_linh_kien"]
            if thong_tin_kho
            else (ma_khop or tim_so_hieu_hien_thi(chu_ocr))
        )
        cau_truy_van, google_search_url = tao_link_google_search(keywords_kwe)

        thong_tin_web = None
        if thong_tin_kho is None:
            try:
                thong_tin_web = await run_in_threadpool(tim_thong_tin_web, keywords_kwe, chu_ocr)
            except Exception as exc:
                LOGGER.warning("Tim thong tin web that bai: %s", type(exc).__name__)

        elapsed_ms = (time.perf_counter() - bat_dau) * 1000.0
        _ghi_nhan_thong_ke(elapsed_ms, thong_tin_kho, ma_chuan or ma_linh_kien, keywords_kwe)

        co_ket_qua = bool(thong_tin_kho or keywords_kwe or cau_truy_van)

        if thong_tin_kho is None and ma_linh_kien:
            thong_bao = f"Đã nhận diện mã '{ma_linh_kien}' nhưng chưa có trong kho dữ liệu nội bộ."
        elif thong_tin_kho is None and co_ket_qua:
            thong_bao = "Không tìm thấy mã linh kiện khớp trong kho nội bộ; đã tạo từ khóa Google Search."
        elif not co_ket_qua:
            thong_bao = "Không rút trích được từ khóa kỹ thuật hoặc mã linh kiện nào từ ảnh."
        else:
            thong_bao = ""

        return {
            "thanh_cong": co_ket_qua,
            "che_do_mau": False,
            "chu_tho_ocr": chu_ocr,
            "ma_linh_kien": ma_linh_kien,
            "ten_linh_kien": thong_tin_kho["ten_goi"] if thong_tin_kho else (
                f"Card đồ họa {ma_linh_kien}" if ma_linh_kien and ma_linh_kien.upper().startswith(("RTX", "GTX", "RX"))
                else (f"Vi xử lý {ma_linh_kien}" if ma_linh_kien and ma_linh_kien.upper().startswith(("I5-", "I7-", "I9-", "RYZEN"))
                      else (ma_linh_kien or ""))
            ),
            "keywords_kwe": keywords_kwe,
            "cau_truy_van_google": cau_truy_van,
            "google_search_url": google_search_url,
            "du_lieu_kho": thong_tin_kho,
            "du_lieu_web": thong_tin_web,
            "thong_bao": thong_bao,
        }

    except (ValueError, TypeError) as exc:
        return JSONResponse(
            status_code=400,
            content={"thanh_cong": False, "detail": f"Dữ liệu đầu vào không hợp lệ: {str(exc)}"},
        )
    except EnvironmentError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "thanh_cong": False,
                "detail": f"Lỗi môi trường khi khởi tạo RapidOCR: {str(exc)}",
            },
        )
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"thanh_cong": False, "detail": f"Lỗi xử lý hệ thống: {str(exc)}"},
        )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    reload_enabled = os.environ.get("UVICORN_RELOAD", "false").lower() == "true"
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=reload_enabled)