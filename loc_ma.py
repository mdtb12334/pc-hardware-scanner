import re
import unicodedata
from collections import defaultdict
from rapidfuzz import process, fuzz
from kho_du_lieu import lay_danh_sach_ma, lay_danh_sach_ma_chinh, tra_cuu

BANG_SUA_LOI_MOI_TRUONG = str.maketrans({
    "O": "0",
    "D": "0",
    "Q": "0",
    "I": "1",
    "L": "1",
    "Z": "2",
    "S": "5",
    "G": "6",
    "B": "8",
})

_BANG_CHU_SO_CO_BAN = str.maketrans({"O": "0", "D": "0", "Q": "0"})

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
    "SUPERL1GHT": "SUPERLIGHT",
    "L1GHTSPEED": "LIGHTSPEED",
    "L1GHTSYNC": "LIGHTSYNC",
}

UNIT_CLEANUP_MAP = {
    "46B": "4GB",
    "86B": "8GB",
    "126B": "12GB",
    "166B": "16GB",
    "246B": "24GB",
    "326B": "32GB",
    "646B": "64GB",
    "1286B": "128GB",
    "2406B": "240GB",
    "2566B": "256GB",
    "4806B": "480GB",
    "5006B": "500GB",
    "5126B": "512GB",
    "10006B": "1000GB",
    "1T8": "1TB",
    "2T8": "2TB",
    "4T8": "4TB",
    "DDRS": "DDR5",
}

DOMAIN_BRANDS_PATTERN = (
    r"(?<!\w)(?:ASUS|PNY|ROG|GIGABYTE|MSI|ASROCK|SAMSUNG|KINGSTON|CORSAIR|CRUCIAL|SK\s*HYNIX|"
    r"MICRON|INTEL|AMD|NVIDIA|GEFORCE|RADEON|WESTERN\s*DIGITAL|WD|REALTEK|DELL|"
    r"LG|LOGITECH|RAZER|SEAGATE|FURY|BEAST|VENGEANCE|LPX|XLR8|VERTO|REVEL|"
    r"CS3140|CS2241|CS1031|ULTRAGEAR|ULTRASHARP|TUF|STRIX|DUAL|PRIME|PHOENIX|"
    r"ASTRAL|AORUS|VENTUS|EAGLE|WINDFORCE|CHALLENGER|NITRO\+|PULSE|"
    r"SUPERLIGHT|DEATHADDER|VIPER|MX\s*MASTER|KATAR|LIGHTSPEED|LIGHTSYNC|HYPERSPEED)(?!\w)"
)

GENERIC_CHIP_SERIES = {"GEFORCE", "RADEON", "NVIDIA"}

BRAND_PREFIXES = (
    "SK HYNIX", "WESTERN DIGITAL", "ASUS", "PNY", "GIGABYTE", "MSI", "ASROCK",
    "SAMSUNG", "KINGSTON", "CORSAIR", "CRUCIAL", "MICRON", "INTEL", "AMD",
    "NVIDIA", "WD", "REALTEK", "DELL", "LG", "LOGITECH", "RAZER", "SEAGATE",
)

GPU_PARTNER_BRANDS = ("ASUS", "GIGABYTE", "MSI", "PNY", "ASROCK")

NOISE_TOKENS = {
    "MADE", "IN", "CHINA", "TAIWAN", "VIETNAM", "MALAYSIA", "KOREA", "THAILAND",
    "WARRANTY", "VOID", "IF", "REMOVED", "ROHS", "CE", "FCC", "SERIAL", "SN", "S/N",
    "REV", "VER", "VERSION", "LOT", "BATCH", "DATE", "MFG", "INPUT", "OUTPUT", "RATING",
}

GENERIC_ALPHA_TOKENS = NOISE_TOKENS | {
    "GEFORCE", "RADEON", "NVIDIA", "INTEL", "AMD", "ASUS", "MSI", "GIGABYTE", "ASROCK",
    "PNY", "SAMSUNG", "KINGSTON", "CORSAIR", "CRUCIAL", "SEAGATE", "LOGITECH", "RAZER",
    "DELL", "GAMING", "STUDIO", "WIRELESS", "WIRED", "BLACK", "WHITE", "EDITION",
    "SERIES", "GRAPHICS", "MEMORY", "MONITOR", "MOUSE", "RYZEN", "CORE", "ULTRA",
    "PHOENIX", "VENTUS", "EAGLE", "STRIX", "PRIME", "AORUS", "CHALLENGER", "PULSE",
    "ULTRAGEAR", "ULTRASHARP", "FURY", "BEAST", "VENGEANCE", "LIGHTSPEED", "LIGHTSYNC",
    "HYPERSPEED", "DLSS", "TRACING", "REVEL", "VERTO", "SUPER", "OC",
}

_UNIT_OR_SPEC_RE = re.compile(
    r"\d+(?:\.\d+)?\-?(?:GB|TB|MB|KB|MHZ|GHZ|W|V|A|MA|MM|BIT|HZ|REV|DPI|MS|INCH)"
    r"|\d{3,4}X\d{3,4}"
)

_FREQ_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:GHZ|MHZ)\b|\d+(?:\.\d+)?(?:GHZ|MHZ)\b")

