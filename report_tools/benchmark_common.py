import csv
import os
import platform
import re
import statistics
import sys
import unicodedata
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "report_tools"
configured_dataset_dir = os.environ.get("REPORT_DATASET_DIR", "").strip()
DATASET_DIR = Path(configured_dataset_dir) if configured_dataset_dir else TOOLS_DIR / "dataset"
if not DATASET_DIR.is_absolute():
    DATASET_DIR = ROOT / DATASET_DIR
DATASET_DIR = DATASET_DIR.resolve()
IMAGES_DIR = DATASET_DIR / "images"
LABELS_PATH = DATASET_DIR / "labels.csv"
OUTPUT_DIR = TOOLS_DIR / "output"
OCR_RAW_DIR = OUTPUT_DIR / "ocr_raw"

REQUIRED_LABEL_COLUMNS = (
    "ten_anh",
    "loai",
    "co_nhan",
    "van_ban_chuan",
    "tu_khoa_chuan",
    "ma_dung",
)


def load_env_without_echo() -> None:
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            item = line.strip()
            if not item or item.startswith("#") or "=" not in item:
                continue
            name, value = item.split("=", 1)
            name = name.strip()
            value = value.strip().strip("\"'")
            if name and name not in os.environ:
                os.environ[name] = value
    except OSError:
        return


def prepare_output() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OCR_RAW_DIR.mkdir(parents=True, exist_ok=True)


def read_labels() -> list[dict[str, str]]:
    if not LABELS_PATH.is_file():
        return []
    with LABELS_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or any(c not in reader.fieldnames for c in REQUIRED_LABEL_COLUMNS):
            raise ValueError(f"{LABELS_PATH} thiếu một hoặc nhiều cột bắt buộc.")
        return [
            {key: (row.get(key) or "").strip() for key in REQUIRED_LABEL_COLUMNS}
            for row in reader
        ]


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value or "")
    return re.sub(r"\s+", " ", normalized.upper()).strip()


def normalize_key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", normalize_text(value))


def labels_complete_for_ocr(rows: list[dict[str, str]]) -> bool:
    return bool(rows) and all(
        row["co_nhan"] in {"0", "1"}
        and (row["co_nhan"] == "0" or bool(row["van_ban_chuan"]))
        and bool(row["ma_dung"])
        for row in rows
    )


def labels_complete_for_kwe(rows: list[dict[str, str]]) -> bool:
    return bool(rows) and all(
        row["co_nhan"] in {"0", "1"}
        and (row["co_nhan"] == "0" or bool(row["tu_khoa_chuan"]))
        for row in rows
    )


def labels_complete_for_app(rows: list[dict[str, str]]) -> bool:
    return bool(rows) and all(
        row["co_nhan"] in {"0", "1"}
        and bool(row["ma_dung"])
        for row in rows
    )


def safe_stem(filename: str) -> str:
    return Path(filename).stem


def raw_text_path(tool_name: str, filename: str) -> Path:
    safe_tool = re.sub(r"[^A-Za-z0-9_-]", "_", tool_name)
    folder = OCR_RAW_DIR / safe_tool
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{safe_stem(filename)}.txt"


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def edit_distance_counts(reference: str, hypothesis: str) -> tuple[int, int, int]:
    ref = normalize_text(reference)
    hyp = normalize_text(hypothesis)
    rows = len(ref) + 1
    cols = len(hyp) + 1
    distance = [[0] * cols for _ in range(rows)]
    op = [[""] * cols for _ in range(rows)]
    for i in range(1, rows):
        distance[i][0] = i
        op[i][0] = "D"
    for j in range(1, cols):
        distance[0][j] = j
        op[0][j] = "I"
    for i in range(1, rows):
        for j in range(1, cols):
            substitution_cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            options = (
                (distance[i - 1][j] + 1, "D"),
                (distance[i][j - 1] + 1, "I"),
                (distance[i - 1][j - 1] + substitution_cost, "S" if substitution_cost else "M"),
            )
            distance[i][j], op[i][j] = min(options, key=lambda x: x[0])

    substitutions = deletions = insertions = 0
    i, j = len(ref), len(hyp)
    while i or j:
        action = op[i][j]
        if action == "S":
            substitutions += 1
            i -= 1
            j -= 1
        elif action == "D":
            deletions += 1
            i -= 1
        elif action == "I":
            insertions += 1
            j -= 1
        else:
            i -= 1
            j -= 1
    return substitutions, deletions, insertions


