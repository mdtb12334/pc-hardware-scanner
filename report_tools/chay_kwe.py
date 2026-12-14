import os
import re
import sys
import time
from pathlib import Path
from typing import Callable

from benchmark_common import (
    IMAGES_DIR,
    OUTPUT_DIR,
    ROOT,
    class_only_error,
    labels_complete_for_kwe,
    load_env_without_echo,
    normalize_key,
    prepare_output,
    read_labels,
    write_csv,
    write_summary_and_notes,
    update_environment_report,
)

sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCENARIOS = ("Văn bản chuẩn", "OCR RapidOCR")
TOOL_NAMES = ("KeyBERT", "spaCy rule-based (ứng dụng)", "YAKE", "LlamaIndex", "KWE ứng dụng")
BRANDS = (
    "ASUS", "MSI", "GIGABYTE", "ASROCK", "INTEL", "AMD", "NVIDIA", "SAMSUNG",
    "KINGSTON", "CORSAIR", "CRUCIAL", "WD", "WESTERN DIGITAL", "KIOXIA",
    "SEAGATE", "DELL", "LG", "EIZO", "LOGITECH", "RAZER", "ZOWIE",
)


def split_keywords(value: str) -> set[str]:
    return {normalize_key(item) for item in value.split(";") if normalize_key(item)}


def rule_keywords(text: str, nlp=None) -> list[str]:
    source = (text or "").upper()
    candidates: list[str] = []
    for brand in BRANDS:
        if re.search(rf"(?<![A-Z0-9]){re.escape(brand)}(?![A-Z0-9])", source):
            candidates.append(brand)
    patterns = (
        r"\b(?:CORE\s*)?I[3579][ -]?\d{4,5}[A-Z]{0,3}\b",
        r"\bRYZEN\s*[3579]\s*\d{4,5}[A-Z0-9]{0,4}\b",
        r"\bRTX\s*\d{3,4}(?:\s*TI)?\b",
        r"\bRX\s*\d{3,4}\b",
        r"\b[A-Z0-9]{5,}(?:[-/][A-Z0-9]{2,})+\b",
        r"\b\d{1,4}\s?(?:GB|TB|MHZ|GB/S)\b",
    )
    for pattern in patterns:
        candidates.extend(re.findall(pattern, source))
    if nlp is not None:
        tokens = [token.text for token in nlp(source) if token.is_alpha or token.is_digit]
        for token in tokens:
            if len(token) >= 6 and any(ch.isdigit() for ch in token):
                candidates.append(token)
    result = []
    seen = set()
    for item in candidates:
        normalized = normalize_key(item)
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(item.strip())
        if len(result) == 3:
            break
    return result