_SERIAL_NOISE_RE = re.compile(
    r"\b(?:S/N|SERIAL(?:\s+(?:NO\.?|NUMBER))?|MAC|UUID|EUI)(?:\s*[:\-]\s*|\s+)[A-Z0-9\-:\.]+"
    r"|\bSN(?:\s*[:\-]\s*[A-Z0-9\-:\.]+|\s+[A-Z0-9\-:\.]{6,})"
)

_CACHE_KHO_KEY: tuple[str, ...] | None = None
_CACHE_KHO_DATA: tuple[set[str], dict[str, list[str]], dict[str, list[str]], list[str]] | None = None


def _lay_chi_muc_kho(
    danh_sach_ma: list[str],
) -> tuple[set[str], dict[str, list[str]], dict[str, list[str]], list[str]]:
    global _CACHE_KHO_KEY, _CACHE_KHO_DATA
    kho_key = tuple(danh_sach_ma)
    if _CACHE_KHO_KEY == kho_key and _CACHE_KHO_DATA is not None:
        return _CACHE_KHO_DATA

    danh_sach_ma_set = set(danh_sach_ma)
    map_nguoc: dict[str, list[str]] = defaultdict(list)
    map_khong_cach: dict[str, list[str]] = defaultdict(list)

    for ma in danh_sach_ma:
        ma_chuan = ma.translate(BANG_SUA_LOI_MOI_TRUONG)
        map_nguoc[ma_chuan].append(ma)
        ma_lien = ma.replace(" ", "")
        if ma_lien != ma:
            map_khong_cach[ma_lien].append(ma)

    ds_ma_chuan_hoa = list(map_nguoc.keys())
    _CACHE_KHO_KEY = kho_key
    _CACHE_KHO_DATA = (danh_sach_ma_set, map_nguoc, map_khong_cach, ds_ma_chuan_hoa)
    return _CACHE_KHO_DATA


def _xoa_so_serial_nhieu(dong_hoa: str) -> str:
    """Loại bỏ các cụm số serial/MAC khỏi một dòng OCR viết hoa mà không cắt nhầm mã SN*."""
    return _SERIAL_NOISE_RE.sub(" ", dong_hoa).strip()


def _tach_chu_ocr_dinh_lien(s: str) -> str:
    """Tách các cụm chữ in hoa hay bị RapidOCR ghép liền không khoảng trắng."""
    s = re.sub(r"([A-Z]{2,})(GEFORCE|RADEON)", r"\1 \2", s)
    s = re.sub(r"GEFORCE\s*(RTX|GTX)", r" GEFORCE \1 ", s)
    s = re.sub(r"RADEON\s*(RX)", r" RADEON \1 ", s)
    s = re.sub(r"INTEL\s*CORE\s*[I1]([3579])", r" INTEL CORE I\1", s)
    s = re.sub(r"AMD\s*RYZEN", " AMD RYZEN ", s)
    s = re.sub(r"\bRYZEN\s*([3579])\s*(\d{4}[A-Z0-9]*)\b", r" RYZEN \1 \2 ", s)
    s = re.sub(r"KINGSTON\s*FURY\s*BEAST", " KINGSTON FURY BEAST ", s)
    s = re.sub(r"CORSAIR\s*VENGEANCE", " CORSAIR VENGEANCE ", s)
    s = re.sub(r"LOGITECH\s*G\s*PRO", " LOGITECH G PRO ", s)
    s = re.sub(
        r"(?<![A-Z0-9\-/])(RTX|GTX|RX)\s*(\d{4})\s*(TI\s*SUPER|TI|T1|SUPER|5UPER|XTX|XT|GRE)?(\d{1,2}(?:GB|TB|G))\b",
        lambda m: " ".join(p for p in (m.group(1), m.group(2), m.group(3) or "", m.group(4)) if p),
        s,
    )
    s = re.sub(r"\b(\d{1,3}(?:GB|TB))(G?DDR[34567]X?|NVME|SATA)\b", r"\1 \2", s)
    return s


