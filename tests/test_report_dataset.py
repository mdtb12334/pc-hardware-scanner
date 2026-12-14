import csv
import json
import re
import tempfile
import unittest
from pathlib import Path

from PIL import Image

import loc_ma
from report_tools.create_synthetic_dataset import build_dataset

REPO_DIR = Path(__file__).resolve().parent.parent


class TestSyntheticBenchmarkDataset(unittest.TestCase):
    def test_generated_labels_match_inventory_and_images(self):
        with tempfile.TemporaryDirectory() as temporary_dir:
            output_dir = Path(temporary_dir)
            build_dataset(output_dir)

            with (output_dir / "labels.csv").open(encoding="utf-8-sig", newline="") as handle:
                labels = list(csv.DictReader(handle))
            inventory = json.loads((REPO_DIR / "kho.json").read_text(encoding="utf-8"))

            self.assertEqual(len(labels), 24)
            self.assertEqual(len({row["ten_anh"] for row in labels}), 24)
            self.assertTrue(all(row["co_nhan"] == "1" for row in labels))
            for row in labels:
                with self.subTest(filename=row["ten_anh"]):
                    self.assertTrue(row["van_ban_chuan"])
                    self.assertTrue(row["tu_khoa_chuan"])
                    self.assertEqual(inventory[row["ma_dung"]]["loai_linh_kien"], row["loai"])
                    found_code = loc_ma.tim_ma(row["van_ban_chuan"])
                    normalize = lambda value: re.sub(r"[^A-Z0-9]", "", value.upper())
                    self.assertIsNotNone(found_code)
                    self.assertEqual(normalize(found_code), normalize(row["ma_dung"]))
                    with Image.open(output_dir / "images" / row["ten_anh"]) as image:
                        image.verify()


if __name__ == "__main__":
    unittest.main()
