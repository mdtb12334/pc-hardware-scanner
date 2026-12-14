import io
import json
import sys
import unittest
import unicodedata
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

REPO_DIR = Path(__file__).resolve().parent.parent
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

import doc_anh  # noqa: E402
import kho_du_lieu  # noqa: E402
import loc_ma  # noqa: E402
import server  # noqa: E402
import thong_tin_web  # noqa: E402
import tim_kiem_google  # noqa: E402


def _make_label_img(
    text_lines: list[str],
    size: tuple[int, int] = (800, 300),
    bg: tuple[int, ...] = (255, 255, 255),
    fg: tuple[int, ...] = (0, 0, 0),
    mode: str = "RGB",
) -> Image.Image:
    img = Image.new(mode, size, bg)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except Exception:
        font = ImageFont.load_default()
    y = 40
    for line in text_lines:
        draw.text((40, y), line, fill=fg, font=font)
        y += 60
    return img


class TestKhoDuLieu(unittest.TestCase):
    def test_schema_and_no_duplicate_aliases(self):
        with open(REPO_DIR / "kho.json", encoding="utf-8") as f:
            kho = json.load(f)

        required = {
            "ma_linh_kien",
            "loai_linh_kien",
            "hang_san_xuat",
            "ten_goi",
            "cong_dung",
            "thong_so",
            "aliases",
        }
        owners: dict[str, set[str]] = defaultdict(set)
        for key, item in kho.items():
            self.assertEqual(set(item.keys()), required, f"Sai schema tại {key}")
            self.assertEqual(item["ma_linh_kien"], key)
            for field in required - {"aliases"}:
                self.assertTrue(str(item[field]).strip(), f"Trường rỗng {field} tại {key}")
            owners[key.strip().upper()].add(key)
            for alias in item["aliases"]:
                owners[alias.strip().upper()].add(key)

        dups = {a: o for a, o in owners.items() if len(o) > 1}
        self.assertEqual(dups, {}, f"Trùng alias trong kho.json: {dups}")

    def test_no_ambiguous_multi_brand_gpu_aliases_or_wrong_aliases(self):
        self.assertIsNone(kho_du_lieu.tra_cuu("RTX 3060"))
        self.assertIsNone(kho_du_lieu.tra_cuu("RTX 4060"))
        self.assertIsNone(kho_du_lieu.tra_cuu("CMK8GX4M1E3200C16"))
        self.assertIsNone(kho_du_lieu.tra_cuu("SUV500"))
        self.assertEqual(kho_du_lieu.tra_cuu("980 PRO 1TB")["ma_linh_kien"], "MZ-V8P1T0")
        self.assertEqual(kho_du_lieu.tra_cuu("990 PRO 1TB")["ma_linh_kien"], "MZ-V9P1T0")

    def test_all_keys_and_aliases_self_match(self):
        fails = []
        for code in kho_du_lieu.lay_danh_sach_ma():
            matched = loc_ma.tim_ma(code)
            expected = kho_du_lieu.tra_cuu(code)["ma_linh_kien"]
            actual = kho_du_lieu.tra_cuu(matched)["ma_linh_kien"] if matched else None
            if actual != expected:
                fails.append((code, expected, matched, actual))
        self.assertEqual(fails, [], f"Các mã trong kho không tự khớp chính nó: {fails}")


