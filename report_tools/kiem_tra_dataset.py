import csv
import sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from benchmark_common import (
    IMAGES_DIR,
    LABELS_PATH,
    OUTPUT_DIR,
    REQUIRED_LABEL_COLUMNS,
    class_only_error,
    prepare_output,
    read_labels,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def create_label_template(image_names: list[str]) -> None:
    LABELS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LABELS_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(REQUIRED_LABEL_COLUMNS))
        writer.writeheader()
        for name in image_names:
            writer.writerow({
                "ten_anh": name,
                "loai": "",
                "co_nhan": "",
                "van_ban_chuan": "",
                "tu_khoa_chuan": "",
                "ma_dung": "",
            })


def main() -> int:
    prepare_output()
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    image_paths = sorted(p for p in IMAGES_DIR.iterdir() if p.is_file())
    supported = [p for p in image_paths if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}]
    if not LABELS_PATH.exists():
        create_label_template([p.name for p in supported])
        print(f"Tạo nhãn mẫu: {LABELS_PATH}")

    labels = read_labels()
    labels_by_name = {row["ten_anh"]: row for row in labels if row["ten_anh"]}
    image_names = {p.name for p in supported}
    missing_rows = sorted(image_names - set(labels_by_name))
    label_without_image = sorted(set(labels_by_name) - image_names)
    corrupt: list[str] = []
    sizes: list[tuple[str, str]] = []

    for path in supported:
        try:
            with Image.open(path) as image:
                width, height = image.size
                image.verify()
            sizes.append((path.name, f"{width}x{height}"))
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ) as exc:
            corrupt.append(f"{path.name} ({class_only_error(exc)})")
            sizes.append((path.name, "không đọc được"))

    empty_ground_truth = []
    for row in labels:
        absent = [field for field in REQUIRED_LABEL_COLUMNS[1:] if not row.get(field)]
        if absent:
            empty_ground_truth.append(f"{row.get('ten_anh') or '(tên trống)'}: {', '.join(absent)}")

    zero_ocr_suspicions: list[str] = []
    rapidocr_errors: list[str] = []
    labels_to_check = [row for row in labels if row.get("co_nhan") == "1" and row.get("ten_anh") in image_names]
    rapidocr_status = "không cần chạy: chưa có nhãn co_nhan=1"
    if labels_to_check:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            from doc_anh import doc_chu

            for row in labels_to_check:
                try:
                    text = doc_chu(str(IMAGES_DIR / row["ten_anh"]))
                    if not text.strip():
                        zero_ocr_suspicions.append(row["ten_anh"])
                except Exception as exc:
                    rapidocr_errors.append(f"{row['ten_anh']} ({class_only_error(exc)})")
            rapidocr_status = (
                f"đã thử {len(labels_to_check)} ảnh co_nhan=1; "
                f"lỗi {len(rapidocr_errors)}"
            )
        except Exception as exc:
            rapidocr_status = f"không chạy được: {class_only_error(exc)}"

    report = [
        "# Kiểm tra dataset",
        "",
        f"- Ảnh trong thư mục: **{len(supported)}**",
        f"- Dòng nhãn trong CSV: **{len(labels)}**",
        f"- RapidOCR: {rapidocr_status}",
        "",
        "## Ảnh thiếu dòng nhãn",
        *([f"- {name}" for name in missing_rows] or ["- Không có."]),
        "",
        "## Dòng labels.csv không có ảnh tương ứng",
        *([f"- {name}" for name in label_without_image] or ["- Không có."]),
        "",
        "## Ảnh lỗi/không đọc được",
        *([f"- {item}" for item in corrupt] or ["- Không có."]),
        "",
        "## Độ phân giải",
        *([f"- `{name}`: {resolution}" for name, resolution in sizes] or ["- Chưa có ảnh."]),
        "",
        "## Nghi ngờ nhãn sai: co_nhan=1 nhưng RapidOCR trả 0 ký tự",
        *([f"- {name}" for name in zero_ocr_suspicions] or ["- Không phát hiện trong các ảnh đã kiểm tra."]),
        "",
        "## Ảnh RapidOCR không chạy được",
        *([f"- {item}" for item in rapidocr_errors] or ["- Không có."]),
        "",
        "## Trường ground truth còn trống",
        *([f"- {item}" for item in empty_ground_truth] or ["- Không có."]),
        "",
    ]
    path = OUTPUT_DIR / "kiem_tra_dataset.md"
    path.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    print(f"\nĐã ghi: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
