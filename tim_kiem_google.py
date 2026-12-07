import os
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as HetGio, as_completed
import requests
from dotenv import load_dotenv

load_dotenv()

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
        return DDGS
    except Exception:
        pass
    try:
        from duckduckgo_search import DDGS
        return DDGS
    except Exception:
        return None


NGUON_TIM_KIEM = ("duckduckgo", "brave", "yahoo", "mojeek")
_POOL_TIM = ThreadPoolExecutor(max_workers=8)


def _hoi_mot_nguon(DDGSClass, nguon: str, query: str, max_results: int) -> list[dict]:
    return list(DDGSClass(timeout=8).text(query, max_results=max_results, backend=nguon) or [])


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
                "num": max_results
            }
            resp = requests.get(url, params=params, timeout=6)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                for item in items:
                    ket_qua.append({
                        "tieu_de": item.get("title", ""),
                        "mo_ta": item.get("snippet", ""),
                        "lien_ket": item.get("link", "")
                    })
                if ket_qua:
                    return ket_qua
        except Exception:
            pass

    DDGSClass = _lay_ddgs_class()
    if DDGSClass is not None:
        # Hỏi nhiều nguồn cùng lúc: một nguồn lỗi hoặc chậm thì vẫn còn nguồn khác
        viec = {
            _POOL_TIM.submit(_hoi_mot_nguon, DDGSClass, nguon, f"{query} specs", max_results): nguon
            for nguon in NGUON_TIM_KIEM
        }
        da_co: set[str] = set()
        try:
            for v in as_completed(viec, timeout=10):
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
                        "lien_ket": link
                    })
        except HetGio:
            print("[TÌM WEB] Hết 10 giây, dùng các kết quả đã có.", flush=True)
    else:
        print("[TÌM WEB] Chưa cài ddgs, hãy chạy: pip install -U ddgs", flush=True)

    return ket_qua
