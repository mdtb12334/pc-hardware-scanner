# Bộ công cụ đo OCR, KWE và toàn ứng dụng

Các script trong thư mục này không sửa mã nguồn ứng dụng. Bộ benchmark dùng môi trường `.venv_bench` riêng, tách khỏi `.venv` của ứng dụng và `requirements.txt`.

## 1. Chuẩn bị môi trường trên Windows PowerShell

Mở PowerShell tại thư mục gốc repository:

```powershell
py -3.11 -m venv .venv_bench
.\.venv_bench\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r report_tools\requirements_bench.txt
```

Nếu PowerShell chặn kích hoạt môi trường, có thể gọi Python trực tiếp:

```powershell
.\.venv_bench\Scripts\python.exe -m pip install -r report_tools\requirements_bench.txt
```

Bộ requirements cài các phụ thuộc lõi, RapidOCR và hai KWE nhẹ (spaCy, YAKE). Các gói tùy chọn không tự cài đặt để tránh tải những framework nặng không cần dùng; chỉ cài nếu muốn đo công cụ đó:

```powershell
python -m pip install keybert
python -m pip install paddleocr
python -m pip install google-cloud-vision boto3
python -m pip install llama-index-core llama-index-llms-openai
```

PaddleOCR có thể cần cài riêng `paddlepaddle` phù hợp với phiên bản Python/Windows theo hướng dẫn chính thức của PaddlePaddle. Nếu không cài được thư viện hoặc thiếu biến cấu hình, công cụ ghi `BỎ QUA` cùng lý do, không in giá trị khóa. Tesseract cần cả package `pytesseract` lẫn chương trình `tesseract.exe`; cài Tesseract OCR cho Windows và thêm thư mục cài đặt vào `PATH`, hoặc đặt biến `TESSERACT_CMD` trỏ tới file thực thi.

## 2. Bổ sung nhãn chuẩn

Ảnh được đặt tại `report_tools\dataset\images\`. Điền `report_tools\dataset\labels.csv` bằng UTF-8/CSV với đúng các cột:

```text
ten_anh,loai,co_nhan,van_ban_chuan,tu_khoa_chuan,ma_dung
```

- `co_nhan`: `1` nếu có chữ trên linh kiện; `0` nếu không.
- `van_ban_chuan`: toàn bộ chữ chuẩn đọc được trên nhãn.
- `tu_khoa_chuan`: các hãng/model/P/N chuẩn, phân cách bằng dấu `;`.
- `ma_dung`: mã sản phẩm đúng trong kho hoặc `NONE` nếu không có trong kho.

Nếu CSV chưa tồn tại, checker tạo mẫu liệt kê các ảnh với các trường nhãn để trống. Không có số đo CER/KWE/toàn ứng dụng hợp lệ khi thiếu ground truth; script sẽ để trống metric thay vì coi thiếu nhãn là điểm 0.

### Bộ dữ liệu tổng hợp có nhãn chuẩn

Bộ ảnh đã thu thập trước đó được giữ nguyên trong `report_tools\dataset\`; một số ảnh không khớp loại linh kiện ghi trong manifest nên không dùng bộ đó để công bố metric. Tạo bộ benchmark tổng hợp, có nội dung văn bản và mã đối chiếu trực tiếp với `kho.json`, bằng:

```powershell
python report_tools\create_synthetic_dataset.py
$env:REPORT_DATASET_DIR = "report_tools\dataset_verified"
```

Sau đó chạy các công cụ bên dưới trong cùng cửa sổ PowerShell. Bộ mới có 24 ảnh minh họa tổng hợp (4 ảnh mỗi loại CPU/GPU/RAM/SSD/MONITOR/MOUSE); đây là phép thử OCR trên nhãn dựng bằng máy, không thay thế đánh giá bằng ảnh linh kiện thực. Bỏ chọn bộ này và quay về dataset mặc định bằng:

```powershell
Remove-Item Env:REPORT_DATASET_DIR
```

## 3. Chạy công cụ theo thứ tự

```powershell
python report_tools\kiem_tra_dataset.py
python report_tools\chay_ocr.py
python report_tools\chay_kwe.py
python report_tools\chay_ung_dung.py
```

Checker báo ảnh không có nhãn, ảnh lỗi, dòng nhãn không có ảnh, kích thước ảnh và trường ground truth trống. RapidOCR chỉ được gọi trong checker cho các ảnh đã gán `co_nhan=1`.

### Cấu hình dịch vụ tùy chọn

Đặt các biến môi trường trong phiên PowerShell trước khi chạy script, hoặc cấu hình trong `.env` ở gốc repository:

- Azure Read API: `AZURE_VISION_ENDPOINT`, `AZURE_VISION_KEY`
- Google Cloud Vision: `GOOGLE_APPLICATION_CREDENTIALS` (đường dẫn file credentials)
- Amazon Textract: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`
- Qwen API: `QWEN_API_KEY`
- LlamaIndex/OpenAI: `OPENAI_API_KEY`
- Tesseract tùy chọn: `TESSERACT_CMD`

Không ghi khóa vào CSV, báo cáo, log hoặc mã nguồn. Không chụp/gửi file `.env`; script chỉ đọc cấu hình khi cần và mọi lỗi được rút gọn thành loại exception để tránh lộ nội dung request.

## 4. Đầu ra

Tất cả kết quả được ghi trong `report_tools\output\`:

- `kiem_tra_dataset.md`
- `chi_tiet_ocr.csv` và văn bản thô theo công cụ trong `ocr_raw\`
- `chi_tiet_kwe.csv`
- `chi_tiet_ung_dung.csv` và các trường hợp nhầm trong `ca_khop_sai.csv`
- `ket_qua.md`, `ghi_chu_dang_cho.md`, `moi_truong.md`
- `hinh_2_1_cer.png`, `hinh_3_1_f1.png` chỉ khi có dữ liệu nhãn đủ để tính metric tương ứng.

Chạy lại script sẽ cập nhật các file đầu ra tương ứng. Kết quả phụ thuộc vào ảnh, ground truth, dịch vụ/key và các thư viện thực tế tại thời điểm chạy.
