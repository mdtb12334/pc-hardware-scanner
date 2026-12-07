import re
from collections import defaultdict
from rapidfuzz import process, fuzz
from kho_du_lieu import lay_danh_sach_ma

BANG_SUA_LOI_MOI_TRUONG = str.maketrans({
    "O": "0",
    "D": "0",
    "Q": "0",
    "I": "1",
    "L": "1",
    "Z": "2",
    "S": "5",
    "G": "6",
    "B": "8"
})

TOKEN_CORRECTIONS = {
    "GDDRT": "GDDR7",
    "REFLEK1": "REFLEX",
    "REFLEK": "REFLEX",
    "STUDO": "STUDIO",
    "HYN1X": "HYNIX",
    "K1NGSTON": "KINGSTON",
    "CORSA1R": "CORSAIR",
    "G1GABYTE": "GIGABYTE",
    "SAMSUN6": "SAMSUNG",
    "PNV": "PNY",
    "XLR8": "XLR8",
    "BARRACUDA1TB": "BARRACUDA",
    "SUPERL1GHT": "SUPERLIGHT",
    "L1GHTSPEED": "LIGHTSPEED",
    "L1GHTSYNC": "LIGHTSYNC",
}

UNIT_CLEANUP_MAP = {
    "166B": "16GB",
    "86B": "8GB",
    "326B": "32GB",
    "646B": "64GB",
    "2406B": "240GB",
    "4806B": "480GB",
    "5006B": "500GB",
    "5126B": "512GB",
    "1T8": "1TB",
    "2T8": "2TB",
    "4T8": "4TB",
    "DDRS": "DDR5",
    "DDR4": "DDR4",
    "DDR5": "DDR5",
}

DOMAIN_BRANDS_PATTERN = (
    r"\b(?:ASUS|PNY|ROG|GIGABYTE|MSI|ASROCK|SAMSUNG|KINGSTON|CORSAIR|CRUCIAL|SK\s*HYNIX|"
    r"MICRON|INTEL|AMD|NVIDIA|GEFORCE|RADEON|WESTERN\s*DIGITAL|WD|REALTEK|DELL|"
    r"LG|LOGITECH|RAZER|SEAGATE|FURY|BEAST|VENGEANCE|LPX|XLR8|VERTO|REVEL|"
    r"CS3140|CS2241|CS1031|ULTRAGEAR|ULTRASHARP|TUF|STRIX|PRIME|PHOENIX|"
    r"ASTRAL|AORUS|VENTUS|EAGLE|WINDFORCE|CHALLENGER|NITRO\+|PULSE|"
    r"SUPERLIGHT|DEATHADDER|VIPER|MX\s*MASTER|KATAR|LIGHTSPEED|LIGHTSYNC|HYPERSPEED)\b"
)

NOISE_TOKENS = {
    "MADE", "IN", "CHINA", "TAIWAN", "VIETNAM", "MALAYSIA", "KOREA", "THAILAND",
    "WARRANTY", "VOID", "IF", "REMOVED", "ROHS", "CE", "FCC", "SERIAL", "SN", "S/N",
    "REV", "VER", "VERSION", "LOT", "BATCH", "DATE", "MFG", "INPUT", "OUTPUT", "RATING"
}


def _chuan_hoa_van_ban_ocr(van_ban: str, co_ngu_canh_linh_kien: bool = False) -> str:
    s = van_ban.upper()
    s = re.sub(r"\bPNV\b", " PNY ", s)
    s = re.sub(r"GEFORCE\s*RTX|GEFORCERTX", " GEFORCE RTX ", s)
    s = re.sub(r"\bRTX\s*([345]\d{3})\b", r" RTX \1 ", s)
    s = re.sub(r"\bGTX\s*([1]\d{3})\b", r" GTX \1 ", s)
    s = re.sub(r"\bRX\s*([56789]\d{3})\b", r" RX \1 ", s)
    s = re.sub(r"DLSS\s*4\s*1?", " DLSS 4 ", s)
    s = re.sub(r"RAY\s*TRACING\s*1?", " RAY TRACING ", s)

    co_tin_hieu_gpu_hoac_linh_kien = co_ngu_canh_linh_kien or bool(
        re.search(
            r"\b(?:GEFORCE|RTX|GTX|RADEON|RX|RYZEN|CORE|ULTRA|PNY|XLR8|VERTO|REVEL|TUF|ROG|STRIX|DUAL|PRIME|PHOENIX|ASTRAL|AORUS|GDDR[4567]|DDR[345]|NVME|DPI|HZ)\b|\b\d{3,4}\b",
            s
        )
    )
    if co_tin_hieu_gpu_hoac_linh_kien:
        s = re.sub(r"\bSUS\b", " ASUS ", s)

    tokens = []
    for tok in re.findall(r"[A-Z0-9\-\/\.]+", s):
        tok_clean = UNIT_CLEANUP_MAP.get(tok, TOKEN_CORRECTIONS.get(tok, tok))
        tokens.append(tok_clean)

    return re.sub(r"\s+", " ", " ".join(tokens)).strip()