def _chuan_hoa_van_ban_ocr(van_ban: str, co_ngu_canh_linh_kien: bool = False) -> str:
    s = _tach_chu_ocr_dinh_lien(unicodedata.normalize("NFC", van_ban).upper())
    s = re.sub(r"\bPNV\b", " PNY ", s)
    s = re.sub(r"(?<![A-Z0-9\-/])RTX\s*([2345]\d{3})(?![A-Z0-9\-/])", r" RTX \1 ", s)
    s = re.sub(r"(?<![A-Z0-9\-/])GTX\s*([1]\d{3})(?![A-Z0-9\-/])", r" GTX \1 ", s)
    s = re.sub(r"(?<![A-Z0-9\-/])RX\s*([56789]\d{3})(?![A-Z0-9\-/])", r" RX \1 ", s)
    s = re.sub(r"((?:RTX|GTX|RX)\s*\d{4}\s*)T1\b", r"\1TI", s)
    s = re.sub(r"((?:RTX|GTX|RX)\s*\d{4}(?:\s*TI)?\s*)5UPER\b", r"\1SUPER", s)
    s = re.sub(r"\bDLSS\s*4(?:\s+1\b)?", " DLSS 4 ", s)
    s = re.sub(r"\bRAY\s*TRACING(?:\s+1\b)?", " RAY TRACING ", s)

    s = re.sub(r"([A-Z0-9]{3,})(\d+(?:\.\d+)?)(GHZ|MHZ)\b", r" \1 \2 \3 ", s)
    s = re.sub(r"\b(\d+(?:\.\d+)?)(GHZ|MHZ)\b", r" \1 \2 ", s)

    co_tin_hieu_gpu_hoac_linh_kien = co_ngu_canh_linh_kien or bool(
        re.search(
            r"\b(?:GEFORCE|RTX|GTX|RADEON|RX|RYZEN|CORE|ULTRA|PNY|XLR8|VERTO|REVEL|TUF|ROG|STRIX|DUAL|PRIME|PHOENIX|ASTRAL|AORUS|GDDR[4567]|DDR[345]|NVME|DPI|HZ|GHZ|MHZ|INTEL|CPU|LGA|SUS)\b|\b\d{3,4}\b",
            s,
        )
    )
    if co_tin_hieu_gpu_hoac_linh_kien:
        s = re.sub(r"\bSUS\b", " ASUS ", s)
        s = re.sub(r"\b1([3579])([\-\s]\d{4,5}[A-Z0-9]*)\b", r"I\1\2", s)

    tokens = []
    for tok in re.findall(r"[A-Z0-9\-\/\.\+\"]+", s):
        tok_clean = UNIT_CLEANUP_MAP.get(tok, TOKEN_CORRECTIONS.get(tok, tok))
        tokens.append(tok_clean)

    return re.sub(r"\s+", " ", " ".join(tokens)).strip()


def _la_ma_ky_thuat_hop_le(tok: str) -> bool:
    if len(tok) < 4 or tok in NOISE_TOKENS:
        return False
    if _UNIT_OR_SPEC_RE.fullmatch(tok) or _FREQ_TOKEN_RE.search(tok):
        return False
    if re.fullmatch(r"\d{3}-\d{6,12}", tok):
        return True
    return bool(re.search(r"[A-Z]", tok) and re.search(r"[0-9]", tok))


def _trich_duoi_gpu(s: str) -> list[str]:
    s_chuan = re.sub(r"((?:RTX|GTX|RX)\s*\d{4}\s*)T1\b", r"\1TI", s)
    s_chuan = re.sub(r"((?:RTX|GTX|RX)\s*\d{4}(?:\s*TI)?\s*)5UPER\b", r"\1SUPER", s_chuan)
    return re.findall(r"(?:RTX|GTX|RX)\s*\d{4}\s*(TI\s*SUPER|TI|SUPER|XTX|XT|GRE)\b", s_chuan)


def _trich_cpu_intel(s: str) -> list[tuple[str, str, str]]:
    ket_qua: list[tuple[str, str, str]] = []
    for ho, so_raw, duoi in re.findall(r"(?:^|[^A-Z0-9]|CORE)[I1]([3579])[\-\s]?([0-9ODQ]{4,5})([A-Z]{0,2})(?![A-Z0-9])", s):
        if sum(1 for c in so_raw if c.isdigit()) >= 3:
            ket_qua.append((ho, so_raw.translate(_BANG_CHU_SO_CO_BAN), duoi))
    return ket_qua


def _trich_cpu_ryzen(s: str) -> list[tuple[str, str, str]]:
    ket_qua: list[tuple[str, str, str]] = []
    for ho, so_raw, duoi in re.findall(r"RYZEN\s*([3579])\s*([0-9ODQ]{4})([A-Z0-9]{0,3})(?![A-Z0-9])", s):
        if sum(1 for c in so_raw if c.isdigit()) >= 3:
            ket_qua.append((ho, so_raw.translate(_BANG_CHU_SO_CO_BAN), duoi))
    return ket_qua


def _trich_dung_luong_gach_cheo(s: str) -> list[str]:
    return [m.translate(_BANG_CHU_SO_CO_BAN) for m in re.findall(r"/([0-9ODQ]{1,4}[GT]?B?)\b", s)]


def _trich_dung_luong_tb_ma(s: str) -> list[tuple[str, str]]:
    return [(a, b.translate(_BANG_CHU_SO_CO_BAN)) for a, b in re.findall(r"([1-9])T([0-9ODQ])", s)]


def _trich_dung_luong_ro(s: str) -> list[tuple[str, str]]:
    return re.findall(r"(?<!\d)(\d{1,4})\s*(GB|TB)(?![A-Z0-9])", s)


def _trich_cum_so_cot_loi(s: str) -> list[str]:
    """Trích các chuỗi >= 4 chữ số, có xử lý ký tự dễ nhầm quang học trong cụm nhiều chữ số thật."""
    ket_qua: list[str] = []
    for cum in re.findall(r"[0-9ODQILZSGB]{4,}", s):
        so_chu_so_that = sum(1 for c in cum if c.isdigit())
        if so_chu_so_that >= 2 and so_chu_so_that * 2 >= len(cum):
            ket_qua.append(cum.translate(BANG_SUA_LOI_MOI_TRUONG))
    return ket_qua


