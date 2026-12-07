import io
import os
import threading
from typing import Any
import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

MAX_OCR_EDGE = 1024
MAX_INPUT_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_INPUT_PIXELS

_OCR_ENGINE: Any = None
_OCR_AVAILABLE: bool | None = None
_OCR_LOCK = threading.Lock()


def _lay_ocr_engine() -> Any:
    global _OCR_ENGINE, _OCR_AVAILABLE
    if _OCR_AVAILABLE is False:
        return None
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_AVAILABLE is False:
            return None
        if _OCR_ENGINE is None:
            try:
                from rapidocr_onnxruntime import RapidOCR

                _OCR_ENGINE = RapidOCR()
                _OCR_AVAILABLE = True
            except Exception:
                _OCR_AVAILABLE = False
                return None
    return _OCR_ENGINE


def _chon_che_do_decode(max_dim: int) -> int:
    if max_dim > MAX_OCR_EDGE * 4:
        return cv2.IMREAD_REDUCED_COLOR_4
    if max_dim > MAX_OCR_EDGE * 2:
        return cv2.IMREAD_REDUCED_COLOR_2
    return cv2.IMREAD_COLOR


def _ghep_nen_neu_trong_suot(image_bytes: bytes) -> bytes:
    """Ảnh nền trong suốt: ghép nền tương phản với chữ, nếu không chữ đen sẽ chìm vào nền đen."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            if "A" not in img.getbands() and "transparency" not in img.info:
                return image_bytes
            if img.width * img.height > MAX_INPUT_PIXELS:
                return image_bytes
            rgba = img.convert("RGBA")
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


def la_che_do_mau(chu_ocr: str) -> bool:
    return chu_ocr.strip().startswith("[CHE DO MAU")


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

    engine = _lay_ocr_engine()
    if engine is None:
        raise EnvironmentError(
            "Chưa khởi tạo được RapidOCR. Hãy chạy: pip install -r requirements.txt (Python 3.10-3.12)."
        )

    anh_sach = _tien_xu_ly_anh(_ghep_nen_neu_trong_suot(image_bytes))
    if anh_sach is None:
        return ""

    result, _ = engine(anh_sach)
    if not result:
        return ""

    cac_dong: list[str] = []
    for item in result:
        if len(item) >= 2:
            text = str(item[1]).strip()
            score = float(item[2]) if len(item) >= 3 else 1.0
            if text and score >= 0.25:
                cac_dong.append(text)

    return "\n".join(cac_dong)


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
