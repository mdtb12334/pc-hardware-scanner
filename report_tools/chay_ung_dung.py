import sys
import time

from benchmark_common import (
    IMAGES_DIR,
    OUTPUT_DIR,
    ROOT,
    class_only_error,
    labels_complete_for_app,
    normalize_key,
    prepare_output,
    read_labels,
    write_csv,
    write_summary_and_notes,
    update_environment_report,
)

sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> int:
    prepare_output()
    labels = read_labels()
    try:
        from doc_anh import doc_chu
        from loc_ma import tim_ma
        from kho_du_lieu import tra_cuu
    except Exception as exc:
        reason = f"không nạp được pipeline ứng dụng: {class_only_error(exc)}"
        rows = [skip_row(row, reason) for row in labels]
        save(rows)
        print(reason)
        return 0

    ground_truth_available = labels_complete_for_app(labels)
    rows = []
    incorrect_cases = []
    for label in labels:
        filename = label.get("ten_anh", "")
        image = IMAGES_DIR / filename
        if not image.is_file():
            rows.append(skip_row(label, "ảnh không tồn tại"))
            continue
        try:
            start = time.perf_counter()
            raw_ocr = doc_chu(str(image))
            found_code = tim_ma(raw_ocr or "")
            data = tra_cuu(found_code)
            elapsed = time.perf_counter() - start

            expected = label["ma_dung"].strip()
            found = str(found_code or "").strip()
            resolved_code = str(
                (data or {}).get("ma_linh_kien") or found
            ).strip()
            if not label.get("co_nhan") or not expected:
                result = "THIEU_NHAN"
            elif expected.upper() == "NONE":
                result = "NONE_DUNG" if not found else "KHOP_SAI"
            elif not resolved_code:
                result = "BO_SOT"
            elif normalize_key(resolved_code) == normalize_key(expected):
                result = "KHOP_DUNG"
            else:
                result = "KHOP_SAI"

            row = {
                "ten_anh": filename,
                "cong_cu": "Pipeline ứng dụng",
                "loai": label.get("loai", ""),
                "ma_dung_chuan": expected,
                "ma_khop": resolved_code,
                "ket_qua": result if result != "THIEU_NHAN" else "",
                "trang_thai": result,
                "chu_ocr_tho": raw_ocr or "",
                "co_du_lieu_tra_cuu": int(data is not None),
                "thoi_gian_giay": f"{elapsed:.6f}",
                "loi": "",
            }
            rows.append(row)
            if result == "KHOP_SAI":
                incorrect_cases.append(row)
        except Exception as exc:
            error = class_only_error(exc)
            rows.append({
                **skip_row(label, error),
                "trang_thai": f"LỖI: {error}",
                "loi": error,
            })

    if not ground_truth_available:
        print("Ground truth ứng dụng chưa đầy đủ; pipeline đã chạy nhưng chưa thể phân loại ảnh thiếu nhãn.")
    save(rows)
    write_csv(
        OUTPUT_DIR / "ca_khop_sai.csv",
        ["ten_anh", "loai", "ma_dung_chuan", "ma_khop", "chu_ocr_tho", "co_du_lieu_tra_cuu", "thoi_gian_giay"],
        incorrect_cases,
    )
    update_environment_report()
    write_summary_and_notes()
    print(f"Đã ghi {OUTPUT_DIR / 'chi_tiet_ung_dung.csv'}")
    print(f"Đã ghi các ca KHOP_SAI: {OUTPUT_DIR / 'ca_khop_sai.csv'}")
    return 0


def skip_row(label: dict[str, str], reason: str) -> dict[str, str]:
    return {
        "ten_anh": label.get("ten_anh", ""),
        "cong_cu": "Pipeline ứng dụng",
        "loai": label.get("loai", ""),
        "ma_dung_chuan": label.get("ma_dung", ""),
        "ma_khop": "",
        "ket_qua": "",
        "trang_thai": f"BỎ QUA: {reason}",
        "chu_ocr_tho": "",
        "co_du_lieu_tra_cuu": "",
        "thoi_gian_giay": "",
        "loi": reason,
    }


def save(rows: list[dict[str, str]]) -> None:
    write_csv(
        OUTPUT_DIR / "chi_tiet_ung_dung.csv",
        ["ten_anh", "cong_cu", "loai", "ma_dung_chuan", "ma_khop", "ket_qua", "trang_thai",
         "chu_ocr_tho", "co_du_lieu_tra_cuu", "thoi_gian_giay", "loi"],
        rows,
    )


if __name__ == "__main__":
    raise SystemExit(main())
