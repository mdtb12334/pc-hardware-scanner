"""Tự động tìm tên gọi, công dụng, thông số trên web khi linh kiện chưa có trong kho.json.

Chỉ lấy thông số từ kết quả có đúng số hiệu linh kiện trong tiêu đề, không tự bịa số liệu.
"""
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from loc_ma import _chuan_hoa_van_ban_ocr, _la_ma_ky_thuat_hop_le, phan_loai_domain_linh_kien
from tim_kiem_google import tim_kiem_web_tu_dong

THOI_GIAN_CHO = 12  # giây
_POOL = ThreadPoolExecutor(max_workers=4)
_CACHE: dict[str, list[dict[str, str]]] = {}

LOAI = {
    "GPU": ("GPU", "Card đồ họa", "Xử lý hình ảnh cho chơi game, dựng phim, thiết kế đồ họa và AI."),
    "CPU": ("CPU", "Vi xử lý CPU", "Bộ xử lý trung tâm, thực hiện các phép tính và điều khiển hoạt động của máy tính."),
    "RAM": ("RAM", "RAM", "Bộ nhớ trong, lưu dữ liệu tạm thời cho CPU khi chạy chương trình."),
    "STORAGE": ("SSD/HDD", "Ổ cứng", "Lưu trữ hệ điều hành, phần mềm và dữ liệu."),
    "MONITOR": ("MONITOR", "Màn hình", "Hiển thị hình ảnh từ máy tính."),
    "MOUSE": ("MOUSE", "Chuột", "Thiết bị điều khiển con trỏ trên máy tính."),
}

MAU_THONG_SO = {
    "GPU": [
        ("VRAM", r"\b(\d{1,2})\s?GB\s*(?:OF\s*)?(GDDR\dX?)", "{0}GB {1}"),
        ("Bus", r"\b(\d{2,3})[\s-]?BIT\b", "{0}-bit"),
        ("Nhân CUDA", r"\b(\d[\d,]{2,5})\s*(?:NVIDIA\s*)?CUDA|CUDA(?:®|\s)*CORES?\s*:?\s*(\d[\d,]{2,5})", "{0}"),
        ("Xung boost", r"BOOST[^.\d]{0,25}(\d{4})\s?MHZ", "{0} MHz"),
        ("TDP", r"(?:TDP|TGP|TBP|POWER DRAW|GRAPHICS POWER)[^.\d]{0,25}(\d{2,3})\s?W", "{0}W"),
    ],
    "CPU": [
        ("Socket", r"\b(LGA\s?\d{4}|AM[45])\b", "{0}"),
        ("Số nhân", r"\b(\d{1,2})[\s-]CORES?\b", "{0}"),
        ("Số luồng", r"\b(\d{1,2})[\s-]THREADS?\b", "{0}"),
        ("Xung tối đa", r"(?:UP TO|TURBO|BOOST)[^.\d]{0,25}(\d\.\d{1,2})\s?GHZ", "{0} GHz"),
        ("TDP", r"(?:TDP|BASE POWER)[^.\d]{0,25}(\d{2,3})\s?W", "{0}W"),
    ],
    "RAM": [
        ("Dung lượng", r"\b(\d{1,3})\s?GB\b", "{0}GB"),
        ("Loại", r"\b(DDR[345])\b", "{0}"),
        ("Bus", r"\b(\d{4})\s?(?:MHZ|MT/S)", "{0} MHz"),
        ("Độ trễ", r"\bCL\s?(\d{2})\b", "CL{0}"),
        ("Điện áp", r"\b(1\.\d{1,2})\s?V\b", "{0}V"),
    ],
    "STORAGE": [
        ("Dung lượng", r"\b(\d{1,3}\s?(?:GB|TB)|1\.92\s?TB)\b", "{0}"),
        ("Giao tiếp", r"\b(PCIE\s?(?:GEN\s?)?\d(?:\.0)?(?:\s?X4)?|SATA\s?(?:III|3)?)", "{0}"),
        ("Đọc", r"READ[^.\d]{0,30}(\d[\d,]{2,5})\s?MB/S", "{0} MB/s"),
        ("Ghi", r"WRITE[^.\d]{0,30}(\d[\d,]{2,5})\s?MB/S", "{0} MB/s"),
    ],
    "MONITOR": [
        ("Kích thước", r"\b(\d{2}(?:\.\d)?)[\s-]?(?:INCH|\"|”)", "{0} inch"),
        ("Độ phân giải", r"\b(\d{4}\s?[X×]\s?\d{4}|FHD|QHD|4K|UHD)\b", "{0}"),
        ("Tần số quét", r"\b(\d{2,3})\s?HZ\b", "{0}Hz"),
        ("Tấm nền", r"\b(QD-OLED|OLED|IPS|VA)\b", "{0}"),
        ("Phản hồi", r"\b(\d(?:\.\d+)?)\s?MS\b", "{0}ms"),
    ],
    "MOUSE": [
        ("Độ nhạy", r"\b(\d[\d,]{2,5})\s?(?:DPI|K?CPI)\b", "{0} DPI"),
        ("Trọng lượng", r"\b(\d{2,3})\s?G(?:RAMS?)?\b", "{0}g"),
        ("Kết nối", r"\b(WIRELESS|WIRED)\b", "{0}"),
    ],
}

