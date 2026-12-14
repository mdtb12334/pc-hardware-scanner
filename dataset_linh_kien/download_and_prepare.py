import csv
import os
import re
import shutil
import sys
import zipfile
import requests
from pathlib import Path

from icrawler.builtin import GoogleImageCrawler
from PIL import Image, UnidentifiedImageError

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


DATASET_DIR = Path(__file__).resolve().parent
TEMP_DIR = DATASET_DIR / "_download_temp"
ZIP_PATH = DATASET_DIR.parent / "bo_anh_that_linh_kien_pc.zip"
MANIFEST_PATH = DATASET_DIR / "manifest.csv"

GROUPS = [
    ("01_cpu", [
        "Intel Core i5-13600K IHS genuine processor photo",
        "AMD Ryzen 5 5600X IHS genuine processor photo",
        "Intel Xeon workstation IHS processor photo",
        "CPU IHS processor glare angled photo",
    ]),
    ("02_gpu", [
        "RTX 3060 backplate serial sticker genuine",
        "RX 6600 backplate barcode label genuine",
        "NVIDIA RTX A4000 label sticker genuine",
        "graphics card serial sticker angled photo glare",
    ]),
    ("03_ram", [
        "Corsair Vengeance LPX RAM sticker label genuine",
        "Kingston Fury DDR5 RAM label genuine",
        "Samsung ECC RDIMM server RAM sticker genuine",
        "DDR4 RAM sticker label close up photo",
    ]),
    ("04_ssd", [
        "Samsung 980 PRO NVMe sticker genuine",
        "WD Black SN770 M.2 label genuine",
        "Kioxia enterprise NVMe label genuine",
        "M.2 NVMe SSD sticker flash glare photo",
    ]),
    ("05_monitor", [
        "LG 24GN650 back serial label genuine",
        "Dell U2422H service tag sticker genuine",
        "EIZO monitor back model label genuine",
        "monitor back serial sticker angled photo",
    ]),
    ("06_mouse", [
        "Logitech G Pro X Superlight bottom label genuine",
        "Razer DeathAdder V3 bottom sticker genuine",
        "Zowie EC2-CW bottom label genuine",
        "Logitech gaming mouse bottom sticker worn",
    ]),
]

FALLBACK_TERMS = {
    "Intel Core i5-13600K IHS genuine processor photo": ["Intel Core i5-13600K", "Intel 13600K processor"],
    "AMD Ryzen 5 5600X IHS genuine processor photo": ["AMD Ryzen 5600X", "Ryzen 5600X processor"],
    "Intel Xeon workstation IHS processor photo": ["Intel Xeon processor", "Xeon workstation CPU"],
    "RTX 3060 backplate serial sticker genuine": ["NVIDIA GeForce RTX 3060", "RTX 3060 graphics card"],
    "RX 6600 backplate barcode label genuine": ["AMD Radeon RX 6600", "RX 6600 graphics card"],
    "NVIDIA RTX A4000 label sticker genuine": ["NVIDIA RTX A4000", "RTX A4000 workstation GPU"],
    "Samsung ECC RDIMM server RAM sticker genuine": ["Samsung ECC RDIMM", "server ECC RAM"],
    "WD Black SN770 M.2 label genuine": ["Western Digital SN770", "WD SN770 NVMe"],
    "LG 24GN650 back serial label genuine": ["LG 24GN650", "LG gaming monitor back"],
    "Dell U2422H service tag sticker genuine": ["Dell U2422H", "Dell monitor service tag"],
    "Zowie EC2-CW bottom label genuine": ["Zowie EC2-CW", "Zowie EC2 mouse bottom"],
    "NVIDIA RTX A4000 label sticker genuine": ["NVIDIA A4000", "NVIDIA workstation graphics card"],
    "WD Black SN770 M.2 label genuine": ["Western Digital SN770", "WD NVMe SSD", "SN770 NVMe"],
    "Kioxia enterprise NVMe label genuine": ["Kioxia NVMe SSD", "Kioxia enterprise SSD", "KIOXIA CM7 NVMe"],
    "Zowie EC2-CW bottom label genuine": ["Zowie EC2-CW", "Zowie EC2 mouse", "BenQ Zowie gaming mouse"],
}

DIRECT_FALLBACK_URLS = {
    "Zowie EC2-CW bottom label genuine": "https://image.benq.com/is/image/benqco/ec2-dw-bottom?$ResponsivePreset$&fmt=png-alpha",
}


def is_valid_image(path: Path) -> bool:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
            return width >= 200 and height >= 200
    except (UnidentifiedImageError, OSError, ValueError):
        return False


def download_wikimedia(keyword: str, download_dir: Path) -> list[Path]:
    fallback_terms = [
        keyword,
        re.sub(r"\b(genuine|photo|photograph|angled|glare|close up|bottom|backplate|back|label|sticker|flash|worn)\b", " ", keyword, flags=re.I),
    ]
    fallback_terms.extend(FALLBACK_TERMS.get(keyword, []))
    for term in fallback_terms:
        term = " ".join(term.split())
        if not term:
            continue
        try:
            response = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": term,
                    "gsrnamespace": 6,
                    "gsrlimit": 20,
                    "prop": "imageinfo",
                    "iiprop": "url",
                    "iiurlwidth": 1600,
                    "format": "json",
                },
                timeout=20,
                headers={"User-Agent": "PC-Hardware-Dataset/1.0"},
            )
            response.raise_for_status()
            pages = response.json().get("query", {}).get("pages", {})
            urls = [
                page["imageinfo"][0].get("thumburl") or page["imageinfo"][0].get("url")
                for page in pages.values()
                if page.get("imageinfo")
            ]
            for index, url in enumerate(urls, start=1):
                try:
                    result = requests.get(url, timeout=30, headers={"User-Agent": "PC-Hardware-Dataset/1.0"})
                    result.raise_for_status()
                    target = download_dir / f"wikimedia_{index:02d}.jpg"
                    target.write_bytes(result.content)
                    if not is_valid_image(target):
                        target.unlink(missing_ok=True)
                except Exception:
                    continue
            found = [p for p in download_dir.glob("wikimedia_*") if p.is_file()]
            if found:
                return found
        except Exception as exc:
            print(f"LỖI Wikimedia cho '{term}': {exc}")
    return []