def cer(reference: str, hypothesis: str) -> float | None:
    ref = normalize_text(reference)
    if not ref:
        return None
    s, d, i = edit_distance_counts(ref, hypothesis)
    return (s + d + i) / len(ref)


def time_summary(values: list[float]) -> tuple[float | None, float | None, float | None]:
    if not values:
        return None, None, None
    return statistics.mean(values), statistics.median(values), max(values)


def format_metric(value: Any, digits: int = 4) -> str:
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def append_skip(existing: str, reason: str) -> str:
    return reason if not existing else f"{existing}; {reason}"


def package_version(distribution: str) -> str:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return "chưa cài"


def update_environment_report(used_packages: set[str] | None = None) -> None:
    load_env_without_echo()
    packages = sorted(used_packages or {
        "Pillow",
        "numpy",
        "opencv-python",
        "rapidocr_onnxruntime",
        "rapidfuzz",
        "matplotlib",
        "requests",
        "python-dotenv",
        "pytesseract",
        "google-cloud-vision",
        "boto3",
        "paddleocr",
        "paddlepaddle",
        "keybert",
        "spacy",
        "yake",
        "llama-index-core",
        "llama-index-llms-openai",
    })
    lines = [
        "# Môi trường benchmark",
        "",
        f"- Python: `{sys.version.split()[0]}`",
        f"- Hệ điều hành: `{platform.platform()}`",
        f"- CPU: `{platform.processor() or 'không xác định'}`",
        f"- Dataset: `{DATASET_DIR.relative_to(ROOT) if DATASET_DIR.is_relative_to(ROOT) else DATASET_DIR}`",
        f"- Ngày chạy: `{datetime.now().astimezone().isoformat(timespec='seconds')}`",
        "",
        "| Thư viện | Phiên bản/trạng thái |",
        "|---|---|",
    ]
    for package in packages:
        lines.append(f"| `{package}` | `{package_version(package)}` |")
    (OUTPUT_DIR / "moi_truong.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_csv_rows(filename: str) -> list[dict[str, str]]:
    path = OUTPUT_DIR / filename
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_charts(ocr_rows: list[dict[str, str]], kwe_rows: list[dict[str, str]]) -> None:
    for chart_name in ("hinh_2_1_cer.png", "hinh_3_1_f1.png"):
        chart_path = OUTPUT_DIR / chart_name
        if chart_path.exists():
            chart_path.unlink()
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return

    successful_cer: dict[str, list[float]] = {}
    for row in ocr_rows:
        try:
            score = float(row.get("cer", ""))
            if row.get("trang_thai") == "OK":
                successful_cer.setdefault(row["cong_cu"], []).append(score)
        except (ValueError, KeyError):
            continue
    cer_means = {name: statistics.mean(values) for name, values in successful_cer.items() if values}
    if cer_means:
        best = min(cer_means, key=cer_means.get)
        names = list(cer_means)
        bars = plt.bar(names, [cer_means[n] for n in names], color=[
            "#2e8b57" if n == best else "#7da5c7" for n in names
        ])
        plt.title("Tỷ lệ lỗi ký tự (CER) theo công cụ OCR")
        plt.ylabel("CER (thấp hơn là tốt hơn)")
        plt.xlabel("Công cụ OCR")
        plt.ylim(bottom=0)
        plt.xticks(rotation=35, ha="right")
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "hinh_2_1_cer.png", dpi=160)
        plt.close()

    successful_f1: dict[str, list[float]] = {}
    for row in kwe_rows:
        try:
            score = float(row.get("f1", ""))
            if row.get("trang_thai") == "OK":
                successful_f1.setdefault(row["cong_cu"], []).append(score)
        except (ValueError, KeyError):
            continue
    f1_means = {name: statistics.mean(values) for name, values in successful_f1.items() if values}
    if f1_means:
        best = max(f1_means, key=f1_means.get)
        names = list(f1_means)
        plt.bar(names, [f1_means[n] for n in names], color=[
            "#2e8b57" if n == best else "#7da5c7" for n in names
        ])
        plt.title("F1 trung bình theo công cụ KWE")
        plt.ylabel("F1 (cao hơn là tốt hơn)")
        plt.xlabel("Công cụ KWE")
        plt.ylim(bottom=0)
        plt.xticks(rotation=35, ha="right")
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "hinh_3_1_f1.png", dpi=160)
        plt.close()


