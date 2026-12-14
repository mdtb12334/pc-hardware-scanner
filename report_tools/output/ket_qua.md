# Kết quả đo OCR, KWE và toàn ứng dụng

## OCR

| Công cụ | CER trung bình | Đọc đúng mã | Đọc đúng mã (partial ≥90) | Thời gian TB (s) | Trung vị (s) | Lớn nhất (s) |
|---|---:|---:|---:|---:|---:|---:|
| Azure Read API | BỎ QUA: thiếu AZURE_VISION_ENDPOINT hoặc AZURE_VISION_KEY | — | — | — | — | — |
| Google Cloud Vision | BỎ QUA: thiếu GOOGLE_APPLICATION_CREDENTIALS | — | — | — | — | — |
| Tesseract | 0.0032 | 0.8333 | 0.9583 | 0.3822 | 0.3747 | 0.4409 |
| PaddleOCR | BỎ QUA: cài paddleocr và paddlepaddle phù hợp Windows; lỗi ModuleNotFoundError | — | — | — | — | — |
| RapidOCR (ứng dụng) | 0.0443 | 0.8750 | 0.8750 | 1.3812 | 1.3470 | 1.8420 |

## KWE (Precision, Recall, F1 trung bình theo ảnh)

| Công cụ | Kịch bản | Precision | Recall | F1 | Tỷ lệ nhiễu | Thời gian TB (s) |
|---|---|---:|---:|---:|---:|---:|
| KeyBERT | Văn bản chuẩn | 0.3056 | 0.3403 | 0.3194 | — | 0.0322 |
| KeyBERT | OCR RapidOCR | 0.2639 | 0.2917 | 0.2750 | — | 0.0221 |
| spaCy rule-based (ứng dụng) | Văn bản chuẩn | 0.3264 | 0.3056 | 0.3139 | — | 0.0007 |
| spaCy rule-based (ứng dụng) | OCR RapidOCR | 0.3264 | 0.3056 | 0.3139 | — | 0.0004 |
| YAKE | Văn bản chuẩn | 0.0000 | 0.0000 | 0.0000 | — | 0.0009 |
| YAKE | OCR RapidOCR | 0.0278 | 0.0278 | 0.0278 | — | 0.0008 |
| LlamaIndex | Văn bản chuẩn | BỎ QUA: thiếu OPENAI_API_KEY để dùng LLM | — | — | — | — |
| LlamaIndex | OCR RapidOCR | BỎ QUA: thiếu OPENAI_API_KEY để dùng LLM | — | — | — | — |
| KWE ứng dụng | Văn bản chuẩn | 0.3264 | 0.3056 | 0.3139 | — | 0.0004 |
| KWE ứng dụng | OCR RapidOCR | 0.3264 | 0.3056 | 0.3139 | — | 0.0003 |

## Toàn ứng dụng

| Công cụ | KHOP_DUNG | KHOP_SAI | NONE_DUNG | BO_SOT | Khác/thiếu nhãn |
|---|---:|---:|---:|---:|---:|
| Pipeline ứng dụng | 24 | 0 | 0 | 0 | 0 |

> Chỉ các mẫu có nhãn chuẩn đầy đủ được dùng để tính metrics. Dấu — nghĩa là chưa đo/không áp dụng, không phải 0.
