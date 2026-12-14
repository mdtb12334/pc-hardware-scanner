import os
import logging
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as HetGio, as_completed
import requests
from dotenv import load_dotenv

load_dotenv()
LOGGER = logging.getLogger("pc-hardware-scanner.search")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CX = os.getenv("GOOGLE_CX")


def _gop_tu_khoa_khong_lap(keywords: list[str]) -> str:
    if not keywords:
        return ""

    cleaned: list[tuple[int, str]] = []
    seen_phrases: set[str] = set()
    for idx, kw in enumerate(keywords):
        k = " ".join(str(kw).strip().split())
        if k and k.upper() not in seen_phrases:
            seen_phrases.add(k.upper())
            cleaned.append((idx, k))

    da_xuat_hien: set[str] = set()
    giu_lai: list[tuple[int, str]] = []

    for idx, k in sorted(cleaned, key=lambda x: (-len(x[1]), x[0])):
        toks_moi = [t for t in k.split() if t.upper() not in da_xuat_hien]
        if toks_moi:
            giu_lai.append((idx, " ".join(toks_moi)))
            for t in k.split():
                da_xuat_hien.add(t.upper())

    giu_lai.sort(key=lambda x: x[0])
    return " ".join(part for _, part in giu_lai).strip()


def tao_link_google_search(keywords: list[str]) -> tuple[str, str]:
    query = _gop_tu_khoa_khong_lap(keywords)
    if not query:
        return "", "https://www.google.com"
    encoded = urllib.parse.quote_plus(query)
    return query, f"https://www.google.com/search?q={encoded}"


def _lay_ddgs_class():
    try:
        from ddgs import DDGS

        return DDGS, True
    except requests.RequestException as exc:
        LOGGER.warning("Google Custom Search that bai: %s", type(exc).__name__)
    except ValueError as exc:
        LOGGER.warning("Google Custom Search tra ve JSON khong hop le: %s", type(exc).__name__)
    try:
        from duckduckgo_search import DDGS

        return DDGS, False
    except Exception:
        return None, False


NGUON_TIM_KIEM = ("duckduckgo", "brave", "yahoo", "mojeek")
_POOL_TIM = ThreadPoolExecutor(max_workers=8)
GOOGLE_API_TIMEOUT = 4
DDGS_BACKEND_TIMEOUT = 6
DDGS_TOTAL_TIMEOUT = 7


def _hoi_mot_nguon(DDGSClass, is_ddgs_v2: bool, nguon: str, query: str, max_results: int) -> list[dict]:
    if is_ddgs_v2:
        return list(DDGSClass(timeout=DDGS_BACKEND_TIMEOUT).text(query, max_results=max_results, backend=nguon) or [])
    with DDGSClass(timeout=DDGS_BACKEND_TIMEOUT) as ddgs:
        return list(ddgs.text(keywords=query, max_results=max_results, backend="auto") or [])


def tim_kiem_web_tu_dong(keywords: list[str], max_results: int = 4) -> list[dict[str, str]]:
    query = _gop_tu_khoa_khong_lap(keywords)
    if not query:
        return []

    ket_qua: list[dict[str, str]] = []

    if GOOGLE_API_KEY and GOOGLE_CX:
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                "key": GOOGLE_API_KEY,
                "cx": GOOGLE_CX,
                "q": query,
                "num": max_results,
            }
            resp = requests.get(url, params=params, timeout=GOOGLE_API_TIMEOUT)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                for item in items:
                    ket_qua.append({
                        "tieu_de": item.get("title", ""),
                        "mo_ta": item.get("snippet", ""),
                        "lien_ket": item.get("link", ""),
                    })
                if ket_qua:
                    return ket_qua
        except Exception:
            pass

    DDGSClass, is_ddgs_v2 = _lay_ddgs_class()
    if DDGSClass is not None:
        cac_nguon = NGUON_TIM_KIEM if is_ddgs_v2 else ("auto",)
        viec = {
            _POOL_TIM.submit(_hoi_mot_nguon, DDGSClass, is_ddgs_v2, nguon, f"{query} specs", max_results): nguon
            for nguon in cac_nguon
        }
        da_co: set[str] = set()
        try:
            for v in as_completed(viec, timeout=DDGS_TOTAL_TIMEOUT):
                try:
                    results = v.result()
                except Exception as exc:
                    print(f"[TÌM WEB] {viec[v]} lỗi: {str(exc)[:150]}", flush=True)
                    continue
                print(f"[TÌM WEB] {viec[v]}: {len(results)} kết quả", flush=True)
                for r in results:
                    link = r.get("href", "")
                    if link in da_co:
                        continue
                    da_co.add(link)
                    ket_qua.append({
                        "tieu_de": r.get("title", ""),
                        "mo_ta": r.get("body", ""),
                        "lien_ket": link,
                    })
        except HetGio:
            print(f"[TÌM WEB] Hết {DDGS_TOTAL_TIMEOUT} giây, dùng các kết quả đã có.", flush=True)
    else:
        print("[TÌM WEB] Chưa cài ddgs, hãy chạy: pip install -U ddgs", flush=True)

    return ket_qua