def write_summary_and_notes() -> None:
    prepare_output()
    ocr_rows = read_csv_rows("chi_tiet_ocr.csv")
    kwe_rows = read_csv_rows("chi_tiet_kwe.csv")
    app_rows = read_csv_rows("chi_tiet_ung_dung.csv")
    labels = read_labels()
    notes: list[str] = []
    if not labels:
        notes.append("- Chưa có dòng nhãn nào trong `dataset/labels.csv`.")
    if labels and not labels_complete_for_ocr(labels):
        notes.append("- OCR CER/tỷ lệ đọc mã chưa tính: điền `co_nhan` (0/1), `van_ban_chuan` cho ảnh có chữ và `ma_dung` cho mọi ảnh.")
    if labels and not labels_complete_for_kwe(labels):
        notes.append("- KWE Precision/Recall/F1 chưa tính: điền `co_nhan` và `tu_khoa_chuan` cho ảnh có chữ.")
    if labels and not labels_complete_for_app(labels):
        notes.append("- Đánh giá toàn ứng dụng chưa phân loại đủ: điền `co_nhan` và `ma_dung` (mã kho hoặc NONE).")

    def skipped_from(rows: list[dict[str, str]], status_field: str = "trang_thai") -> list[str]:
        values = sorted({
            row.get(status_field, "")
            for row in rows
            if row.get(status_field, "").startswith("BỎ QUA:")
        })
        return values

    skips = sorted(set(skipped_from(ocr_rows) + skipped_from(kwe_rows) + skipped_from(app_rows)))
    notes.extend(f"- {reason}" for reason in skips)
    if not notes:
        notes.append("- Không có công cụ hoặc nhãn nào bị bỏ qua theo các đầu ra hiện có.")
    (OUTPUT_DIR / "ghi_chu_dang_cho.md").write_text(
        "# Ghi chú đang chờ\n\n" + "\n".join(notes) + "\n",
        encoding="utf-8",
    )

    ocr_tools = list(dict.fromkeys(row.get("cong_cu", "") for row in ocr_rows if row.get("cong_cu")))
    kwe_pairs = list(dict.fromkeys(
        (row.get("cong_cu", ""), row.get("kich_ban", ""))
        for row in kwe_rows if row.get("cong_cu")
    ))
    app_tools = list(dict.fromkeys(row.get("cong_cu", "") for row in app_rows if row.get("cong_cu")))

    out = ["# Kết quả đo OCR, KWE và toàn ứng dụng", ""]
    out.extend([
        "## OCR",
        "",
        "| Công cụ | CER trung bình | Đọc đúng mã | Đọc đúng mã (partial ≥90) | Thời gian TB (s) | Trung vị (s) | Lớn nhất (s) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for tool in ocr_tools:
        rows = [r for r in ocr_rows if r.get("cong_cu") == tool]
        skipped = next((r.get("trang_thai", "") for r in rows if r.get("trang_thai", "").startswith("BỎ QUA:")), "")
        valid = [r for r in rows if r.get("trang_thai") == "OK"]
        if skipped and not valid:
            out.append(f"| {tool} | BỎ QUA: {skipped[8:]} | — | — | — | — | — |")
            continue
        def avg(field: str) -> float | None:
            vals = []
            for r in valid:
                try:
                    vals.append(float(r[field]))
                except (ValueError, KeyError):
                    pass
            return statistics.mean(vals) if vals else None
        vals = []
        for r in valid:
            try:
                vals.append(float(r["thoi_gian_giay"]))
            except (ValueError, KeyError):
                pass
        avg_exact = avg("ma_dung_chinh_xac")
        avg_fuzzy = avg("ma_dung_partial90")
        mean_t, med_t, max_t = time_summary(vals)
        out.append(
            f"| {tool} | {format_metric(avg('cer'))} | {format_metric(avg_exact)} | "
            f"{format_metric(avg_fuzzy)} | {format_metric(mean_t)} | {format_metric(med_t)} | {format_metric(max_t)} |"
        )
    if not ocr_tools:
        out.append("| Chưa chạy | BỎ QUA: chưa có kết quả OCR | — | — | — | — | — |")

    out.extend([
        "",
        "## KWE (Precision, Recall, F1 trung bình theo ảnh)",
        "",
        "| Công cụ | Kịch bản | Precision | Recall | F1 | Tỷ lệ nhiễu | Thời gian TB (s) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for tool, scenario in kwe_pairs:
        rows = [r for r in kwe_rows if r.get("cong_cu") == tool and r.get("kich_ban") == scenario]
        skipped = next((r.get("trang_thai", "") for r in rows if r.get("trang_thai", "").startswith("BỎ QUA:")), "")
        valid = [r for r in rows if r.get("trang_thai") == "OK"]
        if skipped and not valid:
            out.append(f"| {tool} | {scenario} | BỎ QUA: {skipped[8:]} | — | — | — | — |")
            continue
        def mean_metric(field: str) -> float | None:
            values = []
            for row in valid:
                try:
                    values.append(float(row[field]))
                except (ValueError, KeyError):
                    pass
            return statistics.mean(values) if values else None
        noise = mean_metric("nhieu")
        out.append(
            f"| {tool} | {scenario} | {format_metric(mean_metric('precision'))} | "
            f"{format_metric(mean_metric('recall'))} | {format_metric(mean_metric('f1'))} | "
            f"{format_metric(noise)} | {format_metric(mean_metric('thoi_gian_giay'))} |"
        )
    if not kwe_pairs:
        out.append("| Chưa chạy | — | BỎ QUA: chưa có kết quả KWE | — | — | — | — |")

    out.extend([
        "",
        "## Toàn ứng dụng",
        "",
        "| Công cụ | KHOP_DUNG | KHOP_SAI | NONE_DUNG | BO_SOT | Khác/thiếu nhãn |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for tool in app_tools:
        rows = [r for r in app_rows if r.get("cong_cu") == tool]
        skipped = next((r.get("trang_thai", "") for r in rows if r.get("trang_thai", "").startswith("BỎ QUA:")), "")
        if skipped and not any(r.get("trang_thai") in {"KHOP_DUNG", "KHOP_SAI", "NONE_DUNG", "BO_SOT"} for r in rows):
            out.append(f"| {tool} | BỎ QUA: {skipped[8:]} | — | — | — | — |")
            continue
        counts = {key: sum(r.get("ket_qua") == key for r in rows) for key in ("KHOP_DUNG", "KHOP_SAI", "NONE_DUNG", "BO_SOT")}
        other = sum(r.get("trang_thai") == "THIEU_NHAN" for r in rows)
        out.append(f"| {tool} | {counts['KHOP_DUNG']} | {counts['KHOP_SAI']} | {counts['NONE_DUNG']} | {counts['BO_SOT']} | {other} |")
    if not app_tools:
        out.append("| Chưa chạy | BỎ QUA: chưa có kết quả ứng dụng | — | — | — | — |")

    out.extend([
        "",
        "> Chỉ các mẫu có nhãn chuẩn đầy đủ được dùng để tính metrics. Dấu — nghĩa là chưa đo/không áp dụng, không phải 0.",
        "",
    ])
    (OUTPUT_DIR / "ket_qua.md").write_text("\n".join(out), encoding="utf-8")
    write_charts(ocr_rows, kwe_rows)


def class_only_error(exc: BaseException) -> str:
    return type(exc).__name__