def configure_tools() -> dict[str, tuple[Callable[[str], list[str]] | None, str]]:
    load_env_without_echo()
    tools: dict[str, tuple[Callable[[str], list[str]] | None, str]] = {}
    try:
        from keybert import KeyBERT

        model = KeyBERT(model="all-MiniLM-L6-v2")
        tools["KeyBERT"] = (
            lambda text: [word for word, _ in model.extract_keywords(text, top_n=3)],
            "",
        )
    except Exception as exc:
        tools["KeyBERT"] = (
            None,
            f"cài keybert (model embedding có thể cần tải thêm); lỗi {class_only_error(exc)}",
        )

    try:
        from loc_ma import rut_trich_keywords_kwe

        tools["spaCy rule-based (ứng dụng)"] = (
            lambda text: rut_trich_keywords_kwe(text, top_k=3),
            "",
        )
    except Exception as exc:
        tools["spaCy rule-based (ứng dụng)"] = (None, f"không nạp được rule KWE ứng dụng; lỗi {class_only_error(exc)}")

    try:
        import yake

        extractor = yake.KeywordExtractor(lan="en", n=3, top=3)
        tools["YAKE"] = (lambda text: [word for word, _ in extractor.extract_keywords(text)], "")
    except Exception as exc:
        tools["YAKE"] = (None, f"cài yake; lỗi {class_only_error(exc)}")

    llama_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not llama_key:
        tools["LlamaIndex"] = (None, "thiếu OPENAI_API_KEY để dùng LLM")
    else:
        try:
            from llama_index.core import Settings
            from llama_index.core.extractors import KeywordExtractor
            from llama_index.llms.openai import OpenAI
            from llama_index.core.schema import TextNode

            Settings.llm = OpenAI(model="gpt-3.5-turbo", api_key=llama_key)
            extractor = KeywordExtractor(keywords=3, show_progress=False)

            def llama_keywords(text: str) -> list[str]:
                result = extractor.extract([TextNode(text=text)])
                raw = result[0].get("excerpt_keywords", "").split(",") if result else []
                return [item.strip() for item in raw if item.strip()][:3]

            tools["LlamaIndex"] = (llama_keywords, "")
        except Exception as exc:
            tools["LlamaIndex"] = (
                None,
                f"cài llama-index-core và llama-index-llms-openai; lỗi {class_only_error(exc)}",
            )

    qwen_key = os.environ.get("QWEN_API_KEY", "").strip()
    if not qwen_key:
        tools["Qwen API"] = (None, "thiếu QWEN_API_KEY")
    else:
        try:
            import requests

            def qwen_keywords(text: str) -> list[str]:
                response = requests.post(
                    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
                    headers={"Authorization": f"Bearer {qwen_key}", "Content-Type": "application/json"},
                    json={
                        "model": "qwen-turbo",
                        "messages": [
                            {"role": "system", "content": "Extract up to 3 manufacturer, model, or part-number keywords. Return only a semicolon-separated list."},
                            {"role": "user", "content": text},
                        ],
                        "temperature": 0,
                    },
                    timeout=45,
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                return [item.strip() for item in content.split(";") if item.strip()][:3]

            tools["Qwen API"] = (qwen_keywords, "")
        except Exception as exc:
            tools["Qwen API"] = (None, f"thiếu requests/khởi tạo lỗi {class_only_error(exc)}")

    try:
        from loc_ma import rut_trich_keywords_kwe

        tools["KWE ứng dụng"] = (lambda text: rut_trich_keywords_kwe(text, top_k=3), "")
    except Exception as exc:
        tools["KWE ứng dụng"] = (None, f"không nạp được hàm ứng dụng: {class_only_error(exc)}")
    return tools


def main() -> int:
    prepare_output()
    labels = read_labels()
    tools = configure_tools()
    truth_available = labels_complete_for_kwe(labels)
    ocr_function = None
    try:
        from doc_anh import doc_chu

        ocr_function = doc_chu
    except Exception:
        pass

    ocr_texts: dict[str, str] = {}
    ocr_errors: dict[str, str] = {}
    if ocr_function is not None:
        for label in labels:
            filename = label.get("ten_anh", "")
            image = IMAGES_DIR / filename
            if not image.is_file():
                ocr_errors[filename] = "ảnh không tồn tại"
                continue
            try:
                ocr_texts[filename] = ocr_function(str(image)) or ""
            except Exception as exc:
                ocr_errors[filename] = f"OCR lỗi {class_only_error(exc)}"

    output_rows = []
    for tool_name in TOOL_NAMES:
        extractor, tool_reason = tools.get(tool_name, (None, "cấu hình công cụ chưa có"))
        for scenario in SCENARIOS:
            if scenario == "OCR RapidOCR" and ocr_function is None:
                reason = "không nạp được RapidOCR của ứng dụng"
                for label in labels:
                    output_rows.append(make_skip_row(label, tool_name, scenario, reason))
                continue
            if extractor is None:
                for label in labels:
                    output_rows.append(make_skip_row(label, tool_name, scenario, tool_reason))
                continue
            for label in labels:
                if scenario == "Văn bản chuẩn":
                    text = label.get("van_ban_chuan", "")
                else:
                    filename = label.get("ten_anh", "")
                    if filename in ocr_errors:
                        output_rows.append(make_skip_row(label, tool_name, scenario, ocr_errors[filename]))
                        continue
                    text = ocr_texts.get(filename, "")
                try:
                    start = time.perf_counter()
                    predicted = list(extractor(text or ""))[:3]
                    elapsed = time.perf_counter() - start
                    predicted = [str(item).strip() for item in predicted if str(item).strip()][:3]
                    positive = label.get("co_nhan") == "1"
                    expected = split_keywords(label.get("tu_khoa_chuan", ""))
                    actual = {normalize_key(item) for item in predicted if normalize_key(item)}
                    precision = recall = f1 = ""
                    if positive and expected:
                        true_positive = len(actual & expected)
                        precision = true_positive / len(actual) if actual else 0.0
                        recall = true_positive / len(expected)
                        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
                    noise = int(bool(predicted)) if label.get("co_nhan") == "0" else ""
                    output_rows.append({
                        "ten_anh": label.get("ten_anh", ""),
                        "cong_cu": tool_name,
                        "kich_ban": scenario,
                        "trang_thai": "OK",
                        "tu_khoa_du_doan": ";".join(predicted),
                        "tu_khoa_chuan": label.get("tu_khoa_chuan", ""),
                        "precision": precision if truth_available else "",
                        "recall": recall if truth_available else "",
                        "f1": f1 if truth_available else "",
                        "nhieu": noise if truth_available else "",
                        "thoi_gian_giay": f"{elapsed:.6f}",
                        "loi": "",
                    })
                except Exception as exc:
                    output_rows.append(make_skip_row(label, tool_name, scenario, f"lỗi {class_only_error(exc)}", status="LỖI"))

    if not truth_available:
        print("Ground truth KWE chưa đầy đủ; precision/recall/F1/nhiễu để trống.")
    write_csv(
        OUTPUT_DIR / "chi_tiet_kwe.csv",
        ["ten_anh", "cong_cu", "kich_ban", "trang_thai", "tu_khoa_du_doan", "tu_khoa_chuan",
         "precision", "recall", "f1", "nhieu", "thoi_gian_giay", "loi"],
        output_rows,
    )
    update_environment_report()
    write_summary_and_notes()
    print(f"Đã ghi {OUTPUT_DIR / 'chi_tiet_kwe.csv'}")
    return 0


def make_skip_row(label: dict[str, str], tool: str, scenario: str, reason: str, status: str = "BỎ QUA:") -> dict[str, str]:
    return {
        "ten_anh": label.get("ten_anh", ""),
        "cong_cu": tool,
        "kich_ban": scenario,
        "trang_thai": f"{status} {reason}",
        "tu_khoa_du_doan": "",
        "tu_khoa_chuan": label.get("tu_khoa_chuan", ""),
        "precision": "",
        "recall": "",
        "f1": "",
        "nhieu": "",
        "thoi_gian_giay": "",
        "loi": reason,
    }


if __name__ == "__main__":
    raise SystemExit(main())
