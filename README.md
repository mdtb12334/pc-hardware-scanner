# Hệ thống Nhận diện Linh kiện PC/Laptop bằng OCR

Ứng dụng web FastAPI kết nối pipeline 4 bước:
1. **Đọc ảnh (`doc_anh.py`)**: Xoay đúng chiều EXIF (kể cả PNG nền trong suốt), ghép nền tương phản, tăng tương phản (CLAHE), làm nét và nhận diện chữ theo thứ tự đọc bằng RapidOCR (`rapidocr_onnxruntime`). Trả lỗi `503` nếu môi trường chưa cài đặt được RapidOCR.
2. **Lọc mã & từ khóa (`loc_ma.py`)**: Tách chữ OCR dính liền, loại bỏ số serial/nhiễu, trích xuất mã linh kiện (`tim_ma`) có khóa hậu tố GPU/CPU và dung lượng RAM/SSD, đồng thời rút trích từ khóa kỹ thuật (`rut_trich_keywords_kwe`) bằng Domain-aware KWE + Regex + RapidFuzz.
3. **Tra cứu kho & tìm web (`kho_du_lieu.py`, `thong_tin_web.py`, `tim_kiem_google.py`)**: Đối chiếu mã linh kiện với `kho.json` (`tra_cuu`) để lấy tên gọi, công dụng, thông số kỹ thuật; nếu kho chưa có thì tự động tìm trên web (qua Google Custom Search API hoặc `ddgs` đa nguồn) và tạo link Google Search.
4. **API & Giao diện (`server.py`, `static/index.html`, `static/manifest.json`, `static/icon.svg`)**: Phục vụ giao diện web mobile-first/PWA tại `/` và API `POST /predict` (hỗ trợ JPG, PNG, WEBP).

## Chạy Local

1. Tạo môi trường ảo với **Python 3.10–3.12** (khuyến nghị `3.11.9` để hỗ trợ đầy đủ `rapidocr_onnxruntime`) và cài thư viện:
   ```bash
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Tạo file `.env` từ mẫu (tùy chọn):
   ```bash
   cp .env.example .env
   ```
3. Khởi động server:
   ```bash
   .\.venv\Scripts\python.exe -m uvicorn server:app --reload
   ```
4. Mở trình duyệt tại `http://localhost:8000` (hoặc dùng tunnel HTTPS nếu test camera trên điện thoại).

### OCR phụ thuộc hệ thống
- Ứng dụng ưu tiên Tesseract nếu tìm thấy executable; nếu không tìm thấy sẽ fallback sang RapidOCR.
- Windows: cài `UB-Mannheim.TesseractOCR` hoặc đặt `TESSERACT_CMD` trỏ tới `tesseract.exe`.
- Không có Tesseract vẫn chạy bằng RapidOCR cục bộ.

## Chạy Kiểm thử Tự động

```bash
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

*(Nếu muốn chạy kèm bộ kiểm thử HTTP `TestClient` cho `server.py`, cài thêm `httpx` trong môi trường dev/test).*

## Triển khai lên Render (Gói Free 512 MB RAM - Môi trường Python gốc)

### Biến môi trường cần cài (Environment Variables)
- `PYTHON_VERSION`: Đặt `3.11.9` để cài `rapidocr_onnxruntime` / `onnxruntime` ổn định.
- `PORT`: Render tự gán (mặc định `8000` khi chạy local nếu không truyền `PORT`).
- `UVICORN_RELOAD`: *(Tùy chọn, mặc định `false`)* Chỉ bật `true` khi phát triển local bằng `python server.py`.
- `ALLOWED_ORIGINS`: *(Tùy chọn, mặc định `*`)* Danh sách origin được phép gọi CORS, cách nhau bằng dấu phẩy (ví dụ `https://your-app.onrender.com`).
- `MAX_IMAGE_SIZE_MB`: *(Tùy chọn, mặc định `8`)* Giới hạn dung lượng ảnh tải lên tối đa (MB) để tránh tràn RAM; hệ thống kiểm tra định dạng (`JPG`/`PNG`/`WEBP`), giới hạn độ phân giải `25 MP`, thu nhỏ cạnh dài về `<= 1024px`, giới hạn 1 tác vụ OCR cùng lúc và nạp model RapidOCR theo kiểu lazy singleton (chỉ nạp 1 lần).
- `GOOGLE_API_KEY`, `GOOGLE_CX`: *(Tùy chọn)* Dùng khi gọi tìm kiếm Google Custom Search API tự động.

> **Lưu ý:** Hệ thống thống nhất dùng **RapidOCR (`rapidocr_onnxruntime`)** kết hợp `opencv-python-headless` làm engine OCR cục bộ mặc định, không cần API key OCR bên ngoài.

### Lệnh Build và Start chuẩn cho Render
- **Environment**: `Python 3` (không dùng `Dockerfile` để Render tự nhận diện môi trường Python gốc).
- **Build Command**:
  ```bash
  pip install -r requirements.txt
  ```
- **Start Command**:
  ```bash
  uvicorn server:app --host 0.0.0.0 --port $PORT
  ```
- Sau khi deploy xong, kiểm tra `/health` trả về `{"status": "ok"}`, `/static/manifest.json` trả `200`, và mở `/` trên trình duyệt/điện thoại.

## Cài đặt PWA lên màn hình chính điện thoại
Ứng dụng đã cấu hình `static/manifest.json` (`/manifest.json` và `/static/manifest.json`), icon PNG 192/512, và Service Worker (`/static/sw.js`) với scope `/`:
- Nút **Tải ứng dụng** trên web mở hộp thoại cài PWA khi trình duyệt hỗ trợ; nếu không, nút hướng dẫn cài từ menu trình duyệt (iOS dùng Safari → Chia sẻ → Thêm vào màn hình chính).
- **Android (Chrome / Edge):** Mở địa chỉ web (qua HTTPS hoặc `localhost`) -> nhấn biểu tượng menu `⋮` -> chọn **Cài đặt ứng dụng** (*Install app*) hoặc **Thêm vào màn hình chính** (*Add to Home screen*).
- **iOS (Safari):** Mở địa chỉ web -> nhấn nút **Chia sẻ** (*Share*) -> chọn **Thêm vào MH chính** (*Add to Home Screen*).

## Theo dõi thống kê phiên chạy (`/stats`)
- Truy cập `GET /stats` (ví dụ: `http://localhost:8000/stats` hoặc `https://<ten-app>.onrender.com/stats`) để xem thống kê nhẹ trong bộ nhớ phiên chạy hiện tại:
  - `tong_luot_quet`: tổng số lượt quét đã xử lý.
  - `thoi_gian_xu_ly_tb_ms`: thời gian xử lý trung bình mỗi lượt (ms).
  - `tu_khoa_chua_co_trong_kho`: danh sách mã/từ khóa KWE chưa tìm thấy trong `kho.json` để nhóm bổ sung dữ liệu.
