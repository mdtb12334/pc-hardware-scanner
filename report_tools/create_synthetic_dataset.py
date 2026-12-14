import csv
import os
import sys
import unicodedata
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT / "report_tools" / "dataset_verified"
INVENTORY_PATH = ROOT / "kho.json"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class Sample(TypedDict):
    category: str
    code: str
    brand: str
    model: str
    specs: str
    keywords: list[str]


SAMPLES: list[Sample] = [
    {"category": "CPU", "code": "I5-12400F", "brand": "INTEL", "model": "CORE I5-12400F", "specs": "LGA1700 65W", "keywords": ["INTEL", "CORE I5-12400F"]},
    {"category": "CPU", "code": "I5-13400F", "brand": "INTEL", "model": "CORE I5-13400F", "specs": "LGA1700 65W", "keywords": ["INTEL", "CORE I5-13400F"]},
    {"category": "CPU", "code": "100-000000927", "brand": "AMD", "model": "RYZEN 5 5600", "specs": "SOCKET AM4 6 CORE", "keywords": ["AMD", "RYZEN 5 5600"]},
    {"category": "CPU", "code": "I7-12700K", "brand": "INTEL", "model": "CORE I7-12700K", "specs": "LGA1700 125W", "keywords": ["INTEL", "CORE I7-12700K"]},
    {"category": "GPU", "code": "PH-GTX1650-O4GD6-P", "brand": "ASUS", "model": "PHOENIX GEFORCE GTX 1650 OC", "specs": "4GB GDDR6", "keywords": ["ASUS", "GTX 1650", "PH-GTX1650-O4GD6-P"]},
    {"category": "GPU", "code": "DUAL-RTX3060-O12G-V2", "brand": "ASUS", "model": "DUAL GEFORCE RTX 3060 V2 OC", "specs": "12GB GDDR6", "keywords": ["ASUS", "RTX 3060", "DUAL-RTX3060-O12G-V2"]},
    {"category": "GPU", "code": "GV-N4060EAGLE OC-8GD", "brand": "GIGABYTE", "model": "GEFORCE RTX 4060 EAGLE OC", "specs": "8GB GDDR6", "keywords": ["GIGABYTE", "RTX 4060", "GV-N4060EAGLE OC-8GD"]},
    {"category": "GPU", "code": "RX6600 CLD 8G", "brand": "ASROCK", "model": "RADEON RX 6600 CHALLENGER D", "specs": "8GB GDDR6", "keywords": ["ASROCK", "RX 6600", "RX6600 CLD 8G"]},
    {"category": "RAM", "code": "M471A1K43DB1-CWE", "brand": "SAMSUNG", "model": "8GB DDR4 3200MHZ", "specs": "LAPTOP MEMORY", "keywords": ["SAMSUNG", "DDR4", "M471A1K43DB1-CWE"]},
    {"category": "RAM", "code": "KF432C16BB/8", "brand": "KINGSTON", "model": "FURY BEAST 8GB DDR4", "specs": "3200MT/S", "keywords": ["KINGSTON", "FURY BEAST", "KF432C16BB/8"]},
    {"category": "RAM", "code": "CMK16GX4M2B3200C16", "brand": "CORSAIR", "model": "VENGEANCE LPX 16GB DDR4", "specs": "3200MHZ", "keywords": ["CORSAIR", "VENGEANCE LPX", "CMK16GX4M2B3200C16"]},
    {"category": "RAM", "code": "HMA81GS6DJR8N-XN", "brand": "SK HYNIX", "model": "8GB DDR4 3200MHZ", "specs": "LAPTOP MEMORY", "keywords": ["SK HYNIX", "DDR4", "HMA81GS6DJR8N-XN"]},
    {"category": "SSD", "code": "MZ-V8P1T0", "brand": "SAMSUNG", "model": "980 PRO 1TB NVME", "specs": "PCIE 4.0", "keywords": ["SAMSUNG", "980 PRO", "MZ-V8P1T0"]},
    {"category": "SSD", "code": "SNV2S/500G", "brand": "KINGSTON", "model": "NV2 500GB NVME", "specs": "PCIE 4.0", "keywords": ["KINGSTON", "NV2", "SNV2S/500G"]},
    {"category": "SSD", "code": "WDS500G3B0C", "brand": "WD", "model": "BLUE SN570 500GB NVME", "specs": "M.2 SOLID STATE DRIVE", "keywords": ["WD", "SN570", "WDS500G3B0C"]},
    {"category": "SSD", "code": "M280CS3140-1TB-RB", "brand": "PNY", "model": "XLR8 CS3140 1TB NVME", "specs": "PCIE GEN4 X4", "keywords": ["PNY", "CS3140", "M280CS3140-1TB-RB"]},
    {"category": "MONITOR", "code": "VG249Q3A", "brand": "ASUS", "model": "TUF GAMING VG249Q3A", "specs": "24 INCH FHD 180HZ", "keywords": ["ASUS", "TUF GAMING", "VG249Q3A"]},
    {"category": "MONITOR", "code": "24GN65R-B", "brand": "LG", "model": "ULTRAGEAR 24GN65R-B", "specs": "24 INCH FHD 144HZ", "keywords": ["LG", "ULTRAGEAR", "24GN65R-B"]},
    {"category": "MONITOR", "code": "U2723QE", "brand": "DELL", "model": "ULTRASHARP U2723QE", "specs": "27 INCH 4K IPS", "keywords": ["DELL", "ULTRASHARP", "U2723QE"]},
    {"category": "MONITOR", "code": "G24F 2", "brand": "GIGABYTE", "model": "GAMING MONITOR G24F 2", "specs": "24 INCH FHD 165HZ", "keywords": ["GIGABYTE", "G24F 2"]},
    {"category": "MOUSE", "code": "910-005823", "brand": "LOGITECH", "model": "G102 LIGHTSYNC RGB", "specs": "WIRED GAMING MOUSE", "keywords": ["LOGITECH", "G102", "910-005823"]},
    {"category": "MOUSE", "code": "910-005284", "brand": "LOGITECH", "model": "G304 LIGHTSPEED", "specs": "WIRELESS GAMING MOUSE", "keywords": ["LOGITECH", "G304", "910-005284"]},
    {"category": "MOUSE", "code": "910-005882", "brand": "LOGITECH", "model": "G PRO X SUPERLIGHT", "specs": "WIRELESS GAMING MOUSE", "keywords": ["LOGITECH", "G PRO X SUPERLIGHT", "910-005882"]},
    {"category": "MOUSE", "code": "RZ01-03850100-R3M1", "brand": "RAZER", "model": "DEATHADDER ESSENTIAL", "specs": "WIRED GAMING MOUSE", "keywords": ["RAZER", "DEATHADDER ESSENTIAL", "RZ01-03850100-R3M1"]},
]