def _khop_so_hieu_cot_loi(uv: str, ma_kho: str) -> bool:
    if _trich_duoi_gpu(uv) != _trich_duoi_gpu(ma_kho):
        return False

    intel_uv = _trich_cpu_intel(uv)
    intel_kho = _trich_cpu_intel(ma_kho)
    if intel_uv and intel_kho and intel_uv != intel_kho:
        return False

    ryzen_uv = _trich_cpu_ryzen(uv)
    ryzen_kho = _trich_cpu_ryzen(ma_kho)
    if ryzen_uv and ryzen_kho and ryzen_uv != ryzen_kho:
        return False

    if _trich_dung_luong_gach_cheo(uv) != _trich_dung_luong_gach_cheo(ma_kho):
        return False

    tb_uv = _trich_dung_luong_tb_ma(uv)
    tb_kho = _trich_dung_luong_tb_ma(ma_kho)
    if tb_uv and tb_kho and tb_uv != tb_kho:
        return False

    dl_uv = _trich_dung_luong_ro(uv)
    dl_kho = _trich_dung_luong_ro(ma_kho)
    if dl_uv and dl_kho and dl_uv != dl_kho:
        return False

    so_uv = _trich_cum_so_cot_loi(uv)
    so_kho = _trich_cum_so_cot_loi(ma_kho)
    if so_uv and so_kho:
        return so_uv[0] == so_kho[0]
    return True