def _la_ma_ky_thuat_hop_le(tok: str) -> bool:
    if len(tok) < 4 or tok in NOISE_TOKENS:
        return False
    if re.fullmatch(r"\d+(?:\.\d+)?\-?(?:GB|TB|MB|KB|MHZ|GHZ|W|V|A|MA|MM|BIT|HZ|REV|DPI|MS|INCH)", tok):
        return False
    if re.fullmatch(r"\d{3}-\d{6,12}", tok):
        return True
    return bool(re.search(r"[A-Z]", tok) and re.search(r"[0-9]", tok))


def _khop_so_hieu_cot_loi(uv: str, ma_kho: str) -> bool:
    # RTX 4060 TI và RTX 4060 (hoặc SUPER, XT) là hai linh kiện khác nhau
    mau_duoi = r"(?:RTX|GTX|RX)\s*\d{4}\s*(TI|SUPER|XT)\b"
    if re.findall(mau_duoi, uv) != re.findall(mau_duoi, ma_kho):
        return False
    so_uv = re.findall(r"\d{4}", uv)
    so_kho = re.findall(r"\d{4}", ma_kho)
    if so_uv and so_kho:
        return so_uv[0] == so_kho[0]
    return True


def _khu_trung_cum_tu_va_token(ung_vien: list[str], top_k: int) -> list[str]:
    cleaned_list: list[str] = []
    for kw in ung_vien:
        k = re.sub(r"\s+", " ", str(kw).strip()).upper()
        if not k:
            continue
        toks_dedup: list[str] = []
        for t in k.split():
            if not toks_dedup or toks_dedup[-1] != t:
                toks_dedup.append(t)
        k_clean = " ".join(toks_dedup)
        if k_clean and k_clean not in cleaned_list:
            cleaned_list.append(k_clean)

    sorted_by_len = sorted(cleaned_list, key=len, reverse=True)
    kept: list[str] = []
    for kw in sorted_by_len:
        if not any(re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", longer) for longer in kept):
            kept.append(kw)

    final_kws = [kw for kw in cleaned_list if kw in kept]
    return final_kws[:top_k]


def phan_loai_domain_linh_kien(chu_da_dong: str) -> str:
    s = (chu_da_dong or "").upper()
    if re.search(r"\b(?:GEFORCE|RTX|GTX|RADEON|RX\s*\d{3,4}|GDDR[567]|AORUS|VENTUS|EAGLE|WINDFORCE|CHALLENGER|NITRO\+|PULSE|VERTO|REVEL)\b", s):
        return "GPU"
    if re.search(r"\b(?:RYZEN|CORE\s*(?:I\d|ULTRA)|LGA\s*1\d{3}|AM[45]|THREADRIPPER|XEON)\b", s):
        return "CPU"
    if re.search(r"\b(?:DDR[345]|SO-?DIMM|UDIMM|CL\d{2}|FURY\s*BEAST|VENGEANCE|XLR8\s*GAMING)\b", s):
        return "RAM"
    if re.search(r"\b(?:NVME|M\.2|SATA|BARRACUDA|SN\d{3}X?|980\s*PRO|990\s*PRO|CS3140|CS2241|CS1031)\b", s):
        return "STORAGE"
    if re.search(r"\b(?:ULTRAGEAR|ULTRASHARP|FHD|QHD|4K|2K|IPS|NANO\s*IPS|QD-?OLED|\d{2,3}\s*HZ|\d{2}(?:\.\d)?\s*(?:\"|INCH))\b", s):
        return "MONITOR"
    if re.search(r"\b(?:DPI|LIGHTSPEED|LIGHTSYNC|HYPERSPEED|SUPERLIGHT|DEATHADDER|VIPER|MX\s*MASTER|KATAR)\b", s):
        return "MOUSE"
    return "GENERAL"


def rut_trich_keywords_kwe(chu_da_dong: str, top_k: int = 3) -> list[str]:
    if not chu_da_dong or not chu_da_dong.strip():
        return []

    van_ban_tong = " ".join(
        line.upper().strip()
        for line in chu_da_dong.splitlines()
        if line.strip() and not line.strip().upper().startswith("[CHE DO")
    )
    co_tin_hieu_toan_anh = bool(
        re.search(
            r"\b(?:GEFORCE|RTX|GTX|RADEON|RX|RYZEN|CORE|ULTRA|PNY|XLR8|VERTO|REVEL|TUF|ROG|STRIX|DUAL|PRIME|PHOENIX|ASTRAL|AORUS|GDDR[4567]|DDR[345]|NVME|DPI|HZ|SUS)\b|\b\d{3,4}\b",
            van_ban_tong
        )
    )

    dong_sach_list: list[str] = []
    for dong in chu_da_dong.splitlines():
        dong_hoa = dong.upper().strip()
        if not dong_hoa or dong_hoa.startswith("[CHE DO"):
            continue
        dong_sach = re.sub(
            r"\b(?:S/N|SN|SERIAL|MAC|UUID|EUI)\s*[:\-]?\s*[A-Z0-9\-:\.]+",
            " ",
            dong_hoa
        ).strip()
        dong_chuan = _chuan_hoa_van_ban_ocr(dong_sach, co_ngu_canh_linh_kien=co_tin_hieu_toan_anh)
        if dong_chuan:
            dong_sach_list.append(dong_chuan)

    van_ban_sach_phang = _chuan_hoa_van_ban_ocr(
        " ".join(dong_sach_list),
        co_ngu_canh_linh_kien=co_tin_hieu_toan_anh
    )

    models: list[str] = []
    for m in re.findall(
        r"\b(?:GEFORCE\s*)?(?:RTX|GTX)\b[^0-9]{0,25}(\d{3,4}(?:\s*(?:TI|SUPER))?)",
        van_ban_sach_phang
    ):
        model_num = m[0] if isinstance(m, tuple) else m
        cum = re.sub(r"\s+", " ", f"RTX {model_num}").strip()
        if cum not in models:
            models.append(cum)

    for cum in re.findall(
        r"\b(?:GTX\s*\d{3,4}(?:\s*(?:TI|SUPER))?|RX\s*\d{3,4}(?:\s*XT)?|"
        r"RYZEN\s*(?:AI\s*)?\d\s*\d{4}[A-Z0-9]*|CORE\s*(?:ULTRA\s*\d|I\d)[\-\s]\d{3,5}[A-Z0-9]*|"
        r"CS(?:3140|2241|1031)|(?:VG|GP|GN|U|S|G)\d{2}[A-Z0-9\-]{2,10}|"
        r"G\d{3}(?:\s*PRO\s*X\s*SUPERLIGHT)?|MX\s*MASTER\s*\d[A-Z]*)\b",
        van_ban_sach_phang
    ):
        cum_chuan = re.sub(r"\s+", " ", cum).strip()
        if cum_chuan not in models:
            models.append(cum_chuan)

    dong_san_pham: list[str] = []
    for special_line in [
        "XLR8 GAMING VERTO", "XLR8 GAMING", "XLR8", "ROG ASTRAL", "TUF GAMING",
        "ULTRAGEAR", "ULTRASHARP", "FURY BEAST", "VENGEANCE LPX", "MX MASTER"
    ]:
        if re.search(rf"\b{re.escape(special_line)}\b", van_ban_sach_phang):
            dong_san_pham.append(special_line)

    for h in re.findall(DOMAIN_BRANDS_PATTERN, van_ban_sach_phang):
        h_clean = re.sub(r"\s+", " ", h).strip()
        if any(re.search(rf"\b{re.escape(h_clean)}\b", sp) for sp in dong_san_pham):
            continue
        if h_clean not in dong_san_pham:
            dong_san_pham.append(h_clean)

    part_numbers: list[str] = []
    for dong_sach in dong_sach_list:
        for ma in re.findall(
            r"\b(?:P/N|PN|MODEL|M/N|MDL|PART\s*NO|FRU|DP/N)\s*[:\-]?\s*([A-Z0-9\-\/\.]{4,28})",
            dong_sach
        ):
            ma_clean = ma.strip("-/.")
            if _la_ma_ky_thuat_hop_le(ma_clean) and ma_clean not in part_numbers:
                part_numbers.append(ma_clean)

    thong_so: list[str] = []
    for ts in re.findall(
        r"\b(?:\d{1,3}\s*(?:GB|TB)|DDR[345](?:\s*\d{4})?|GDDR[567]|\d{2,3}\s*HZ|1440P|2160P|1080P|4K|2K|FHD|QHD|NVME|\d{2,5}\s*DPI)\b",
        van_ban_sach_phang
    ):
        ts_clean = re.sub(r"\s+", " ", ts).strip()
        if ts_clean not in thong_so:
            thong_so.append(ts_clean)

    loai = phan_loai_domain_linh_kien(van_ban_sach_phang)
    ung_vien_gheps: list[str] = []

    if loai in {"RAM", "STORAGE", "MOUSE"} and part_numbers:
        ung_vien_gheps.append(part_numbers[0])
    if dong_san_pham and models:
        ung_vien_gheps.append(f"{dong_san_pham[0]} {models[0]}")
    if models and thong_so:
        ung_vien_gheps.append(f"{models[0]} {thong_so[0]}")
    if dong_san_pham and models and thong_so:
        ung_vien_gheps.append(f"{dong_san_pham[0]} {models[0]} {thong_so[0]}")

    for pn in part_numbers:
        ung_vien_gheps.append(pn)

    for m in models:
        ung_vien_gheps.append(m)

    for d in dong_san_pham:
        ung_vien_gheps.append(d)

    for t in thong_so:
        ung_vien_gheps.append(t)

    for dong_sach in dong_sach_list:
        for tok in re.findall(r"[A-Z0-9\-\/\.]{4,28}", dong_sach):
            tok_clean = tok.strip("-/.")
            if _la_ma_ky_thuat_hop_le(tok_clean):
                ung_vien_gheps.append(tok_clean)

    return _khu_trung_cum_tu_va_token(ung_vien_gheps, top_k=top_k)


def _trich_xuat_ung_vien_pc(chu_da_dong: str) -> list[tuple[str, int]]:
    ung_vien_diem: dict[str, int] = {}

    for dong in chu_da_dong.splitlines():
        dong_hoa = dong.upper().strip()
        if not dong_hoa or dong_hoa.startswith("[CHE DO"):
            continue

        dong_sach = re.sub(
            r"\b(?:S/N|SN|SERIAL|MAC|UUID|EUI)\s*[:\-]?\s*[A-Z0-9\-:\.]+",
            " ",
            dong_hoa
        ).strip()
        dong_sach = _chuan_hoa_van_ban_ocr(dong_sach)

        neo_matches = re.findall(
            r"\b(?:P/N|PN|MODEL|M/N|MDL|PART\s*NO|FRU|DP/N|FCC\s*ID|IC)\s*[:\-]?\s*([A-Z0-9\-\/\.]{4,28})",
            dong_sach
        )
        for ma in neo_matches:
            ma = ma.strip("-/.")
            if _la_ma_ky_thuat_hop_le(ma):
                ung_vien_diem[ma] = max(ung_vien_diem.get(ma, 0), 35)

        cum_gpu_cpu = re.findall(
            r"\b(?:RTX|GTX)\s*\d{4}(?:\s*(?:TI|SUPER))?|\bRX\s*\d{4}(?:\s*XT)?|\bRYZEN\s*\d\s*\d{4}[A-Z]*",
            dong_sach
        )
        for cum in cum_gpu_cpu:
            cum_chuan = re.sub(r"\s+", " ", cum).strip()
            ung_vien_diem[cum_chuan] = max(ung_vien_diem.get(cum_chuan, 0), 25)
            ung_vien_diem[cum_chuan.replace(" ", "")] = max(ung_vien_diem.get(cum_chuan.replace(" ", ""), 0), 25)

        tokens_tho = re.findall(r"[A-Z0-9\-\/\.]{4,28}", dong_sach)
        hop_le = []
        tu_thuan_chu = 0

        for tok in tokens_tho:
            tok = tok.strip("-/.")
            if _la_ma_ky_thuat_hop_le(tok):
                hop_le.append(tok)
            elif tok.isalpha():
                tu_thuan_chu += 1

        co_don_vi = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:V|A|W|GB|TB|MB|MHZ|GHZ|REV)\b", dong_sach))
        if (
            not co_don_vi
            and tu_thuan_chu == 0
            and 4 <= len(dong_sach) <= 35
            and re.search(r"[A-Z]", dong_sach)
            and re.search(r"[0-9]", dong_sach)
        ):
            ung_vien_diem[dong_sach] = max(ung_vien_diem.get(dong_sach, 0), 30)

        bonus_dong = 22 if (len(hop_le) == 1 and tu_thuan_chu <= 2) else (14 if len(hop_le) == 1 else 5)
        for ma in hop_le:
            ung_vien_diem[ma] = max(ung_vien_diem.get(ma, 0), bonus_dong)

    return sorted(ung_vien_diem.items(), key=lambda x: x[1], reverse=True)


