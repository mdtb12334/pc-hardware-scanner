import os
import shutil
import sys
import time
from pathlib import Path
from typing import Callable

from PIL import Image, UnidentifiedImageError

from benchmark_common import (
    IMAGES_DIR,
    OUTPUT_DIR,
    ROOT,
    TOOLS_DIR,
    cer,
    class_only_error,
    labels_complete_for_ocr,
    load_env_without_echo,
    normalize_key,
    prepare_output,
    raw_text_path,
    read_labels,
    write_csv,
    write_summary_and_notes,
    update_environment_report,
)

sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


TOOL_NAMES = [
    "Azure Read API",
    "Google Cloud Vision",
    "Tesseract",
    "PaddleOCR",
    "Amazon Textract",
    "RapidOCR (ứng dụng)",
]


def valid_image_bytes(path: Path) -> bytes:
    with Image.open(path) as image:
        image.verify()
    return path.read_bytes()


def configure_tools() -> dict[str, tuple[Callable[[Path], str] | None, str]]:
    load_env_without_echo()
    tools: dict[str, tuple[Callable[[Path], str] | None, str]] = {}

    endpoint = os.environ.get("AZURE_VISION_ENDPOINT", "").strip()
    azure_key = os.environ.get("AZURE_VISION_KEY", "").strip()
    if not endpoint or not azure_key:
        tools["Azure Read API"] = (None, "thiếu AZURE_VISION_ENDPOINT hoặc AZURE_VISION_KEY")
    else:
        try:
            import requests

            def azure_read(path: Path) -> str:
                url = endpoint.rstrip("/") + "/vision/v3.2/read/analyze"
                response = requests.post(
                    url,
                    params={"language": "en", "pages": "1"},
                    headers={"Ocp-Apim-Subscription-Key": azure_key, "Content-Type": "application/octet-stream"},
                    data=valid_image_bytes(path),
                    timeout=45,
                )
                response.raise_for_status()
                operation = response.headers.get("Operation-Location")
                if not operation:
                    return ""
                result = {}
                for _ in range(45):
                    poll = requests.get(
                        operation,
                        headers={"Ocp-Apim-Subscription-Key": azure_key},
                        timeout=15,
                    )
                    poll.raise_for_status()
                    result = poll.json()
                    if result.get("status") in {"succeeded", "failed"}:
                        break
                    time.sleep(1)
                lines = []
                for page in result.get("analyzeResult", {}).get("readResults", []):
                    for line in page.get("lines", []):
                        if line.get("text"):
                            lines.append(line["text"])
                return "\n".join(lines)

            tools["Azure Read API"] = (azure_read, "")
        except Exception as exc:
            tools["Azure Read API"] = (None, f"thiếu thư viện/khởi tạo lỗi {class_only_error(exc)}")

    credential_file = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not credential_file:
        tools["Google Cloud Vision"] = (None, "thiếu GOOGLE_APPLICATION_CREDENTIALS")
    elif not Path(credential_file).is_file():
        tools["Google Cloud Vision"] = (None, "GOOGLE_APPLICATION_CREDENTIALS không trỏ tới file tồn tại")
    else:
        try:
            from google.cloud import vision

            client = vision.ImageAnnotatorClient()

            def google_vision(path: Path) -> str:
                image = vision.Image(content=valid_image_bytes(path))
                response = client.document_text_detection(image=image)
                if response.error.message:
                    raise RuntimeError("Google Cloud Vision API trả lỗi")
                return response.full_text_annotation.text or ""

            tools["Google Cloud Vision"] = (google_vision, "")
        except Exception as exc:
            tools["Google Cloud Vision"] = (
                None,
                f"cài google-cloud-vision hoặc kiểm tra credentials; lỗi {class_only_error(exc)}",
            )

    try:
        import pytesseract

        tesseract_cmd = os.environ.get("TESSERACT_CMD", "").strip() or shutil.which("tesseract")
        if not tesseract_cmd or not Path(tesseract_cmd).is_file():
            tools["Tesseract"] = (
                None,
                "không tìm thấy tesseract.exe; cài Tesseract OCR cho Windows rồi thêm vào PATH "
                "hoặc đặt TESSERACT_CMD",
            )
        else:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            tools["Tesseract"] = (
                lambda path: pytesseract.image_to_string(Image.open(path), lang="eng"),
                "",
            )
    except Exception as exc:
        tools["Tesseract"] = (None, f"thiếu pytesseract hoặc khởi tạo lỗi {class_only_error(exc)}")

    try:
        from paddleocr import PaddleOCR

        try:
            paddle = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        except TypeError:
            paddle = PaddleOCR(use_angle_cls=True, lang="en")

        def paddle_ocr(path: Path) -> str:
            result = paddle.ocr(str(path), cls=True)
            found = []

            def visit(value):
                if isinstance(value, (list, tuple)):
                    if len(value) >= 2 and isinstance(value[1], (list, tuple)) and value[1] and isinstance(value[1][0], str):
                        found.append(value[1][0])
                    else:
                        for item in value:
                            visit(item)

            visit(result)
            return "\n".join(found)

        tools["PaddleOCR"] = (paddle_ocr, "")
    except Exception as exc:
        tools["PaddleOCR"] = (
            None,
            f"cài paddleocr và paddlepaddle phù hợp Windows; lỗi {class_only_error(exc)}",
        )

    aws_access = os.environ.get("AWS_ACCESS_KEY_ID", "").strip()
    aws_secret = os.environ.get("AWS_SECRET_ACCESS_KEY", "").strip()
    aws_region = os.environ.get("AWS_REGION", "").strip()
    if not aws_access or not aws_secret or not aws_region:
        tools["Amazon Textract"] = (
            None,
            "thiếu một trong các biến AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION",
        )
    else:
        try:
            import boto3

            textract = boto3.client(
                "textract",
                region_name=aws_region,
                aws_access_key_id=aws_access,
                aws_secret_access_key=aws_secret,
            )

            def amazon_textract(path: Path) -> str:
                response = textract.detect_document_text(Document={"Bytes": valid_image_bytes(path)})
                return "\n".join(
                    block.get("Text", "")
                    for block in response.get("Blocks", [])
                    if block.get("BlockType") == "LINE" and block.get("Text")
                )

            tools["Amazon Textract"] = (amazon_textract, "")
        except Exception as exc:
            tools["Amazon Textract"] = (
                None,
                f"cài boto3 hoặc kiểm tra cấu hình AWS; lỗi {class_only_error(exc)}",
            )

    try:
        from doc_anh import doc_chu

        tools["RapidOCR (ứng dụng)"] = (lambda path: doc_chu(str(path)), "")
    except Exception as exc:
        tools["RapidOCR (ứng dụng)"] = (None, f"không nạp được hàm ứng dụng: {class_only_error(exc)}")

    return tools


