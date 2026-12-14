import io
import os
import shutil
import threading
from typing import Any
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_OCR_EDGE = 1024
MAX_INPUT_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_INPUT_PIXELS

_OCR_ENGINE: Any = None
_OCR_LOCK = threading.Lock()


def _lay_ocr_engine() -> Any:
    global _OCR_ENGINE
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is None:
            try:
                from rapidocr_onnxruntime import RapidOCR

                # Giảm RAM và thời gian xử lý cho Render gói free (512 MB)
                try:
                    _OCR_ENGINE = RapidOCR(rec_batch_num=1, det_limit_type="max", det_limit_side_len=960)
                except Exception:
                    # RapidOCR bản cũ (Python 3.13) không nhận cấu hình trên
                    _OCR_ENGINE = RapidOCR()
            except Exception as exc:
                print(f"[CẢNH BÁO] Không khởi tạo được RapidOCR: {exc}", flush=True)
                return None
    return _OCR_ENGINE


def _chon_che_do_decode(max_dim: int) -> int:
    if max_dim > MAX_OCR_EDGE * 4:
        return cv2.IMREAD_REDUCED_COLOR_4
    if max_dim > MAX_OCR_EDGE * 2:
        return cv2.IMREAD_REDUCED_COLOR_2
    return cv2.IMREAD_COLOR