class TestLocMaVaKWE(unittest.TestCase):
    def test_unicode_nfc_normalization(self):
        text_nfd = unicodedata.normalize("NFD", "VIỆT NAM GEFORCE RTX 4060")
        text_nfc = unicodedata.normalize("NFC", text_nfd)
        normalized = loc_ma._chuan_hoa_van_ban_ocr(text_nfd)
        self.assertEqual(normalized, loc_ma._chuan_hoa_van_ban_ocr(text_nfc))

    def test_cpu_suffix_and_capacity_strict_distinction(self):
        must_be_none = [
            "",
            "   ",
            "XYZ123",
            "CHINA 2024 NE5S5P",
            "WARRANTY VOID IF REMOVED\nMADE IN CHINA\nCE FCC ROHS",
            "S/N: 910-005823\nMADE IN CHINA",
            "SN: 910-005823\nMADE IN CHINA",
            "INTEL CORE I5-12400",
            "INTEL CORE I5-12400K",
            "INTEL CORE I7-12700",
            "INTEL CORE I7-12700KF",
            "AMD RYZEN 5 5600X",
            "AMD RYZEN 5 5600G",
            "AMD RYZEN 7 7800X",
            "AMD RYZEN 5 7500",
            "GEFORCE RTX 4070 TI SUPER",
            "RTX 4060 5UPER",
            "SAPPHIRE NITRO+ RX 7600 XT",
            "SAPPHIRE NITRO+ RX 7900 XTX",
            "ASROCK RX 6600 XT",
            "SAMSUNG 980 PRO 2TB\nMZ-V8P2T0BW",
            "KINGSTON FURY BEAST 32GB\nKF432C16BB/32",
            "KINGSTON NV2 1TB\nSNV2S/1000G",
            "PNY XLR8 16GB",
            "ASUS DUAL GEFORCE RTX 4060 8GB",
            "WD BLACK SN770 1TB",
            "LOGITECH G502",
        ]
        for text in must_be_none:
            with self.subTest(text=text):
                self.assertIsNone(loc_ma.tim_ma(text), f"Nhận nhầm cho đầu vào: {text!r}")

    def test_rtx_4060_ti_khong_nham_voi_rtx_4060(self):
        for text in ("GEFORCE RTX 4060 TI", "RTX 4060 T1", "ASUS GEFORCE\nRTX 4060 Ti 16GB"):
            with self.subTest(text=text):
                ma = loc_ma.tim_ma(text)
                self.assertIsNotNone(ma)
                self.assertEqual(kho_du_lieu.tra_cuu(ma)["ma_linh_kien"], "RTX 4060 TI")
        self.assertIsNone(loc_ma.tim_ma("GEFORCE RTX 4060"))

    def test_display_model_fallback_for_unmatched_gpu_ocr(self):
        self.assertEqual(loc_ma.tim_so_hieu_hien_thi("GIGABYTE GEFORCE RTX 4060 EAGLE 8GB"), "RTX 4060")
        self.assertEqual(loc_ma.tim_so_hieu_hien_thi("INTEL CORE I5-12400F"), "I5-12400F")
        self.assertIsNone(loc_ma.tim_so_hieu_hien_thi("MADE IN CHINA"))

    def test_positive_matching_and_ocr_degluing(self):
        cases = [
            ("ASUS PHOENIX GEFORCE GTX 1650 OC 4GB", "PH-GTX1650-O4GD6-P"),
            ("DUAL-RTX3060-O12G-V2", "DUAL-RTX3060-O12G-V2"),
            ("INTEL CORE I5 12400F", "I5-12400F"),
            ("INTELCORE15-12400F\nSRL4W", "I5-12400F"),
            ("BX8O71512400F", "I5-12400F"),
            ("910-0O5823", "910-005823"),
            ("RZ01-O3850100-R3M1", "RZ01-03850100-R3M1"),
            ("GIGABYTEGEFORCERTX4060\nGV-N4060EAGLEOC-8GD\n8GBGDDR6", "GV-N4060EAGLE OC-8GD"),
            ("GV-N4060EAGLE OC-8GD", "GV-N4060EAGLE OC-8GD"),
            ("PNY VCG40608DFXPB1-0\nGEFORCE RTX 4060", "VCG40608DFXPB1-O"),
            ("MSI\nGEFORCE RTX 4060\nVENTUS 2X BLACK 8G OC", "RTX 4060 VENTUS 2X BLACK 8G OC"),
            ("MSI\nGEFORCE RTX 4060\nRTX 4060 VENTUS 2X BLACK 8G OC", "RTX 4060 VENTUS 2X BLACK 8G OC"),
            ("LOGITECH MX MASTER 3S", "910-006562"),
            ("LOGITECH G PRO X SUPERLIGHT", "910-005882"),
            ("RAZER VIPER MINI", "RZ01-03210100-R3M1"),
            ("GIGABYTE G24F 2", "G24F 2"),
            ("AMD RYZEN 7 7800X3D", "100-000000910"),
            ("WD BLUE SN570 500GB NVME", "WDS500G3B0C"),
            ("WD BLACK SN850X 1TB", "WDS100T2X0E"),
            ("KINGSTON NV2 SNV2S/500G", "SNV2S/500G"),
            ("S/N: 910234821\nSN: ABC999\nSNV2S/500G", "SNV2S/500G"),
            ("KINGSTONFURYBEAST\nKF432C16BB/8", "KF432C16BB/8"),
            ("SAMSUNG 980 PRO 1TB", "MZ-V8P1T0"),
            ("RTX 4070 5UPER", "RTX 4070 SUPER 12G GAMING X SLIM"),
        ]
        for text, expected_parent in cases:
            with self.subTest(text=text):
                ma = loc_ma.tim_ma(text)
                self.assertIsNotNone(ma, f"Không nhận được mã cho: {text!r}")
                actual = kho_du_lieu.tra_cuu(ma)["ma_linh_kien"]
                self.assertEqual(actual, expected_parent)

    def test_superlight_2_not_matched_as_generation_one(self):
        self.assertIsNone(loc_ma.tim_ma("LOGITECH G PRO X SUPERLIGHT 2"))
        self.assertIsNone(loc_ma.tim_ma("G PRO X SUPERLIGHT 2 WHITE"))
        old_match = loc_ma.tim_ma("LOGITECH G PRO X SUPERLIGHT")
        self.assertEqual(kho_du_lieu.tra_cuu(old_match)["ma_linh_kien"], "910-005882")

    def test_irrelevant_text_not_turning_into_kwe_keywords(self):
        irrelevant = [
            "Benchmarking SPARQL Engines on Wikidata Queries",
            "Annual Report 2024 Final Environmental Impact Statement",
            "Photo of a person standing in front of a building",
        ]
        for text in irrelevant:
            with self.subTest(text=text):
                self.assertEqual(loc_ma.rut_trich_keywords_kwe(text, top_k=3), [])

    def test_kwe_glued_ocr_and_pn_priority(self):
        kw_4080 = loc_ma.rut_trich_keywords_kwe("ASUSGEFORCERTX408016GB")
        self.assertIn("ASUS RTX 4080 16GB", kw_4080)
        self.assertEqual(thong_tin_web.tim_so_hieu(kw_4080, "ASUSGEFORCERTX408016GB"), "RTX 4080")

        kw_ram = loc_ma.rut_trich_keywords_kwe("KINGSTON FURY BEAST 32GB\nKF432C16BB/32")
        self.assertIn("KF432C16BB/32", kw_ram)

        kw_gtx = loc_ma.rut_trich_keywords_kwe("ASUS PHOENIX GEFORCE GTX 1650 OC 4GB")
        self.assertTrue(any("GTX 1650" in k for k in kw_gtx))
        self.assertFalse(any("RTX 1650" in k for k in kw_gtx))

        kw_noise = loc_ma.rut_trich_keywords_kwe("GEFORCE RTX STUDIO 2024\nRAY TRACING 1080P")
        self.assertFalse(any("2024" in k or "RTX 080" in k or k == "080P" for k in kw_noise))
        self.assertIn("1080P", kw_noise)


