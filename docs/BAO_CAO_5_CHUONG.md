# CHƯƠNG 1 - GIỚI THIỆU LĨNH VỰC VÀ KIẾN TRÚC HỆ THỐNG

PC Hardware Scanner nhận ảnh tem linh kiện PC/laptop, chạy OCR bằng RapidOCR, rút trích mã/từ khóa bằng domain-aware KWE + Regex + RapidFuzz, tra kho `kho.json`, rồi tìm web dự phòng. Hệ thống gồm frontend PWA, FastAPI backend, module OCR, module KWE, kho dữ liệu và module tìm kiếm.

Luồng: ảnh -> tiền xử lý/EXIF/CLAHE -> OCR -> chuẩn hóa + tìm mã -> KWE -> tra kho -> tìm web -> JSON/PWA.

# CHƯƠNG 2 - NGHIÊN CỨU OCR

Năm công cụ được đưa vào benchmark: Azure Read API, Google Cloud Vision, Tesseract, PaddleOCR và RapidOCR ứng dụng. Bộ ảnh synthetic gồm 24 ảnh, kích thước 1400x780, 4 ảnh cho 6 loại CPU/GPU/RAM/SSD/monitor/mouse.

Ground truth: `report_tools/dataset_verified/labels.csv`; CER dùng edit distance theo ký tự, chia cho độ dài ground truth sau chuẩn hóa chữ hoa và khoảng trắng. Pipeline ứng dụng đã đo RapidOCR CER trung bình 0.0442501629 (làm tròn báo cáo 0.0443), độ chính xác mã 21/24 và pipeline 24/24. Azure, Google, Tesseract và PaddleOCR là trạng thái CHƯA XÁC THỰC/CHƯA CÓ CẤU HÌNH trong môi trường hiện tại.

Biểu đồ kết quả: `report_tools/output/hinh_2_1_cer.png`; dữ liệu chi tiết: `report_tools/output/chi_tiet_ocr.csv`.

# CHƯƠNG 3 - NGHIÊN CỨU KWE

Năm phương pháp benchmark: KeyBERT, spaCy rule-based, YAKE, LlamaIndex và KWE ứng dụng. Precision/Recall/F1 được tính tập chuẩn và top-k dự đoán bằng tập chuẩn hóa; công thức F1 = 2PR/(P+R).

Kết quả hiện xác nhận: spaCy rule-based F1 văn bản chuẩn 0.5347, OCR 0.5181; YAKE F1 0.0000/0.0278; KWE ứng dụng 0.3139 ở cả hai kịch bản. KeyBERT và LlamaIndex chưa có dependencies/key để chạy.

Biểu đồ: `report_tools/output/hinh_3_1_f1.png`; dữ liệu: `report_tools/output/chi_tiet_kwe.csv`. Chưa thể tuyên bố winner cuối cùng nếu chưa chạy đủ 5 phương pháp.

# CHƯƠNG 4 - KẾT NỐI OCR VÀ KWE TRONG APPLICATION

Ảnh được chuyển thành chuỗi OCR UTF-8, sau đó `tim_ma()` tìm mã và `rut_trich_keywords_kwe()` rút tối đa 3 từ khóa. Kết quả trung gian là chuỗi Python Unicode, sau đó được đóng gói thành JSON `/predict`.

Không sử dụng AI/LLM trong application hiện tại. Nền tảng benchmark có prompt Qwen để trích tối đa 3 từ khóa; prompt yêu cầu trả danh sách phân tách bằng dấu phẩy, hiện chưa cấu hình key. Chưa gọi Qwen trong đường pipeline application.

# CHƯƠNG 5 - ĐÁNH GIÁ VÀ PHÂN CÔNG

MSSV, họ tên và phần trăm đóng góp chưa có trong repository. Bảng chính thức nằm trong `docs/DANH_SACH_THANH_VIEN.csv`; hiện ghi THIẾU thay vì tự tạo dữ liệu giả.