def _ghep_nen_neu_trong_suot(image_bytes: bytes) -> bytes:
    """Ảnh nền trong suốt: xoay đúng chiều EXIF rồi ghép nền tương phản để chữ không chìm."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            if "A" not in img.getbands() and "transparency" not in img.info:
                return image_bytes
            if img.width * img.height > MAX_INPUT_PIXELS:
                return image_bytes
            img_upright = ImageOps.exif_transpose(img)
            rgba = img_upright.convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return image_bytes

    rgba.thumbnail((MAX_OCR_EDGE * 2, MAX_OCR_EDGE * 2))
    alpha = np.asarray(rgba.getchannel("A"))
    if alpha.min() == 255:
        return image_bytes
    phan_ve = np.asarray(rgba.convert("L"))[alpha > 128]
    nen_sang = phan_ve.size == 0 or phan_ve.mean() < 128
    nen = Image.new("RGBA", rgba.size, (255, 255, 255, 255) if nen_sang else (0, 0, 0, 255))
    nen.alpha_composite(rgba)
    buf = io.BytesIO()
    nen.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _tien_xu_ly_anh(image_bytes: bytes) -> np.ndarray | None:
    try:
        with Image.open(io.BytesIO(image_bytes)) as pil_img:
            w_orig, h_orig = pil_img.size
    except Image.DecompressionBombError as exc:
        raise ValueError(f"Ảnh vượt quá giới hạn kích thước cho phép ({MAX_INPUT_PIXELS:,} pixels).") from exc
    except (UnidentifiedImageError, OSError, ValueError):
        return None

    if w_orig <= 0 or h_orig <= 0 or (w_orig * h_orig) > MAX_INPUT_PIXELS:
        raise ValueError(f"Ảnh vượt quá giới hạn độ phân giải tối đa ({MAX_INPUT_PIXELS:,} pixels).")

    nparr = np.frombuffer(image_bytes, np.uint8)
    decode_flag = _chon_che_do_decode(max(w_orig, h_orig))
    img = cv2.imdecode(nparr, decode_flag)
    if img is None and decode_flag != cv2.IMREAD_COLOR:
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    del nparr
    if img is None:
        return None

    h, w = img.shape[:2]
    if max(h, w) > MAX_OCR_EDGE:
        scale = MAX_OCR_EDGE / max(h, w)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)
    img_balanced = cv2.cvtColor(cv2.merge((l_enhanced, a_channel, b_channel)), cv2.COLOR_LAB2BGR)
    del img, lab, l_channel, a_channel, b_channel, l_enhanced

    gaussian = cv2.GaussianBlur(img_balanced, (0, 0), 2.0)
    sharpened = cv2.addWeighted(img_balanced, 1.5, gaussian, -0.5, 0)
    del img_balanced, gaussian
    return sharpened


def _sap_xep_ket_qua_ocr(result: list[Any]) -> list[str]:
    """Lọc độ tin cậy >= 0.25 và sắp xếp các vùng chữ theo thứ tự đọc tự nhiên (trên xuống dưới, trái sang phải)."""
    hop_chu: list[tuple[float, float, float, str]] = []
    khong_toa_do: list[str] = []

    for item in result:
        if len(item) < 2:
            continue
        text = str(item[1]).strip()
        score = float(item[2]) if len(item) >= 3 else 1.0
        if not text or score < 0.25:
            continue
        box = item[0]
        try:
            xs = [float(pt[0]) for pt in box]
            ys = [float(pt[1]) for pt in box]
            y_center = (min(ys) + max(ys)) / 2.0
            x_left = min(xs)
            height = max(1.0, max(ys) - min(ys))
            hop_chu.append((y_center, x_left, height, text))
        except (TypeError, ValueError, IndexError):
            khong_toa_do.append(text)

    if not hop_chu:
        return khong_toa_do

    hop_chu.sort(key=lambda b: (b[0], b[1]))
    cac_hang: list[list[tuple[float, float, float, str]]] = []
    for box in hop_chu:
        if not cac_hang:
            cac_hang.append([box])
            continue
        hang_cuoi = cac_hang[-1]
        y_tb = sum(b[0] for b in hang_cuoi) / len(hang_cuoi)
        h_tb = sum(b[2] for b in hang_cuoi) / len(hang_cuoi)
        if abs(box[0] - y_tb) <= max(h_tb * 0.55, 8.0):
            hang_cuoi.append(box)
        else:
            cac_hang.append([box])

    cac_dong: list[str] = []
    for hang in cac_hang:
        hang.sort(key=lambda b: b[1])
        cac_dong.append(" ".join(b[3] for b in hang))
    cac_dong.extend(khong_toa_do)
    return cac_dong


def doc_chu(anh: bytes | str) -> str:
    if isinstance(anh, str):
        if not os.path.exists(anh):
            raise FileNotFoundError(f"Không tìm thấy tệp ảnh: {anh}")
        with open(anh, "rb") as f:
            image_bytes = f.read()
    elif isinstance(anh, bytes):
        image_bytes = anh
    else:
        raise TypeError("Đầu vào của doc_chu() phải là bytes hoặc đường dẫn str.")

    anh_sach = _tien_xu_ly_anh(_ghep_nen_neu_trong_suot(image_bytes))
    if anh_sach is None:
        return ""

    tesseract_cmd = os.environ.get("TESSERACT_CMD", "").strip()
    if not tesseract_cmd:
        tesseract_cmd = shutil.which("tesseract")
    if tesseract_cmd and os.path.isfile(tesseract_cmd):
        try:
            import pytesseract

            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            text = pytesseract.image_to_string(anh_sach, lang="eng")
            normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip())
            if normalized:
                return normalized
        except Exception as exc:
            print(f"[CẢNH BÁO] Tesseract lỗi, fallback RapidOCR: {type(exc).__name__}", flush=True)

    engine = _lay_ocr_engine()
    if engine is None:
        raise EnvironmentError(
            "Chưa khởi tạo được OCR. Cài RapidOCR hoặc Tesseract theo requirements/README."
        )

    result, _ = engine(anh_sach)
    if not result:
        return ""

    return "\n".join(_sap_xep_ket_qua_ocr(result))


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Cách dùng: python doc_anh.py <ảnh 1> [ảnh 2] ...")
    for duong_dan in sys.argv[1:]:
        print(f"=== {duong_dan} ===")
        try:
            print(doc_chu(duong_dan) or "(không đọc được chữ)")
        except Exception as exc:
            print(f"LỖI: {exc}")