class TestDocAnhVaServer(unittest.TestCase):
    def test_transparent_png_exif_orientation_preserved(self):
        img = _make_label_img(
            ["KINGSTON FURY BEAST", "KF432C16BB/8"],
            size=(800, 260),
            bg=(0, 0, 0, 0),
            fg=(0, 0, 0, 255),
            mode="RGBA",
        )
        rotated = img.rotate(90, expand=True)
        exif = Image.Exif()
        exif[274] = 6
        buf = io.BytesIO()
        rotated.save(buf, format="PNG", exif=exif)

        processed = doc_anh._tien_xu_ly_anh(doc_anh._ghep_nen_neu_trong_suot(buf.getvalue()))
        self.assertIsNotNone(processed)
        h, w = processed.shape[:2]
        self.assertLess(h, w, f"Ảnh PNG trong suốt EXIF=6 chưa xoay đúng chiều: shape={(h, w)}")

    def test_ocr_reading_order_sort(self):
        mock_result = [
            ([[10, 80], [200, 80], [200, 100], [10, 100]], "LINE2", 0.95),
            ([[150, 20], [250, 20], [250, 40], [150, 40]], "RIGHT", 0.95),
            ([[10, 22], [120, 22], [120, 42], [10, 42]], "LEFT", 0.95),
            ([[10, 120], [100, 120], [100, 140], [10, 140]], "LOW_SCORE", 0.10),
        ]
        lines = doc_anh._sap_xep_ket_qua_ocr(mock_result)
        self.assertEqual(lines, ["LEFT RIGHT", "LINE2"])

    def test_timeout_budget_aligned(self):
        self.assertLessEqual(
            tim_kiem_google.GOOGLE_API_TIMEOUT + tim_kiem_google.DDGS_TOTAL_TIMEOUT,
            thong_tin_web.THOI_GIAN_CHO,
        )

    def test_server_endpoints_and_validation(self):
        try:
            from fastapi.testclient import TestClient
        except RuntimeError:
            self.skipTest("Thiếu httpx cho FastAPI TestClient")

        client = TestClient(server.app)

        self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/static/manifest.json").status_code, 200)
        self.assertEqual(client.get("/static/icon.svg").status_code, 200)
        for size in (192, 512):
            icon = client.get(f"/static/icon-{size}.png")
            self.assertEqual(icon.status_code, 200)
            self.assertEqual(icon.headers["content-type"], "image/png")
        service_worker = client.get("/static/sw.js")
        self.assertEqual(service_worker.status_code, 200)
        self.assertEqual(service_worker.headers["service-worker-allowed"], "/")

        self.assertEqual(client.post("/predict", files={"file": ("e.jpg", b"", "image/jpeg")}).status_code, 400)
        self.assertEqual(client.post("/predict", files={"file": ("b.jpg", b"not-img", "image/jpeg")}).status_code, 400)
        self.assertEqual(
            client.post("/predict", files={"file": ("big.jpg", b"0" * (10 * 1024 * 1024 + 10), "image/jpeg")}).status_code,
            413,
        )

        buf_gif = io.BytesIO()
        Image.new("RGB", (200, 100), (255, 255, 255)).save(buf_gif, format="GIF")
        r_gif = client.post("/predict", files={"file": ("a.gif", buf_gif.getvalue(), "image/gif")})
        self.assertEqual(r_gif.status_code, 400)

        buf_30mp = io.BytesIO()
        Image.new("1", (6000, 5000), 1).save(buf_30mp, format="PNG")
        r_30mp = client.post("/predict", files={"file": ("huge.png", buf_30mp.getvalue(), "image/png")})
        self.assertEqual(r_30mp.status_code, 413)

        img_gpu = _make_label_img(["GIGABYTE GEFORCE RTX 4060", "GV-N4060EAGLE OC-8GD", "8GB GDDR6"])
        buf_gpu = io.BytesIO()
        img_gpu.save(buf_gpu, format="JPEG", quality=95)
        r_gpu = client.post("/predict", files={"file": ("gpu.jpg", buf_gpu.getvalue(), "image/jpeg")})
        self.assertEqual(r_gpu.status_code, 200)
        body = r_gpu.json()
        self.assertEqual(body["ma_linh_kien"], "GV-N4060EAGLE OC-8GD")
        self.assertEqual(body["du_lieu_kho"]["ma_linh_kien"], "GV-N4060EAGLE OC-8GD")

        img_4080 = _make_label_img(["ASUS GEFORCE RTX 4080 16GB"], size=(800, 240))
        buf_4080 = io.BytesIO()
        img_4080.save(buf_4080, format="JPEG", quality=95)
        with patch.object(thong_tin_web, "tim_kiem_web_tu_dong", side_effect=RuntimeError("Offline")):
            r_4080 = client.post("/predict", files={"file": ("4080.jpg", buf_4080.getvalue(), "image/jpeg")})
        self.assertEqual(r_4080.status_code, 200)
        body_4080 = r_4080.json()
        self.assertEqual(body_4080["ma_linh_kien"], "RTX 4080")
        self.assertTrue(any("RTX 4080" in k for k in body_4080["keywords_kwe"]), f"KWE sai: {body_4080['keywords_kwe']}")
        self.assertIn("RTX+4080", body_4080["google_search_url"])


if __name__ == "__main__":
    unittest.main()