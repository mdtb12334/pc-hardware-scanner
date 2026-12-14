# Kết quả đo OCR, KWE và toàn ứng dụng

## OCR

| Công cụ | CER trung bình | Đọc đúng mã | Đọc đúng mã (partial ≥90) | Thời gian TB (s) | Trung vị (s) | Lớn nhất (s) |
|---|---:|---:|---:|---:|---:|---:|
| Azure Read API | BỎ QUA: thiếu AZURE_VISION_ENDPOINT hoặc AZURE_VISION_KEY | — | — | — | — | — |
| Google Cloud Vision | BỎ QUA: thiếu GOOGLE_APPLICATION_CREDENTIALS | — | — | — | — | — |
| Tesseract | BỎ QUA: không tìm thấy tesseract.exe; cài Tesseract OCR cho Windows rồi thêm vào PATH hoặc đặt TESSERACT_CMD | — | — | — | — | — |
| PaddleOCR | BỎ QUA: cài paddleocr và paddlepaddle phù hợp Windows; lỗi ModuleNotFoundError | — | — | — | — | — |
| Amazon Textract | BỎ QUA: thiếu một trong các biến AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION | — | — | — | — | — |
| RapidOCR (ứng dụng) | 0.0443 | 0.8750 | 0.8750 | 1.5539 | 1.5096 | 2.2087 |

## KWE (Precision, Recall, F1 trung bình theo ảnh)

| Công cụ | Kịch bản | Precision | Recall | F1 | Tỷ lệ nhiễu | Thời gian TB (s) |
|---|---|---:|---:|---:|---:|---:|
| KeyBERT | Văn bản chuẩn | BỎ QUA: cài keybert (model embedding có thể cần tải thêm); lỗi ModuleNotFoundError | — | — | — | — |
| KeyBERT | OCR RapidOCR | BỎ QUA: cài keybert (model embedding có thể cần tải thêm); lỗi ModuleNotFoundError | — | — | — | — |
| spaCy rule-based | Văn bản chuẩn | 0.6181 | 0.5208 | 0.5347 | — | 0.0004 |
| spaCy rule-based | OCR RapidOCR | 0.6597 | 0.4583 | 0.5181 | — | 0.0003 |
| YAKE | Văn bản chuẩn | 0.0000 | 0.0000 | 0.0000 | — | 0.0018 |
| YAKE | OCR RapidOCR | 0.0278 | 0.0278 | 0.0278 | — | 0.0010 |
| LlamaIndex | Văn bản chuẩn | BỎ QUA: thiếu OPENAI_API_KEY để dùng LLM | — | — | — | — |
| LlamaIndex | OCR RapidOCR | BỎ QUA: thiếu OPENAI_API_KEY để dùng LLM | — | — | — | — |
| Qwen API | Văn bản chuẩn | BỎ QUA: thiếu QWEN_API_KEY | — | — | — | — |
| Qwen API | OCR RapidOCR | BỎ QUA: thiếu QWEN_API_KEY | — | — | — | — |
| KWE ứng dụng | Văn bản chuẩn | 0.3264 | 0.3056 | 0.3139 | — | 0.0010 |
| KWE ứng dụng | OCR RapidOCR | 0.3264 | 0.3056 | 0.3139 | — | 0.0004 |

## Toàn ứng dụng

| Công cụ | KHOP_DUNG | KHOP_SAI | NONE_DUNG | BO_SOT | Khác/thiếu nhãn |
|---|---:|---:|---:|---:|---:|
| Pipeline ứng dụng | 24 | 0 | 0 | 0 | 0 |

> Chỉ các mẫu có nhãn chuẩn đầy đủ được dùng để tính metrics. Dấu — nghĩa là chưa đo/không áp dụng, không phải 0.