CATEGORY_PREFIXES = {
    "CPU": "01_cpu",
    "GPU": "02_gpu",
    "RAM": "03_ram",
    "SSD": "04_ssd",
    "MONITOR": "05_monitor",
    "MOUSE": "06_mouse",
}
BACKGROUNDS = ((239, 244, 249), (243, 241, 235), (235, 243, 239), (246, 239, 238))


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    windows_fonts = Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts"
    candidates = [windows_fonts / "arial.ttf", windows_fonts / "segoeui.ttf"]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def render_label(sample: Sample, index: int, path: Path) -> str:
    background = BACKGROUNDS[index % len(BACKGROUNDS)]
    image = Image.new("RGB", (1400, 780), (28, 38, 51))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((70, 55, 1330, 725), radius=28, fill=background, outline=(175, 188, 200), width=4)
    draw.rounded_rectangle((70, 55, 1330, 155), radius=26, fill=(26, 82, 124))
    draw.rectangle((70, 125, 1330, 155), fill=(26, 82, 124))
    heading = sample["category"] + "  |  PC HARDWARE"
    draw.text((115, 82), heading, fill="white", font=load_font(42))

    lines = [
        heading,
        sample["brand"],
        sample["model"],
        f"P/N: {sample['code']}",
        sample["specs"],
        "SYNTHETIC OCR BENCHMARK SAMPLE",
    ]
    y = 205
    for line_index, line in enumerate(lines[1:-1]):
        size = 51 if line_index < 3 else 40
        font = load_font(size)
        draw.text((125, y), line, fill=(18, 27, 38), font=font)
        y += 112 if line_index < 3 else 90

    draw.line((120, 650, 1280, 650), fill=(150, 164, 177), width=2)
    draw.text((125, 666), lines[-1], fill=(75, 88, 102), font=load_font(24))
    image.save(path, format="PNG", optimize=True)
    return "\n".join(lines)


def build_dataset(output_dir: Path | None = None) -> None:
    import json

    output_dir = output_dir or DEFAULT_OUTPUT_DIR
    if not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    labels = []
    manifest = []
    category_counts = {category: 0 for category in CATEGORY_PREFIXES}

    for index, sample in enumerate(SAMPLES, start=1):
        item = inventory.get(sample["code"])
        if item is None:
            raise ValueError(f"Code không có trong kho.json: {sample['code']}")
        if item["loai_linh_kien"] != sample["category"]:
            raise ValueError(f"Sai loại linh kiện cho mã {sample['code']}: {item['loai_linh_kien']}")
        if len(sample["keywords"]) > 3:
            raise ValueError(f"Quá 3 từ khóa chuẩn cho mã {sample['code']}")

        category_counts[sample["category"]] += 1
        filename = (
            f"{CATEGORY_PREFIXES[sample['category']]}_"
            f"{category_counts[sample['category']]:02d}_01.png"
        )
        image_path = images_dir / filename
        exact_text = render_label(sample, index, image_path)
        labels.append({
            "ten_anh": filename,
            "loai": sample["category"],
            "co_nhan": "1",
            "van_ban_chuan": exact_text,
            "tu_khoa_chuan": ";".join(sample["keywords"]),
            "ma_dung": sample["code"],
        })
        manifest.append({
            "ten_anh": filename,
            "ma_dung": sample["code"],
            "loai": sample["category"],
            "nguon": "synthetic-generated",
        })

    fields = ("ten_anh", "loai", "co_nhan", "van_ban_chuan", "tu_khoa_chuan", "ma_dung")
    with (output_dir / "labels.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(labels)

    with (output_dir / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("ten_anh", "ma_dung", "loai", "nguon"))
        writer.writeheader()
        writer.writerows(manifest)

    print(f"Đã tạo {len(labels)} mẫu tổng hợp tại: {output_dir}")
    print("Số mẫu theo loại: " + ", ".join(f"{key}={value}" for key, value in category_counts.items()))


if __name__ == "__main__":
    build_dataset(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
