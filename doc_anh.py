import os
import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

_OCR_ENGINE: RapidOCR | None = None
_OCR_AVAILABLE: bool | None = None


def _lay_ocr_engine() -> RapidOCR | None:
    global _OCR_ENGINE, _OCR_AVAILABLE
    if _OCR_AVAILABLE is False:
        return None
    if _OCR_ENGINE is None:
        try:
            _OCR_ENGINE = RapidOCR()
            _OCR_AVAILABLE = True
        except Exception:
            _OCR_AVAILABLE = False
            return None
    return _OCR_ENGINE


def _tien_xu_ly_anh(image_bytes: bytes) -> np.ndarray | None:
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        return None

    h, w = img.shape[:2]
    if max(h, w) > 1600:
        scale = 1600 / max(h, w)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)
    img_balanced = cv2.cvtColor(cv2.merge((l_enhanced, a_channel, b_channel)), cv2.COLOR_LAB2BGR)

    gaussian = cv2.GaussianBlur(img_balanced, (0, 0), 2.0)
    sharpened = cv2.addWeighted(img_balanced, 1.5, gaussian, -0.5, 0)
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
        return (
            "[CHE DO MAU - CHUA KHOI TAO DUOC RAPIDOCR]\n"
            "PNY GeForce RTX 4060 8GB XLR8\n"
            "P/N: VCG40608DFXPB1-O\n"
            "S/N: PNY804602019283 MADE IN CHINA"
        )

    anh_sach = _tien_xu_ly_anh(image_bytes)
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