def _khu_trung_cum_tu_va_token(ung_vien: list[str], top_k: int) -> list[str]:
    cleaned_list: list[str] = []
    for kw in ung_vien:
        k = re.sub(r"\s+", " ", str(kw).strip()).upper()
        if not k:
            continue
        toks = k.split()
        toks_dedup: list[str] = []
        i = 0
        while i < len(toks):
            if (
                i + 1 < len(toks)
                and len(toks_dedup) >= 2
                and toks_dedup[-2:] == toks[i : i + 2]
            ):
                i += 2
                continue
            if not toks_dedup or toks_dedup[-1] != toks[i]:
                toks_dedup.append(toks[i])
            i += 1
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
    if re.search(r"(?<!\w)(?:GEFORCE|RTX|GTX|RADEON|RX\s*\d{3,4}|GDDR[567]|AORUS|VENTUS|EAGLE|WINDFORCE|CHALLENGER|NITRO\+|PULSE|VERTO|REVEL)(?!\w)", s):
        return "GPU"
    if re.search(r"(?<!\w)(?:RYZEN|CORE\s*(?:I\d|ULTRA)|I[3579][\-\s]\d{4,5}[A-Z]*|LGA\s*1\d{3}|AM[45]|THREADRIPPER|XEON)(?!\w)", s):
        return "CPU"
    if re.search(r"(?<!\w)(?:DDR[345]|SO-?DIMM|UDIMM|CL\d{2}|FURY\s*BEAST|VENGEANCE|XLR8\s*GAMING)(?!\w)", s):
        return "RAM"
    if re.search(r"(?<!\w)(?:NVME|M\.2|SATA|BARRACUDA(?:1TB)?|SN\d{3}X?|SNV\dS?(?:/\d{3,4}G)?|9[89]0\s*PRO|CS3140|CS2241|CS1031)(?!\w)", s):
        return "STORAGE"
    if re.search(r"(?<!\w)(?:ULTRAGEAR|ULTRASHARP|FHD|QHD|4K|2K|IPS|NANO\s*IPS|QD-?OLED|\d{2,3}\s*HZ|\d{2}(?:\.\d)?\s*(?:\"|INCH))(?!\w)", s):
        return "MONITOR"
    if re.search(r"(?<!\w)(?:DPI|LIGHTSPEED|LIGHTSYNC|HYPERSPEED|SUPERLIGHT|DEATHADDER|VIPER|MX\s*MASTER|KATAR)(?!\w)", s):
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
            r"\b(?:GEFORCE|RTX|GTX|RADEON|RX|RYZEN|CORE|ULTRA|PNY|XLR8|VERTO|REVEL|TUF|ROG|STRIX|DUAL|PRIME|PHOENIX|ASTRAL|AORUS|GDDR[4567]|DDR[345]|NVME|DPI|HZ|GHZ|MHZ|INTEL|CPU|LGA|SUS)\b|\b\d{3,4}\b",
            van_ban_tong,
        )
    )

    dong_sach_list: list[str] = []
    for dong in chu_da_dong.splitlines():
        dong_hoa = dong.upper().strip()
        if not dong_hoa or dong_hoa.startswith("[CHE DO"):
            continue
        dong_sach = _xoa_so_serial_nhieu(dong_hoa)
        dong_chuan = _chuan_hoa_van_ban_ocr(dong_sach, co_ngu_canh_linh_kien=co_tin_hieu_toan_anh)
        if dong_chuan:
            dong_sach_list.append(dong_chuan)

    van_ban_sach_phang = _chuan_hoa_van_ban_ocr(
        " ".join(dong_sach_list),
        co_ngu_canh_linh_kien=co_tin_hieu_toan_anh,
    )

    models: list[str] = []
    for ho, model_num in re.findall(
        r"\b(?:GEFORCE\s*)?(RTX|GTX)\b[^0-9]{0,25}"
        r"((?:[2345]0\d0|10[5678]0|16[356]0|[79]\d0)(?:\s*(?:TI\s*SUPER|TI|SUPER))?)(?![A-Z0-9])",
        van_ban_sach_phang,
    ):
        cum = re.sub(r"\s+", " ", f"{ho} {model_num}").strip()
        if cum not in models:
            models.append(cum)

    for cum in re.findall(
        r"\b(?:GTX\s*\d{3,4}(?:\s*(?:TI|SUPER))?|RX\s*\d{3,4}(?:\s*(?:XTX|XT|GRE))?|"
        r"RYZEN\s*(?:AI\s*)?\d\s*\d{4}[A-Z0-9]*|(?:CORE\s*)?(?:ULTRA\s*\d|I[3579])[\-\s]\d{4,5}[A-Z0-9]*|"
        r"9[89]0\s*(?:PRO|EVO(?:\s*PLUS)?)|SN\d{3}X?|SNV\dS?(?:/\d{3,4}G)?|"
        r"CS(?:3140|2241|1031)|(?:VG|GP|GN|U|S)\d{2}[A-Z0-9\-]{2,10}|(?:24GN|27GP)\d{2,3}[A-Z0-9\-]*|G24F\s*2|"
        r"G\d{3}(?:\s*PRO\s*X\s*SUPERLIGHT)?|G\s*PRO\s*X\s*SUPERLIGHT(?:\s*2)?|"
        r"MX\s*MASTER\s*\d[A-Z]*|DEATHADDER\s*(?:ESSENTIAL|V\d(?:\s*PRO)?)|"
        r"VIPER\s*(?:MINI|V\d(?:\s*PRO)?)|KATAR\s*PRO(?:\s*WIRELESS)?)\b",
        van_ban_sach_phang,
    ):
        cum_chuan = re.sub(r"^(I[3579])\s+", r"\1-", re.sub(r"\s+", " ", cum).strip())
        if cum_chuan not in models:
            models.append(cum_chuan)

    dong_san_pham: list[str] = []
    for special_line in [
        "XLR8 GAMING VERTO", "XLR8 GAMING", "XLR8", "ROG ASTRAL", "TUF GAMING",
        "ULTRAGEAR", "ULTRASHARP", "FURY BEAST", "VENGEANCE LPX", "MX MASTER",
    ]:
        if re.search(rf"(?<!\w){re.escape(special_line)}(?!\w)", van_ban_sach_phang):
            dong_san_pham.append(special_line)

    for h in re.findall(DOMAIN_BRANDS_PATTERN, van_ban_sach_phang):
        h_clean = re.sub(r"\s+", " ", h).strip()
        if any(re.search(rf"(?<!\w){re.escape(h_clean)}(?!\w)", sp) for sp in dong_san_pham):
            continue
        if h_clean not in dong_san_pham:
            dong_san_pham.append(h_clean)

    dong_san_pham = (
        [d for d in dong_san_pham if d not in GENERIC_CHIP_SERIES]
        + [d for d in dong_san_pham if d in GENERIC_CHIP_SERIES]
    )

    part_numbers: list[str] = []
    for dong_sach in dong_sach_list:
        for ma in re.findall(
            r"\b(?:P/N|PN|MODEL|M/N|MDL|PART\s*NO|FRU|DP/N)\s*[:\-]?\s*([A-Z0-9\-\/\.]{4,28})",
            dong_sach,
        ):
            ma_clean = ma.strip("-/.")
            if _la_ma_ky_thuat_hop_le(ma_clean) and ma_clean not in part_numbers:
                part_numbers.append(ma_clean)

    pn_doc_lap: list[str] = []
    for dong_sach in dong_sach_list:
        for tok in re.findall(r"[A-Z0-9\-\/\.]{4,28}", dong_sach):
            tok_clean = tok.strip("-/.")
            if (
                _la_ma_ky_thuat_hop_le(tok_clean)
                and (len(tok_clean) >= 7 or "-" in tok_clean or "/" in tok_clean)
                and tok_clean not in part_numbers
                and tok_clean not in pn_doc_lap
            ):
                pn_doc_lap.append(tok_clean)

    thong_so: list[str] = []
    for ts in re.findall(
        r"\b(?:\d{1,3}\s*(?:GB|TB)|DDR[345](?:\s*\d{4})?|GDDR[567]|\d{2,3}\s*HZ|1440P|2160P|1080P|4K|2K|FHD|QHD|NVME|\d{2,5}\s*DPI)\b",
        van_ban_sach_phang,
    ):
        ts_clean = re.sub(r"\s+", " ", ts).strip()
        if ts_clean not in thong_so:
            thong_so.append(ts_clean)

    loai = phan_loai_domain_linh_kien(van_ban_sach_phang)
    ung_vien_gheps: list[str] = []

    hang_chinh = dong_san_pham[0] if dong_san_pham else None
    model_chinh = models[0] if models else None
    thong_so_chinh = thong_so[0] if thong_so else None

    if hang_chinh and model_chinh:
        if re.search(rf"(?<!\w){re.escape(hang_chinh)}(?!\w)", model_chinh):
            ung_vien_gheps.append(model_chinh)
        else:
            ung_vien_gheps.append(f"{hang_chinh} {model_chinh}")
    if model_chinh and thong_so_chinh:
        ung_vien_gheps.append(f"{model_chinh} {thong_so_chinh}")
    if hang_chinh and model_chinh and thong_so_chinh:
        if re.search(rf"(?<!\w){re.escape(hang_chinh)}(?!\w)", model_chinh):
            ung_vien_gheps.append(f"{model_chinh} {thong_so_chinh}")
        else:
            ung_vien_gheps.append(f"{hang_chinh} {model_chinh} {thong_so_chinh}")

    for pn in part_numbers:
        ung_vien_gheps.append(pn)

    for pn in pn_doc_lap:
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

    if loai == "GENERAL" and not (models or part_numbers or pn_doc_lap or dong_san_pham or thong_so):
        return []

    return _khu_trung_cum_tu_va_token(ung_vien_gheps, top_k=top_k)


def _go_tien_to_hang(dong_sach: str) -> str | None:
    for hang in BRAND_PREFIXES:
        if dong_sach == hang:
            return None
        if dong_sach.startswith(hang + " "):
            phan_con_lai = dong_sach[len(hang) + 1 :].strip()
            if len(phan_con_lai) >= 4:
                return phan_con_lai
    return None


def _trich_xuat_ung_vien_pc(chu_da_dong: str) -> list[tuple[str, int]]:
    ung_vien_diem: dict[str, int] = {}

    def _them_ung_vien(ma: str, diem: int) -> None:
        ma_clean = re.sub(r"\s+", " ", ma.strip(" -/.+\"")).strip()
        if len(ma_clean) >= 4 and ma_clean not in NOISE_TOKENS and not _FREQ_TOKEN_RE.search(ma_clean):
            ung_vien_diem[ma_clean] = max(ung_vien_diem.get(ma_clean, 0), diem)

    van_ban_tong = " ".join(
        line.upper().strip()
        for line in chu_da_dong.splitlines()
        if line.strip() and not line.strip().upper().startswith("[CHE DO")
    )
    co_tin_hieu_toan_anh = bool(
        re.search(
            r"\b(?:GEFORCE|RTX|GTX|RADEON|RX|RYZEN|CORE|ULTRA|PNY|XLR8|VERTO|REVEL|TUF|ROG|STRIX|DUAL|PRIME|PHOENIX|ASTRAL|AORUS|GDDR[4567]|DDR[345]|NVME|DPI|HZ|GHZ|MHZ|INTEL|CPU|LGA|SUS)\b|\b\d{3,4}\b",
            van_ban_tong,
        )
    )

    dong_sach_list: list[str] = []
    hang_gpu_thay: list[str] = []
    chip_gpu_thay: list[str] = []

    for dong in chu_da_dong.splitlines():
        dong_hoa = dong.upper().strip()
        if not dong_hoa or dong_hoa.startswith("[CHE DO"):
            continue

        dong_sach = _xoa_so_serial_nhieu(dong_hoa)
        dong_sach = _chuan_hoa_van_ban_ocr(dong_sach, co_ngu_canh_linh_kien=co_tin_hieu_toan_anh)
        if not dong_sach:
            continue
        dong_sach_list.append(dong_sach)

        for hang in GPU_PARTNER_BRANDS:
            if re.search(rf"\b{hang}\b", dong_sach) and hang not in hang_gpu_thay:
                hang_gpu_thay.append(hang)

        neo_matches = re.findall(
            r"\b(?:P/N|PN|MODEL|M/N|MDL|PART\s*NO|FRU|DP/N|FCC\s*ID|IC)\s*[:\-]?\s*([A-Z0-9\-\/\.]{4,28})",
            dong_sach,
        )
        for ma in neo_matches:
            ma = ma.strip("-/.")
            if _la_ma_ky_thuat_hop_le(ma):
                _them_ung_vien(ma, 35)

        cum_gpu_cpu = re.findall(
            r"\b(?:RTX|GTX)\s*\d{4}(?:\s*(?:TI\s*SUPER|TI|SUPER))?"
            r"|\bRX\s*\d{4}(?:\s*(?:XTX|XT|GRE))?"
            r"|\bRYZEN\s*\d\s*\d{4}[A-Z0-9]*"
            r"|\bI[3579][\-\s]\d{4,5}[A-Z0-9]*",
            dong_sach,
        )
        for cum in cum_gpu_cpu:
            cum_chuan = re.sub(r"\s+", " ", cum).strip()
            _them_ung_vien(cum_chuan, 28)
            _them_ung_vien(cum_chuan.replace(" ", ""), 27)
            if re.match(r"^(?:RTX|GTX|RX)\s+\d{4}", cum_chuan) and cum_chuan not in chip_gpu_thay:
                chip_gpu_thay.append(cum_chuan)
            if re.match(r"^I[3579]\s+\d", cum_chuan):
                _them_ung_vien(re.sub(r"^(I[3579])\s+", r"\1-", cum_chuan), 30)

        tokens_tho = re.findall(r"[A-Z0-9\-\/\.]{4,28}", dong_sach)
        hop_le: list[str] = []
        chu_thuan: list[str] = []
        so_thuan: list[str] = []

        for tok in tokens_tho:
            tok = tok.strip("-/.")
            if _la_ma_ky_thuat_hop_le(tok):
                hop_le.append(tok)
            elif tok.isalpha():
                chu_thuan.append(tok)
            elif tok.isdigit() and len(tok) >= 6:
                so_thuan.append(tok)

        tu_thuan_chu = len(chu_thuan)
        co_don_vi = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:V|A|W|GB|TB|MB|MHZ|GHZ|REV)\b", dong_sach))
        if (
            not co_don_vi
            and tu_thuan_chu == 0
            and 4 <= len(dong_sach) <= 35
            and re.search(r"[A-Z]", dong_sach)
            and re.search(r"[0-9]", dong_sach)
        ):
            _them_ung_vien(dong_sach, 30)

        toks_dong = [t.strip("-/.+\"") for t in dong_sach.split() if t.strip("-/.+\"")]
        co_tu_dac_hieu = any(t not in GENERIC_ALPHA_TOKENS and not _UNIT_OR_SPEC_RE.fullmatch(t) for t in toks_dong)
        if 4 <= len(dong_sach) <= 45 and co_tu_dac_hieu:
            _them_ung_vien(dong_sach, 27)
            dong_khong_cach = dong_sach.replace(" ", "")
            if len(dong_khong_cach) >= 8:
                _them_ung_vien(dong_khong_cach, 26)

        khong_hang = _go_tien_to_hang(dong_sach)
        if khong_hang:
            _them_ung_vien(khong_hang, 28)
            khong_hang_lien = khong_hang.replace(" ", "")
            if len(khong_hang_lien) >= 6:
                _them_ung_vien(khong_hang_lien, 27)

        bonus_dong = 22 if (len(hop_le) == 1 and tu_thuan_chu <= 2) else (14 if len(hop_le) == 1 else 5)
        for ma in hop_le:
            bonus_ma = 28 if (len(ma) >= 8 or "-" in ma or "/" in ma) else bonus_dong
            _them_ung_vien(ma, bonus_ma)

        for tok in chu_thuan:
            if len(tok) >= 5 and tok not in GENERIC_ALPHA_TOKENS:
                _them_ung_vien(tok, 18)

        for tok in so_thuan:
            _them_ung_vien(tok, 18)

    for idx in range(len(dong_sach_list) - 1):
        m_chip = re.search(
            r"\b((?:RTX|GTX)\s*\d{4}(?:\s*(?:TI\s*SUPER|TI|SUPER))?|RX\s*\d{4}(?:\s*(?:XTX|XT|GRE))?)\b",
            dong_sach_list[idx],
        )
        if m_chip:
            chip_chuan = re.sub(r"\s+", " ", m_chip.group(1)).strip()
            dong_sau = dong_sach_list[idx + 1]
            ghep = f"{chip_chuan} {dong_sau}"
            if 10 <= len(ghep) <= 45:
                _them_ung_vien(ghep, 29)
            ghep_khong_hang = _go_tien_to_hang(dong_sau)
            if ghep_khong_hang:
                ghep2 = f"{chip_chuan} {ghep_khong_hang}"
                if 10 <= len(ghep2) <= 45:
                    _them_ung_vien(ghep2, 29)

    for hang in hang_gpu_thay:
        for chip in chip_gpu_thay:
            _them_ung_vien(f"{hang} {chip}", 26)

    return sorted(ung_vien_diem.items(), key=lambda x: x[1], reverse=True)