def tim_ma(chu: str) -> str | None:
    if not chu or not chu.strip():
        return None

    danh_sach_ma = lay_danh_sach_ma()
    if not danh_sach_ma:
        return None

    ung_vien_list = _trich_xuat_ung_vien_pc(chu)
    if not ung_vien_list:
        return None

    map_nguoc: dict[str, list[str]] = defaultdict(list)
    for ma in danh_sach_ma:
        ma_chuan = ma.translate(BANG_SUA_LOI_MOI_TRUONG)
        map_nguoc[ma_chuan].append(ma)

    ds_ma_chuan_hoa = list(map_nguoc.keys())

    ma_tot_nhat = None
    diem_cao_nhat = 0.0

    for uv, bonus in ung_vien_list:
        if len(uv) < 7:
            nguong_thich_ung = 88.0
        elif len(uv) <= 11:
            nguong_thich_ung = 80.0
        else:
            nguong_thich_ung = 78.0

        if uv in danh_sach_ma:
            return uv

        uv_chuan = uv.translate(BANG_SUA_LOI_MOI_TRUONG)
        if len(uv) >= 7 and uv_chuan in map_nguoc:
            ung_vien_trung = [m for m in map_nguoc[uv_chuan] if _khop_so_hieu_cot_loi(uv, m)]
            if ung_vien_trung:
                return max(ung_vien_trung, key=lambda m: fuzz.ratio(uv, m))

        kq_goc = process.extractOne(uv, danh_sach_ma, scorer=fuzz.ratio)
        if kq_goc:
            ma_khop, diem_goc, _ = kq_goc
            if _khop_so_hieu_cot_loi(uv, ma_khop):
                tong_diem = min(100.0, diem_goc + (bonus * 0.15))
                if tong_diem >= nguong_thich_ung and tong_diem > diem_cao_nhat:
                    diem_cao_nhat = tong_diem
                    ma_tot_nhat = ma_khop

        kq_chuan = process.extractOne(uv_chuan, ds_ma_chuan_hoa, scorer=fuzz.ratio)
        if kq_chuan:
            ma_chuan_khop, diem_chuan, _ = kq_chuan
            ung_vien_trung = [m for m in map_nguoc[ma_chuan_khop] if _khop_so_hieu_cot_loi(uv, m)]
            if ung_vien_trung:
                thuong_quang_hoc = 2.0 if (diem_chuan == 100.0 and len(uv) >= 5) else -2.5
                tong_diem = min(98.5, diem_chuan + thuong_quang_hoc + (bonus * 0.15))
                if tong_diem >= nguong_thich_ung and tong_diem > diem_cao_nhat:
                    diem_cao_nhat = tong_diem
                    ma_tot_nhat = max(ung_vien_trung, key=lambda m: fuzz.ratio(uv, m))

    return ma_tot_nhat