_RE_GPU = re.compile(r"(RTX|GTX|RX)\s*(\d{4})(?!\d)\s*(TI\s*SUPER|TI|SUPER|XTX|XT|GRE)?(?![A-Z])")
_RE_KHAC = [
    re.compile(r"\bI[3579][\s-]?\d{4,5}[A-Z]{0,2}\b"),
    re.compile(r"\bRYZEN\s*\d\s*\d{4}(?:X3D|[A-Z]{0,2})\b"),
    re.compile(r"\bULTRA\s*[579]\s*\d{3}[A-Z]{0,2}\b"),
    re.compile(r"\b[89]\d0\s*(?:PRO|EVO(?:\s*PLUS)?)\b"),
]


def _gon(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def _gpu(s: str) -> list[str]:
    kq = []
    for ho, so, duoi in _RE_GPU.findall(s.upper().replace("-", " ")):
        kq.append(" ".join(f"{ho} {so} {duoi.replace('TISUPER', 'TI SUPER')}".split()))
    return kq


def _chuan_hoa_so_hieu_text(s: str) -> str:
    out = s.upper()
    out = re.sub(r"([A-Z0-9]{3,})(\d+(?:\.\d+)?)(GHZ|MHZ)\b", r" \1 ", out)
    out = re.sub(r"\b\d+(?:\.\d+)?\s*(?:GHZ|MHZ)\b", " ", out)
    out = re.sub(r"\b1([3579])([\-\s]\d{4,5}[A-Z0-9]*)\b", r"I\1\2", out)
    return " ".join(out.split())


def tim_so_hieu(keywords: list[str], chu_ocr: str) -> str | None:
    """Tìm số hiệu đủ cụ thể để tra web (RTX 4060 TI, I5-12400F...). Chỉ có tên hãng thì trả None."""
    chu_ocr_sach = _chuan_hoa_van_ban_ocr(chu_ocr or "", co_ngu_canh_linh_kien=True)
    for van_ban in (
        _chuan_hoa_so_hieu_text(" ".join(keywords)),
        _chuan_hoa_so_hieu_text(chu_ocr_sach),
    ):
        gpu = _gpu(van_ban)
        if gpu:
            return max(gpu, key=len)
        for mau in _RE_KHAC:
            m = mau.search(van_ban)
            if m:
                return re.sub(r"^(I[3579])\s+", r"\1-", " ".join(m.group(0).split()))

    ung_vien = [
        t for kw in keywords for t in _chuan_hoa_so_hieu_text(kw).split()
        if len(t) >= 5 and len(re.findall(r"\d", t)) >= 2 and _la_ma_ky_thuat_hop_le(t)
        and not re.match(r"G?DDR\d|\d+(?:GB|TB|MHZ|HZ)", t)
    ]
    return max(ung_vien, key=len) if ung_vien else None


def _dung_linh_kien(tieu_de: str, so_hieu: str) -> bool:
    gpu = _gpu(so_hieu)
    if gpu:
        return set(_gpu(tieu_de)) == {gpu[0]}
    return _gon(so_hieu) in _gon(tieu_de) and not re.search(r"\bVS\b", tieu_de.upper())


def _rut_thong_so(loai: str, van_ban: list[str], dung_luong: str | None) -> str:
    phan = []
    for nhan, mau, dang in MAU_THONG_SO.get(loai, []):
        dem: Counter = Counter()
        for vb in van_ban:
            cac_gia_tri = set()
            for m in re.finditer(mau, vb.upper()):
                nhom = [g.strip() for g in m.groups() if g]
                cac_gia_tri.add(dang.format(*nhom))
            dem.update(cac_gia_tri)
        if dung_luong and nhan in ("VRAM", "Dung lượng"):
            dem = Counter({k: v for k, v in dem.items() if _gon(k).startswith(_gon(dung_luong))})
            if not dem:
                dem[dung_luong] = 1
        if dem:
            phan.append(f"{nhan}: {dem.most_common(1)[0][0]}")
    return " | ".join(phan)


def _tim(truy_van: str) -> list[dict[str, str]]:
    if truy_van in _CACHE:
        return _CACHE[truy_van]
    try:
        kq = _POOL.submit(tim_kiem_web_tu_dong, [truy_van], 8).result(timeout=THOI_GIAN_CHO)
    except Exception:
        return []
    kq = [{k: re.sub(r"[™®©]", "", str(v or "")) for k, v in r.items()} for r in kq]
    if kq:
        if len(_CACHE) >= 200:
            _CACHE.clear()
        _CACHE[truy_van] = kq
    return kq


def tim_thong_tin_web(keywords: list[str], chu_ocr: str) -> dict | None:
    so_hieu = tim_so_hieu(keywords, chu_ocr)
    if not so_hieu:
        return None

    chu_ocr_sach = _chuan_hoa_van_ban_ocr(chu_ocr or "", co_ngu_canh_linh_kien=True)
    tat_ca = " ".join([so_hieu, *keywords, chu_ocr_sach])
    loai = phan_loai_domain_linh_kien(so_hieu)
    if re.match(r"I[3579][\s-]?\d", so_hieu) or so_hieu.startswith("ULTRA"):
        loai = "CPU"
    elif loai == "GENERAL":
        loai = phan_loai_domain_linh_kien(tat_ca)

    chuoi_kw = " ".join(keywords).upper()
    dl = re.search(r"\b(\d{1,3})\s?(GB|TB)\b", chuoi_kw) or re.search(r"\b(\d{1,3})\s?(GB|TB)\b", chu_ocr_sach)
    dung_luong = f"{dl.group(1)}{dl.group(2)}" if dl and loai in ("GPU", "RAM", "STORAGE") else None
    hang = re.search(
        r"\b(ASUS|MSI|GIGABYTE|PNY|ASROCK|SAMSUNG|KINGSTON|CORSAIR|CRUCIAL|INTEL|AMD|SEAGATE|WD|DELL|LG|LOGITECH|RAZER)\b",
        chuoi_kw,
    )
    if not hang and loai == "CPU" and re.match(r"I[3579][\s-]?\d", so_hieu):
        ten_goc = f"INTEL CORE {so_hieu}"
    else:
        ten_goc = " ".join(x for x in (hang.group(1) if hang else "", so_hieu, dung_luong or "") if x)

    ket_qua = [r for r in _tim(ten_goc) if _dung_linh_kien(r.get("tieu_de", ""), so_hieu)]

    if loai == "GENERAL" and ket_qua:
        loai = phan_loai_domain_linh_kien(" ".join(f"{r['tieu_de']} {r['mo_ta']}" for r in ket_qua))
    ma_loai, ten_loai, cong_dung = LOAI.get(loai, ("", "", ""))
    if loai == "STORAGE":
        ngu_canh_o_cung = tat_ca.upper()
        if re.search(r"\b(?:HDD|BARRACUDA|RPM)\b", ngu_canh_o_cung):
            ma_loai = "HDD"
        elif re.search(r"\b(?:SSD|NVME|M\.2|SN\d{3}X?|9[89]0\s*PRO)\b", ngu_canh_o_cung):
            ma_loai = "SSD"

    thong_so = _rut_thong_so(loai, [f"{r['tieu_de']} {r['mo_ta']}" for r in ket_qua], dung_luong)
    hang_ten = hang.group(1) if hang else ("INTEL" if loai == "CPU" and re.match(r"I[3579][\s-]?\d", so_hieu) else "")
    return {
        "ma_linh_kien": so_hieu,
        "loai_linh_kien": ma_loai,
        "hang_san_xuat": hang_ten,
        "ten_goi": f"{ten_loai} {ten_goc}".strip(),
        "cong_dung": cong_dung or "Chưa xác định được loại linh kiện.",
        "thong_so": thong_so or "Chưa tìm thấy thông số, hãy bấm Mở Google Search.",
        "tim_thay_tren_web": bool(ket_qua),
        "nguon": [
            {"tieu_de": r["tieu_de"], "lien_ket": r["lien_ket"]}
            for r in ket_qua if r.get("lien_ket", "").startswith("https://")
        ][:3],
    }