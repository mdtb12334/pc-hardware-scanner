# Ghi chú đang chờ

- OCR CER/tỷ lệ đọc mã chưa tính: điền `co_nhan` (0/1), `van_ban_chuan` cho ảnh có chữ và `ma_dung` cho mọi ảnh.
- KWE Precision/Recall/F1 chưa tính: điền `co_nhan` và `tu_khoa_chuan` cho ảnh có chữ.
- Đánh giá toàn ứng dụng chưa phân loại đủ: điền `co_nhan` và `ma_dung` (mã kho hoặc NONE).
- BỎ QUA: cài keybert (model embedding có thể cần tải thêm); lỗi ModuleNotFoundError
- BỎ QUA: cài paddleocr và paddlepaddle phù hợp Windows; lỗi ModuleNotFoundError
- BỎ QUA: không tìm thấy tesseract.exe; cài Tesseract OCR cho Windows rồi thêm vào PATH hoặc đặt TESSERACT_CMD
- BỎ QUA: thiếu AZURE_VISION_ENDPOINT hoặc AZURE_VISION_KEY
- BỎ QUA: thiếu GOOGLE_APPLICATION_CREDENTIALS
- BỎ QUA: thiếu OPENAI_API_KEY để dùng LLM
- BỎ QUA: thiếu QWEN_API_KEY
- BỎ QUA: thiếu một trong các biến AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION
