import json
import os
import warnings

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_KHO_PATH = os.path.join(_BASE_DIR, "kho.json")

_BANG_TRA_CUU: dict[str, dict[str, str]] = {}
_DANH_SACH_MA_CACHE: list[str] = []
_DANH_SACH_MA_CHINH_CACHE: list[str] = []


def _nap_du_lieu() -> None:
    global _BANG_TRA_CUU, _DANH_SACH_MA_CACHE, _DANH_SACH_MA_CHINH_CACHE

    if not os.path.exists(_KHO_PATH):
        raise FileNotFoundError(f"Không tìm thấy tệp cơ sở dữ liệu tại: {_KHO_PATH}")

    with open(_KHO_PATH, "r", encoding="utf-8") as f:
        du_lieu_tho = json.load(f)

    bang_tam: dict[str, dict[str, str]] = {}
    ban_ghi_theo_ma: dict[str, dict[str, str]] = {}

    for ma_chinh, thong_tin in du_lieu_tho.items():
        ma_chuan = ma_chinh.strip().upper()
        ban_ghi_chuan = {
            "ma_linh_kien": thong_tin.get("ma_linh_kien", ma_chuan),
            "loai_linh_kien": thong_tin.get("loai_linh_kien", ""),
            "hang_san_xuat": thong_tin.get("hang_san_xuat", ""),
            "ten_goi": thong_tin.get("ten_goi", ""),
            "cong_dung": thong_tin.get("cong_dung", ""),
            "thong_so": thong_tin.get("thong_so", ""),
        }
        bang_tam[ma_chuan] = ban_ghi_chuan
        ban_ghi_theo_ma[ma_chuan] = ban_ghi_chuan

    for ma_chinh, thong_tin in du_lieu_tho.items():
        ma_chuan = ma_chinh.strip().upper()
        ban_ghi_chuan = ban_ghi_theo_ma[ma_chuan]
        for alias in thong_tin.get("aliases", []):
            alias_chuan = alias.strip().upper()
            if not alias_chuan:
                continue
            if alias_chuan in bang_tam and bang_tam[alias_chuan]["ma_linh_kien"] != ban_ghi_chuan["ma_linh_kien"]:
                warnings.warn(
                    f"Cảnh báo trùng alias '{alias_chuan}' giữa '{bang_tam[alias_chuan]['ma_linh_kien']}' và '{ma_chuan}'.",
                    RuntimeWarning,
                )
                continue
            bang_tam[alias_chuan] = ban_ghi_chuan

    _BANG_TRA_CUU = bang_tam
    _DANH_SACH_MA_CACHE = list(_BANG_TRA_CUU.keys())
    _DANH_SACH_MA_CHINH_CACHE = [ma.strip().upper() for ma in du_lieu_tho]


_nap_du_lieu()


def lay_danh_sach_ma() -> list[str]:
    return _DANH_SACH_MA_CACHE


def lay_danh_sach_ma_chinh() -> list[str]:
    return _DANH_SACH_MA_CHINH_CACHE


def tra_cuu(ma: str | None) -> dict[str, str] | None:
    if not ma or not isinstance(ma, str):
        return None
    return _BANG_TRA_CUU.get(ma.strip().upper())