def main() -> int:
    prepare_output()
    labels = read_labels()
    images = [
        row for row in labels
        if row.get("ten_anh") and (IMAGES_DIR / row["ten_anh"]).is_file()
    ]
    tools = configure_tools()
    metrics_available = labels_complete_for_ocr(labels)
    if not metrics_available:
        print("Ground truth OCR chưa đầy đủ; chữ và thời gian vẫn có thể thu, CER/code-rate sẽ để trống.")

    rows = []
    for tool_name in TOOL_NAMES:
        runner, reason = tools.get(tool_name, (None, "cấu hình công cụ chưa có"))
        if runner is None:
            for label in labels:
                rows.append({
                    "ten_anh": label.get("ten_anh", ""),
                    "cong_cu": tool_name,
                    "trang_thai": f"BỎ QUA: {reason}",
                    "chu_ocr_raw": "",
                    "duong_dan_raw": "",
                    "cer": "",
                    "ma_dung_chinh_xac": "",
                    "ma_dung_partial90": "",
                    "thoi_gian_giay": "",
                    "loi": reason,
                })
            continue

        if images:
            try:
                runner(IMAGES_DIR / images[0]["ten_anh"])
            except Exception as exc:
                reason = f"warm-up lỗi {class_only_error(exc)}"
                for label in labels:
                    rows.append({
                        "ten_anh": label.get("ten_anh", ""),
                        "cong_cu": tool_name,
                        "trang_thai": f"BỎ QUA: {reason}",
                        "chu_ocr_raw": "",
                        "duong_dan_raw": "",
                        "cer": "",
                        "ma_dung_chinh_xac": "",
                        "ma_dung_partial90": "",
                        "thoi_gian_giay": "",
                        "loi": reason,
                    })
                continue

        try:
            from rapidfuzz.fuzz import partial_ratio
        except Exception:
            partial_ratio = None

        for label in labels:
            image_path = IMAGES_DIR / label["ten_anh"]
            if not image_path.is_file():
                rows.append({
                    "ten_anh": label["ten_anh"],
                    "cong_cu": tool_name,
                    "trang_thai": "BỎ QUA: ảnh không tồn tại",
                    "chu_ocr_raw": "",
                    "duong_dan_raw": "",
                    "cer": "",
                    "ma_dung_chinh_xac": "",
                    "ma_dung_partial90": "",
                    "thoi_gian_giay": "",
                    "loi": "ảnh không tồn tại",
                })
                continue
            try:
                start = time.perf_counter()
                text = runner(image_path) or ""
                elapsed = time.perf_counter() - start
                raw_path = raw_text_path(tool_name, label["ten_anh"])
                raw_path.write_text(text, encoding="utf-8")
                has_text = label.get("co_nhan") == "1"
                expected_text = label.get("van_ban_chuan", "")
                expected_code = label.get("ma_dung", "")
                target_key = normalize_key(expected_code) if expected_code.upper() != "NONE" else ""
                hypothesis_key = normalize_key(text)
                fuzzy = ""
                if target_key and partial_ratio is not None:
                    fuzzy = int(partial_ratio(target_key, hypothesis_key) >= 90)
                rows.append({
                    "ten_anh": label["ten_anh"],
                    "cong_cu": tool_name,
                    "trang_thai": "OK",
                    "chu_ocr_raw": text,
                    "duong_dan_raw": str(raw_path.relative_to(TOOLS_DIR)),
                    "cer": cer(expected_text, text) if metrics_available and has_text and expected_text else "",
                    "ma_dung_chinh_xac": (
                        int(bool(target_key and target_key in hypothesis_key))
                        if metrics_available and target_key else ""
                    ),
                    "ma_dung_partial90": (
                        int(bool(fuzzy))
                        if metrics_available and fuzzy != "" else ""
                    ),
                    "thoi_gian_giay": f"{elapsed:.6f}",
                    "loi": "",
                })
            except Exception as exc:
                rows.append({
                    "ten_anh": label["ten_anh"],
                    "cong_cu": tool_name,
                    "trang_thai": f"LỖI: {class_only_error(exc)}",
                    "chu_ocr_raw": "",
                    "duong_dan_raw": "",
                    "cer": "",
                    "ma_dung_chinh_xac": "",
                    "ma_dung_partial90": "",
                    "thoi_gian_giay": "",
                    "loi": class_only_error(exc),
                })

    write_csv(
        OUTPUT_DIR / "chi_tiet_ocr.csv",
        ["ten_anh", "cong_cu", "trang_thai", "chu_ocr_raw", "duong_dan_raw", "cer",
         "ma_dung_chinh_xac", "ma_dung_partial90", "thoi_gian_giay", "loi"],
        rows,
    )
    update_environment_report()
    write_summary_and_notes()
    print(f"Đã ghi {OUTPUT_DIR / 'chi_tiet_ocr.csv'}")
    print(f"Đã ghi chữ OCR thô trong {OUTPUT_DIR / 'ocr_raw'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
