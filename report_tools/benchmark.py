import csv
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
REPO_DIR = BASE_DIR.parent
LABELS = BASE_DIR / "labels.csv"
IMAGE_DIR = BASE_DIR / "images"
RESULTS = BASE_DIR / "results.csv"
sys.path.insert(0, str(REPO_DIR))

import doc_anh
from kho_du_lieu import tra_cuu
from loc_ma import rut_trich_keywords_kwe, tim_ma


def main() -> None:
    with LABELS.open("r", encoding="utf-8-sig", newline="") as f:
        labels = list(csv.DictReader(f))

    rows = []
    if not IMAGE_DIR.is_dir():
        print("KHÔNG TÌM THẤY – thư mục ảnh report_tools/images/ không tồn tại.")
    else:
        for label in labels:
            image_path = IMAGE_DIR / label["ten_anh"]
            if not image_path.is_file():
                print(f"KHÔNG TÌM THẤY – thiếu ảnh: {label['ten_anh']}")
                continue

            start = time.perf_counter()
            try:
                chu_ocr_tho = doc_anh.doc_chu(str(image_path))
                ma_khop = tim_ma(chu_ocr_tho)
                ket_qua_kho = tra_cuu(ma_khop) if ma_khop else None
                if ket_qua_kho:
                    ma_khop = ket_qua_kho["ma_linh_kien"]
                rut_trich_keywords_kwe(chu_ocr_tho, top_k=3)
                expected = label["ma_dung_mong_doi"].strip().upper()
                if ma_khop is None:
                    result = "NONE_DUNG" if expected in ("", "NONE") else "SAI"
                elif ma_khop.strip().upper() == expected:
                    result = "DUNG"
                else:
                    result = "NHAN_NHAM"
            except Exception as exc:
                elapsed = time.perf_counter() - start
                rows.append({
                    "ten_anh": label["ten_anh"],
                    "chu_ocr_tho": "",
                    "ma_khop": "",
                    "ket_qua": "SAI",
                    "thoi_gian_giay": f"{elapsed:.6f}",
                    "loi": str(exc),
                })
                continue

            elapsed = time.perf_counter() - start
            rows.append({
                "ten_anh": label["ten_anh"],
                "chu_ocr_tho": chu_ocr_tho,
                "ma_khop": ma_khop or "",
                "ket_qua": result,
                "thoi_gian_giay": f"{elapsed:.6f}",
                "loi": "",
            })

    fieldnames = ["ten_anh", "chu_ocr_tho", "ma_khop", "ket_qua", "thoi_gian_giay"]
    with RESULTS.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    count = len(rows)
    if count:
        rates = {
            name: sum(1 for r in rows if r["ket_qua"] == name) / count
            for name in ("DUNG", "NHAN_NHAM", "NONE_DUNG")
        }
        durations = [float(r["thoi_gian_giay"]) for r in rows]
        print(f"Tỉ lệ đúng: {rates['DUNG']:.4f}")
        print(f"Tỉ lệ nhận nhầm: {rates['NHAN_NHAM']:.4f}")
        print(f"Tỉ lệ trả None: {rates['NONE_DUNG']:.4f}")
        print(f"Thời gian trung bình: {sum(durations) / count:.6f} giây")
        print(f"Thời gian lớn nhất: {max(durations):.6f} giây")
    else:
        print("KHÔNG TÌM THẤY – chưa có ảnh trong report_tools/images/, chưa tính tỉ lệ.")
    print(f"Đã ghi: {RESULTS}")


if __name__ == "__main__":
    main()