def tim_so_hieu_hien_thi(chu: str) -> str | None:
    """Trả về số hiệu OCR tổng quát để hiển thị khi chưa khớp chính xác vào kho."""
    if not chu or not chu.strip():
        return None

    sach = _chuan_hoa_van_ban_ocr(chu, co_ngu_canh_linh_kien=True)
    gpu = re.search(
        r"\b((?:RTX|GTX)\s*\d{4}(?:\s*(?:TI\s*SUPER|TI|SUPER))?"
        r"|RX\s*\d{4}(?:\s*(?:XTX|XT|GRE))?)\b",
        sach,
    )
    if gpu:
        return re.sub(r"\s+", " ", gpu.group(1)).strip()

    cpu = re.search(r"\b(I[3579][\-\s]\d{4,5}[A-Z0-9]*)\b", sach)
    if cpu:
        return re.sub(r"^(I[3579])\s+", r"\1-", " ".join(cpu.group(1).split()))

    cpu = re.search(r"\bRYZEN\s*[3579]\s*\d{4}[A-Z0-9]*\b", sach)
    if cpu:
        return re.sub(r"\s+", " ", cpu.group(0)).strip()

    return None


def tim_ma(chu: str) -> str | None:
    if not chu or not chu.strip():
        return None

    sach = _chuan_hoa_van_ban_ocr(chu, co_ngu_canh_linh_kien=True)
    if re.search(r"\bG\s*PRO\s*X\s*SUPERLIGHT\s*2(?:\b|$)", sach):
        return None

    danh_sach_ma = lay_danh_sach_ma()
    if not danh_sach_ma:
        return None

    van_ban_lien = re.sub(r"[^A-Z0-9]", "", chu.upper())
    ma_truc_tiep = []
    for ma in lay_danh_sach_ma_chinh():
        ma_lien = re.sub(r"[^A-Z0-9]", "", ma.upper())
        thong_tin = tra_cuu(ma)
        la_serial_mouse = bool(thong_tin and thong_tin.get("loai_linh_kien") == "MOUSE")
        co_nhan_serial = bool(re.search(r"(?:S/N|SERIAL|SN)\s*[:\-]?", chu.upper()))
        if (
            len(ma_lien) >= 8
            and ma_lien in van_ban_lien
            and not (la_serial_mouse and co_nhan_serial)
            and _khop_so_hieu_cot_loi(chu.upper(), ma)
        ):
            ma_truc_tiep.append((ma, len(ma_lien)))
    if ma_truc_tiep:
        ma_truc_tiep.sort(key=lambda item: item[1], reverse=True)
        ma_tot_nhat = ma_truc_tiep[0][0]
        thong_tin = tra_cuu(ma_tot_nhat)
        if thong_tin:
            return thong_tin["ma_linh_kien"]

    ung_vien_list = _trich_xuat_ung_vien_pc(chu)
    if not ung_vien_list:
        return None

    danh_sach_ma_set, map_nguoc, map_khong_cach, ds_ma_chuan_hoa = _lay_chi_muc_kho(danh_sach_ma)

    ma_tot_nhat = None
    diem_cao_nhat = 0.0

    for uv, bonus in ung_vien_list:
        thang_dac_hieu = min(len(uv), 30) * 0.05

        if uv.isalpha() and len(uv) < 10:
            nguong_thich_ung = 92.0
        elif len(uv) < 7:
            nguong_thich_ung = 88.0
        elif len(uv) <= 11:
            nguong_thich_ung = 80.0
        else:
            nguong_thich_ung = 78.0

        if uv in danh_sach_ma_set:
            tong_diem = 100.0 + thang_dac_hieu + (bonus * 0.15)
            if tong_diem > diem_cao_nhat:
                diem_cao_nhat = tong_diem
                ma_tot_nhat = uv
            continue

        uv_chuan_ocr = re.sub(r"\bGEFORCE\b", "", uv, flags=re.IGNORECASE)
        uv_chuan_ocr = re.sub(r"\s+", " ", uv_chuan_ocr).strip()
        if uv_chuan_ocr in danh_sach_ma_set:
            tong_diem = 99.9 + thang_dac_hieu + (bonus * 0.15)
            if tong_diem > diem_cao_nhat:
                diem_cao_nhat = tong_diem
                ma_tot_nhat = uv_chuan_ocr
            continue

        uv_lien = uv.replace(" ", "")
        if len(uv_lien) >= 8 and uv_lien in map_khong_cach:
            ung_vien_lien = [m for m in map_khong_cach[uv_lien] if _khop_so_hieu_cot_loi(uv, m)]
            if ung_vien_lien:
                ma_ung_vien = max(ung_vien_lien, key=lambda m: fuzz.ratio(uv, m))
                tong_diem = 99.8 + thang_dac_hieu + (bonus * 0.15)
                if tong_diem > diem_cao_nhat:
                    diem_cao_nhat = tong_diem
                    ma_tot_nhat = ma_ung_vien
                continue

        uv_chuan = uv.translate(BANG_SUA_LOI_MOI_TRUONG)
        if len(uv) >= 7 and uv_chuan in map_nguoc:
            ung_vien_trung = [m for m in map_nguoc[uv_chuan] if _khop_so_hieu_cot_loi(uv, m)]
            if ung_vien_trung:
                ma_ung_vien = max(ung_vien_trung, key=lambda m: fuzz.ratio(uv, m))
                tong_diem = 99.5 + thang_dac_hieu + (bonus * 0.15)
                if tong_diem > diem_cao_nhat:
                    diem_cao_nhat = tong_diem
                    ma_tot_nhat = ma_ung_vien
                continue

        kq_goc = process.extractOne(uv, danh_sach_ma, scorer=fuzz.ratio)
        if kq_goc:
            ma_khop, diem_goc, _ = kq_goc
            if _khop_so_hieu_cot_loi(uv, ma_khop):
                tong_diem = min(100.0, diem_goc + (bonus * 0.15))
                if tong_diem >= nguong_thich_ung and (tong_diem + thang_dac_hieu * 0.2) > diem_cao_nhat:
                    diem_cao_nhat = tong_diem + thang_dac_hieu * 0.2
                    ma_tot_nhat = ma_khop

        kq_chuan = process.extractOne(uv_chuan, ds_ma_chuan_hoa, scorer=fuzz.ratio)
        if kq_chuan:
            ma_chuan_khop, diem_chuan, _ = kq_chuan
            ung_vien_trung = [m for m in map_nguoc[ma_chuan_khop] if _khop_so_hieu_cot_loi(uv, m)]
            if ung_vien_trung:
                thuong_quang_hoc = 2.0 if (diem_chuan == 100.0 and len(uv) >= 5) else -2.5
                tong_diem = min(98.5, diem_chuan + thuong_quang_hoc + (bonus * 0.15))
                if tong_diem >= nguong_thich_ung and (tong_diem + thang_dac_hieu * 0.2) > diem_cao_nhat:
                    diem_cao_nhat = tong_diem + thang_dac_hieu * 0.2
                    ma_tot_nhat = max(ung_vien_trung, key=lambda m: fuzz.ratio(uv, m))

    return ma_tot_nhat