def download_one(keyword: str, download_dir: Path) -> list[Path]:
    download_dir.mkdir(parents=True, exist_ok=True)
    if os.environ.get("DATASET_FAST_MODE") == "1":
        wikimedia = download_wikimedia(keyword, download_dir)
        if wikimedia:
            return wikimedia
        direct_url = DIRECT_FALLBACK_URLS.get(keyword)
        if direct_url:
            try:
                response = requests.get(direct_url, timeout=30, headers={"User-Agent": "PC-Hardware-Dataset/1.0"})
                response.raise_for_status()
                target = download_dir / "direct_official_01.png"
                target.write_bytes(response.content)
                if is_valid_image(target):
                    return [target]
                target.unlink(missing_ok=True)
            except Exception as exc:
                print(f"LỖI tải ảnh chính thức cho '{keyword}': {exc}")
        return []

    try:
        crawler = GoogleImageCrawler(
            feeder_threads=1,
            parser_threads=1,
            downloader_threads=4,
            storage={"root_dir": str(download_dir)},
        )
        crawler.crawl(keyword=keyword, max_num=30, file_idx_offset="auto")
    except Exception as exc:
        print(f"LỖI Google Images cho '{keyword}': {exc}")

    downloaded = [
        p for p in download_dir.rglob("*")
        if p.is_file()
    ]
    if downloaded:
        return sorted(downloaded, key=lambda p: p.name)

    try:
        from icrawler.builtin import BingImageCrawler

        fallback_dir = download_dir / "_bing"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        crawler = BingImageCrawler(
            feeder_threads=1,
            parser_threads=1,
            downloader_threads=4,
            storage={"root_dir": str(fallback_dir)},
        )
        crawler.crawl(keyword=keyword, max_num=30, file_idx_offset="auto")
    except Exception as exc:
        print(f"LỖI fallback tìm ảnh cho '{keyword}': {exc}")

    wikimedia = download_wikimedia(keyword, download_dir)
    if wikimedia:
        return wikimedia

    direct_url = DIRECT_FALLBACK_URLS.get(keyword)
    if direct_url:
        try:
            response = requests.get(direct_url, timeout=30, headers={"User-Agent": "PC-Hardware-Dataset/1.0"})
            response.raise_for_status()
            target = download_dir / "direct_official_01.png"
            target.write_bytes(response.content)
            if is_valid_image(target):
                return [target]
            target.unlink(missing_ok=True)
        except Exception as exc:
            print(f"LỖI tải ảnh chính thức cho '{keyword}': {exc}")

    return sorted(
        (p for p in download_dir.rglob("*") if p.is_file()),
        key=lambda p: str(p),
    )


def convert_and_name(source: Path, destination: Path) -> bool:
    try:
        with Image.open(source) as image:
            image = image.convert("RGB")
            image.save(destination, format="PNG", optimize=True)
        return is_valid_image(destination)
    except (UnidentifiedImageError, OSError, ValueError):
        if destination.exists():
            destination.unlink()
        return False


def main() -> None:
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    for old in DATASET_DIR.iterdir():
        if old.is_file() and old.suffix.lower() == ".png":
            old.unlink()
    MANIFEST_PATH.unlink(missing_ok=True)
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    image_counter = 0

    for group_index, (group_prefix, keywords) in enumerate(GROUPS, start=1):
        for keyword_index, keyword in enumerate(keywords, start=1):
            download_dir = TEMP_DIR / f"{group_index:02d}_{keyword_index:02d}"
            downloaded = download_one(keyword, download_dir)
            converted = False

            for source_index, source in enumerate(downloaded, start=1):
                if not is_valid_image(source):
                    continue
                image_counter += 1
                final_name = f"{group_prefix}_{keyword_index:02d}_{source_index:02d}.png"
                destination = DATASET_DIR / final_name
                if convert_and_name(source, destination):
                    manifest_rows.append({
                        "ten_file": final_name,
                        "tu_khoa_goc": keyword,
                    })
                    converted = True
                    break

            if not converted:
                print(f"KHÔNG TÌM THẤY – đủ ảnh hợp lệ cho: {keyword}")

    with MANIFEST_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["ten_file", "tu_khoa_goc"])
        writer.writeheader()
        writer.writerows(manifest_rows)

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for png in sorted(DATASET_DIR.glob("*.png")):
            archive.write(png, arcname=f"dataset_linh_kien/{png.name}")
        archive.write(MANIFEST_PATH, arcname="dataset_linh_kien/manifest.csv")

    shutil.rmtree(TEMP_DIR, ignore_errors=True)

    print(f"Số ảnh PNG hợp lệ: {len(manifest_rows)}")
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"ZIP: {ZIP_PATH}")


if __name__ == "__main__":
    main()
