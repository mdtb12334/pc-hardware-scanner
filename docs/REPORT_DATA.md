# DỮ LIỆU NGHIÊN CỨU ĐỒ ÁN — PC HARDWARE SCANNER

Nơi phân tích: repository `mdtb12334/pc-hardware-scanner`, clone tại `C:\Users\ADMIN\OneDrive\Documents\GitHub\26C01_KNM_GROUP9\pc-hardware-scanner`.
Ngày phân tích: 14/12/2026.

## 1. Tổng quan

PC Hardware Scanner là ứng dụng web nhận diện linh kiện PC/laptop từ ảnh nhãn bằng pipeline OCR và đối chiếu dữ liệu. Đầu vào là ảnh JPEG, PNG hoặc WEBP do người dùng tải lên hoặc chụp từ camera. Ứng dụng tiền xử lý ảnh, đọc chữ bằng RapidOCR, chuẩn hóa/loại nhiễu và rút trích từ khóa. Đầu ra gồm mã linh kiện, tên gọi, công dụng và thông số kỹ thuật. Hệ thống tra mã trong kho `kho.json` trước, rồi tìm web bằng Google Custom Search hoặc DDGS nếu không khớp kho. Backend FastAPI phục vụ API `/predict` và giao diện static/PWA.

### Cây thư mục tối đa 3 cấp

```text
pc-hardware-scanner/
├── doc_anh.py                 # tiền xử lý ảnh và đọc chữ bằng RapidOCR
├── loc_ma.py                  # chuẩn hóa OCR, KWE và khớp mã
├── kho_du_lieu.py             # nạp/tra cứu kho.json
├── kho.json                   # cơ sở dữ liệu linh kiện và alias
├── thong_tin_web.py           # trích thông tin và thông số từ kết quả web
├── tim_kiem_google.py         # Google Search API/DDGS và tạo URL Google
├── server.py                  # FastAPI, validate upload, endpoint /predict
├── requirements.txt           # danh sách thư viện Python
├── README.md                  # hướng dẫn local, Render và PWA
├── .env.example               # tên mẫu các biến môi trường
├── .gitignore                 # loại trừ secret, .venv, cache
├── static/
│   ├── index.html             # giao diện tải/chụp ảnh và hiển thị kết quả
│   ├── manifest.json          # cấu hình PWA
│   ├── sw.js                  # service worker/PWA
│   ├── icon-192.png           # icon PWA 192px
│   └── icon-512.png           # icon PWA 512px
└── tests/
    └── test_pipeline.py       # unittest cho kho, OCR, KWE, timeout và server
```

Nguồn: `README.md:1-8`, `README.md:56-68`, `kho_du_lieu.py:1-30`, `server.py:1-16`, `static/index.html:1-19`.

### Ngôn ngữ và phiên bản

| Thành phần | Phiên bản/chuẩn |
|---|---|
| Python | README khuyến nghị 3.11.9; README nêu hỗ trợ 3.10–3.12 |
| FastAPI/Uvicorn | Không khóa phiên bản cụ thể trong `requirements.txt` |
| JavaScript | Không có file manifest package/build; giao diện chạy trình duyệt thuần |
| HTML/CSS | HTML5; Tailwind CDN và Lucide CDN |

Nguồn: `README.md:12-18`, `README.md:31-52`, `requirements.txt:1-11`, `static/index.html:15-19`.

### 13 thư viện: đối chiếu thực tế

`requirements.txt` hiện có **11 dòng**, không có 13 thư viện. Tất cả dòng sau đây đều tồn tại trong file.

| Thư viện | Phiên bản | Dùng ở file nào | Mục đích |
|---|---|---|---|
| `fastapi` | Không ghi | `server.py` | Khung API FastAPI |
| `uvicorn` | Không ghi | `server.py` | WSGI/ASGI server chạy app |
| `python-multipart` | Không ghi | `server.py` | Parser upload `multipart/form-data` |
| `python-dotenv` | Không ghi | `server.py`, `tim_kiem_google.py` | Nạp `.env` |
| `rapidocr_onnxruntime` | Không ghi | `doc_anh.py` | Engine OCR local |
| `rapidfuzz` | Không ghi | `loc_ma.py` | So khớp chuỗi `fuzz.ratio/process.extractOne` |
| `opencv-python-headless` | Không ghi | `doc_anh.py` | Decode, resize, CLAHE, sharpen |
| `numpy` | Không ghi | `doc_anh.py` | Mảng ảnh/biến đổi ảnh |
| `pillow` | Không ghi | `doc_anh.py`, `server.py`, tests | EXIF, transparency, validate ảnh |
| `ddgs` | Không ghi | `tim_kiem_google.py` | Tìm kiếm web fallback |
| `requests` | Không ghi | `tim_kiem_google.py` | Gọi Google Custom Search API |

Không phát hiện thư viện khai báo nhưng chưa import trong `requirements.txt`; `httpx` chỉ được đề cập là thư viện dev/test trong README và không nằm trong requirements. `duckduckgo_search` không nằm trong requirements nhưng code có import fallback. Nguồn: `requirements.txt:1-11`, `README.md:20-24`, `tim_kiem_google.py:38-49`, `tim_kiem_google.py:81-97`.

## 2. Luồng xử lý end-to-end

| Bước | File | Hàm | Đầu vào | Đầu ra |
|---|---|---|---|---|
| 1 | `doc_anh.py` | `doc_chu(anh)` | `bytes` hoặc đường dẫn ảnh | Chuỗi OCR thô đã sắp thứ tự |
| 2 | `loc_ma.py` | `tim_ma(chu)` | Chuỗi OCR | Mã linh kiện khớp hoặc `None` |
| 2b | `loc_ma.py` | `rut_trich_keywords_kwe(chu, top_k=3)` | Chuỗi OCR | Danh sách tối đa 3 từ khóa |
| 3 | `kho_du_lieu.py` | `tra_cuu(ma)` | Mã đã chuẩn hóa | Bản ghi kho hoặc `None` |
| 4 | `thong_tin_web.py` | `tim_thong_tin_web(keywords, chu_ocr)` | KWE và OCR | Thông tin web/nguồn hoặc `None` |
| 5 | `tim_kiem_google.py` | `tim_kiem_web_tu_dong(...)` / `tao_link_google_search(...)` | KWE | Kết quả web hoặc URL Google |
| 6 | `server.py` | `predict(file)` | UploadFile | JSON `/predict` |
| 7 | `static/index.html` | `recognizeSelectedFile()` | FormData ảnh | Hiển thị kết quả/lỗi |

Nguồn: `doc_anh.py:125-159`, `loc_ma.py:330-483`, `loc_ma.py:662-789`, `kho_du_lieu.py:61-65`, `thong_tin_web.py:122-170`, `tim_kiem_google.py:16-34`, `tim_kiem_google.py:79-123`, `server.py:170-300`.

### Mermaid flowchart

```mermaid
flowchart TD
  A[Chọn/chụp ảnh] --> B[Validate định dạng, dung lượng, pixels]
  B -->|Hợp lệ| C[doc_chu: tiền xử lý + RapidOCR]
  B -->|400/413| E1[Trả lỗi]
  C -->|Có chữ| D[tim_ma + rut_trich_keywords_kwe]
  C -->|Không có chữ| E2[thanh_cong false]
  D --> F[tra_cuu kho.json]
  F -->|Khớp| G[du_lieu_kho]
  F -->|Không khớp| H[tim_thong_tin_web]
  H -->|Có kết quả| I[du_lieu_web]
  H -->|Offline/không có| J[google_search_url]
  G --> K[JSON /predict + giao diện]
  I --> K
  J --> K
  E1 --> K
  E2 --> K
```

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant F as static/index.html
  participant S as FastAPI server.py
  participant O as doc_anh.doc_chu
  participant L as loc_ma
  participant K as kho_du_lieu
  participant W as thong_tin_web/DDGS
  U->>F: Chọn/chụp ảnh
  F->>S: POST /predict multipart/form-data
  S->>S: Validate size/format/pixels
  alt OCR engine chưa nạp được
    S-->>F: 503 JSON
  else OCR lỗi đọc
    S-->>F: thanh_cong false
  else OCR thành công
    S->>O: run_in_threadpool(doc_chu)
    O-->>S: chu_tho_ocr
    S->>L: tim_ma / rut_trich_keywords_kwe
    L-->>S: ma_linh_kien / keywords
    S->>K: tra_cuu
    alt Có trong kho
      K-->>S: ten_goi/cong_dung/thong_so
    else Không có trong kho
      S->>W: tim_thong_tin_web
      alt Có kết quả web
        W-->>S: du_lieu_web
      else Offline/timeout
        W-->>S: None
        S->>S: tao_link_google_search
      end
    end
    S-->>F: JSON /predict
  end
```

### Chữ ký hàm

| Thiết kế ban đầu | Thực tế |
|---|---|
| `doc_chu` | `def doc_chu(anh: bytes | str) -> str` — khớp về ý nghĩa, thêm hỗ trợ bytes/str |
| `tim_ma` | `def tim_ma(chu: str) -> str | None` — khớp |
| `tra_cuu` | `def tra_cuu(ma: str | None) -> dict[str, str] | None` — khớp, chuyển sang dict thay vì API/ten hàm bên ngoài |

Nguồn: `doc_anh.py:125-159`, `loc_ma.py:662-789`, `kho_du_lieu.py:61-65`.

### Trường JSON `/predict`

| Trường | Ý nghĩa | Ví dụ thật từ test/README/code |
|---|---|---|
| `thanh_cong` | Có kết quả hay không | `true` khi kho/web/KWE có kết quả; ví dụ code |
| `che_do_mau` | Cờ chế độ mẫu | `false` |
| `chu_tho_ocr` | Chuỗi OCR thô | `ASUS PHOENIX GEFORCE GTX 1650 OC 4GB` |
| `ma_linh_kien` | Mã hiển thị/khớp | `MZ-V8P1T0`, `I5-12400F` |
| `ten_linh_kien` | Tên gọi | `Vi xử lý CPU Intel Core i5-12400F` |
| `keywords_kwe` | Từ khóa tối đa 3 | `["FURY BEAST", "KF432C16BB/8"]` |
| `cau_truy_van_google` | Query Google | Tạo từ `keywords_kwe` |
| `google_search_url` | URL Google | `https://www.google.com/search?q=...` |
| `du_lieu_kho` | Bản ghi kho | Bản ghi `ma_linh_kien`, `loai_linh_kien`, `hang_san_xuat`, `ten_goi`, `cong_dung`, `thong_so` |
| `du_lieu_web` | Bản ghi web dự phòng | `tim_thay_tren_web`, `nguon`, cùng các trường kho |
| `thong_bao` | Mô tả trạng thái | `Không đọc được chữ nào...`; `Đã nhận diện mã ... nhưng chưa có trong kho dữ liệu nội bộ.` |

Ví dụ trong test: `tests/test_pipeline.py:137-169`; thông số response: `server.py:219-300`; fallback không có: `server.py:178-206`.

## 3. OCR (`doc_anh.py`)

- Thư viện: `rapidocr_onnxruntime`, `opencv-python-headless`, `numpy`, `Pillow`.
- Phiên bản: không khóa trong `requirements.txt`; dòng nguồn `requirements.txt:5-8`.
- Nạp engine lazy singleton: `_OCR_ENGINE=None`, lock `_OCR_LOCK`; `_lay_ocr_engine()` nạp trong khóa, truyền `rec_batch_num=1`, `det_limit_type="max"`, `det_limit_side_len=960`, có fallback `RapidOCR()` khi constructor không nhận tham số. Nguồn: `doc_anh.py:12-32`.
- Ngưỡng độ tin cậy: bỏ vùng chữ `< 0.25`; trong hằng code `0.25`. Nguồn: `doc_anh.py:100-103`.
- Kích thước: cạnh dài tối đa `1024px`; tối đa `25_000_000` pixels (~25MP); kích thước decode giảm dần với `REDUCED_COLOR_4/2/IMREAD_COLOR`. Nguồn: `doc_anh.py:7-10`, `doc_anh.py:34-39`, `doc_anh.py:75-80`.
- Tiền xử lý: đọc EXIF và ghép nền cho PNG trong suốt; giảm độ trong suốt bằng nền trắng/đen theo độ sáng; resize cạnh dài; chuyển LAB; CLAHE clipLimit 2.0/tile 8x8; GaussianBlur + addWeighted làm nét. Nguồn: `doc_anh.py:42-73`, `doc_anh.py:75-123`.

Code chính (12 dòng):

```python
img_upright = ImageOps.exif_transpose(img)
rgba = img_upright.convert("RGBA")
rgba.thumbnail((MAX_OCR_EDGE * 2, MAX_OCR_EDGE * 2))
lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
l_channel, a_channel, b_channel = cv2.split(lab)
clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
l_enhanced = clahe.apply(l_channel)
gaussian = cv2.GaussianBlur(img_balanced, (0, 0), 2.0)
sharpened = cv2.addWeighted(img_balanced, 1.5, gaussian, -0.5, 0)
```

Nguồn: `doc_anh.py:42-73`, `doc_anh.py:104-123`.

Thời gian OCR đo thật: **KHÔNG TÌM THẤY – cần nhóm bổ sung** cho ảnh OCR thực tế. Sau khi cài Python 3.11.9 và dependencies, benchmark đã chạy nhưng không có ảnh trong `report_tools/images/`, nên chưa tạo số timing OCR.

### OCR engines trong tài liệu/git

| Công nghệ | Trích/ghi chú |
|---|---|
| Azure | KHÔNG TÌM THẤY – không tìm thấy trong code, README, tests hoặc git log |
| Google Vision | KHÔNG TÌM THẤY |
| Tesseract | KHÔNG TÌM THẤY |
| PaddleOCR | KHÔNG TÌM THẤY |
| RapidOCR | README: thống nhất dùng RapidOCR, không cần API key OCR ngoài; `README.md:31-41` |

Lý do đổi sang RapidOCR không được ghi trong tài liệu/git ngoài ghi chú giảm RAM và engine cục bộ cho Render: `README.md:31-41`, `doc_anh.py:20-28`.

## 4. KWE và lọc mã

- Chuẩn hóa: `.upper()`, tách cụm `GEFORCE/RTX`, `RADEON/RX`, AMD Ryzen, Intel Core, thương hiệu và P/N; loại ký tự serial/MAC theo regex. Nguồn: `loc_ma.py:138-188`, `loc_ma.py:193-207`.
- Sửa ký tự OCR: map môi trường `O/D/Q->0`, `I/L->1`, `Z->2`, `S->5`, `G->6`, `B->8`; map token như `G1GABYTE->GIGABYTE`, `SAMSUN6->SAMSUNG`. Nguồn: `loc_ma.py:5-29`.
- Trích hãng/model/P/N/thông số:
  - Hãng: `DOMAIN_BRANDS_PATTERN`, `BRAND_PREFIXES`, `GPU_PARTNER_BRANDS`.
  - Model: regex GPU, Ryzen, Intel, SSD/màn hình/chuột.
  - P/N: regex P/N, PN, MODEL, M/N, MDL, FRU, DP/N, sau đó token độc lập.
  - Thông số: regex GB/TB, DDR/GDDR, Hz, NVMe, DPI.
  - Nguồn: `loc_ma.py:31-116`, `loc_ma.py:330-483`.
- `top_k=3` mặc định cho `rut_trich_keywords_kwe`; số dòng sắp ưu tiên P/N, hãng+model, model+thông số, sau đó loại bỏ trùng. Nguồn: `loc_ma.py:330-483`.

### RapidFuzz và ngưỡng

Code dùng `rapidfuzz.process.extractOne` và `fuzz.ratio`. Ngưỡng thích ứng:

- Alpha, độ dài `<10`: `92`
- Độ dài `<7`: `88`
- Độ dài `<=11`: `80`
- Độ dài còn lại: `78`

Bonus: điểm bonus 35/30/28/27/26/18, cộng `bonus*0.15`; thưởng độ dài `min(len(uv),30)*0.05`; candidate chuẩn hóa có thêm thưởng quang học `+2.0`/`-2.5`. Khóa hậu tố kiểm tra suffix GPU/CPU và dung lượng trước khi giữ candidate. Nguồn: `loc_ma.py:662-789`, `loc_ma.py:230-260`.

Trích code chính:

```python
if uv.isalpha() and len(uv) < 10:
    nguong_thich_ung = 92.0
elif len(uv) < 7:
    nguong_thich_ung = 88.0
elif len(uv) <= 11:
    nguong_thich_ung = 80.0
else:
    nguong_thich_ung = 78.0
kq_goc = process.extractOne(uv, danh_sach_ma, scorer=fuzz.ratio)
```

Nguồn: `loc_ma.py:690-768`.

Không phát hiện KeyBERT, SpaCy hoặc YAKE trong code; không phát hiện commit/README comment giải thích tên công nghệ này. Lý do chọn Regex + RapidFuzz nếu ghi: README mô tả pipeline là `Domain-aware KWE + Regex + RapidFuzz`, nhưng không ghi lý do chọn thay KeyBERT/SpaCy/YAKE. Nguồn: `README.md:1-8`, `loc_ma.py:1-3`.

Ví dụ thật trong test:

- Chuỗi `CHINA 2024 NE5S5P` nằm trong danh sách phải trả `None`. Nguồn: `tests/test_pipeline.py:90-122`.
- Chuỗi `ASUSGEFORCERTX408016GB` có test KWE mong đợi chứa `ASUS RTX 4080 16GB`. Nguồn: `tests/test_pipeline.py:171-176`.
- Không thể chạy trực tiếp vì thiếu Python; kết quả thực `KHÔNG TÌM THẤY – cần lệnh chạy được`.

## 5. Kho dữ liệu (`kho.json`)

Đo bằng Node trên JSON hiện tại:

- Bản ghi chính: **54**
- Alias: **136**
- Tổng chính + alias trong bảng tra cứu: **190** trước khi loại trùng
- Loại: CPU 8; GPU 12; RAM 9; SSD 8; HDD 1; MONITOR 8; MOUSE 8.
- Alias trùng: không tìm thấy.
- Trường rỗng: không tìm thấy.
- Bản ghi thiếu trường: không tìm thấy trong 54 bản ghi theo 7 trường yêu cầu.
- Mã chính khác `ma_linh_kien`: không tìm thấy.

Nguồn chương trình nạp: `kho_du_lieu.py:20-58`; test schema/dupe: `tests/test_pipeline.py:44-68`.

Hãng trong kho:

`INTEL, AMD, ASUS, MSI, GIGABYTE, PNY, NVIDIA, ASROCK, SAMSUNG, SK HYNIX, KINGSTON, CORSAIR, WD, SEAGATE, LG, DELL, LOGITECH, RAZER`.

### 5 bản ghi đa dạng

| Mã | Loại | Hãng | Tên gọi |
|---|---|---|---|
| `I5-12400F` | CPU | INTEL | Vi xử lý CPU Intel Core i5-12400F |
| `DUAL-RTX3060-O12G-V2` | GPU | ASUS | Card đồ họa ASUS Dual GeForce RTX 3060 V2 OC 12GB |
| `KF432C16BB/8` | RAM | KINGSTON | RAM PC Kingston FURY Beast 8GB DDR4 3200MHz |
| `MZ-V8P1T0` | SSD | SAMSUNG | Ổ cứng SSD Samsung 980 PRO 1TB NVMe PCIe 4.0 |
| `27GP850-B` | MONITOR | LG | Màn hình Gaming LG UltraGear 27GP850-B 27 inch 2K Nano IPS |
| `RZ01-03210100-R3M1` | MOUSE | RAZER | Chuột Gaming Razer Viper Mini |

Nguồn: `kho.json:2-17`, `kho.json:129-145`, `kho.json:309-327`, `kho.json:380-396`, `kho.json:517-533`, `kho.json:654-670`.

Kiểm tra 181/181: **KHÔNG TÌM THẤY – cần chạy/test bổ sung**. Test hiện tại tên `test_all_keys_and_aliases_self_match` duyệt `_DANH_SACH_MA_CACHE`, gồm 54 mã chính + 136 alias = 190 mục hợp lệ của dữ liệu hiện tại. Nó không khớp con số 181/181 trong yêu cầu kiểm định. Dựng `181/181` không có nguồn nên không ghi là đã đạt. Lệnh Python không chạy được. Nguồn test: `tests/test_pipeline.py:78-87`.

## 6. Tra cứu web dự phòng

- Google Custom Search: gọi khi có `GOOGLE_API_KEY` và `GOOGLE_CX`, endpoint `https://www.googleapis.com/customsearch/v1`, timeout 4 giây.
- DDGS: khai báo ưu tiên `ddgs`, fallback import `duckduckgo_search`; nguồn DDGS: duckduckgo, brave, yahoo, mojeek nếu API `DDGS` v2; timeout mỗi backend 6 giây và tổng batch 7 giây.
- Khi fallback web được kích hoạt: chỉ khi `thong_tin_kho is None` trong `/predict`.
- Offline/không có key: Google bỏ qua; DDGS có thể không có kết quả/không cài package; code vẫn tạo URL Google nếu có query.
- Thông tin web có timeout tổng `THOI_GIAN_CHO=12` giây bao quanh `tim_kiem_web_tu_dong`.
- Biến môi trường: chỉ tên `GOOGLE_API_KEY`, `GOOGLE_CX`.

Nguồn: `tim_kiem_google.py:38-49`, `tim_kiem_google.py:79-123`, `thong_tin_web.py:8-14`, `thong_tin_web.py:122-170`, `server.py:230-235`, `README.md:39-43`.

## 7. Backend và Frontend

Endpoints:

| Method | Path | Tham số | Kết quả/lỗi |
|---|---|---|---|
| GET | `/` | — | HTML; 404 nếu thiếu index |
| GET | `/health` | — | `{"status":"ok"}` |
| GET | `/manifest.json` | — | manifest; 404 nếu thiếu |
| GET | `/sw.js` | — | service worker; 404 nếu thiếu |
| GET | `/static/...` | — | file static |
| GET | `/stats` | — | thống kê in-memory |
| POST | `/predict` | `file` multipart | JSON; 400, 413, 503, 500 theo nhánh |

Nguồn: `server.py:137-169`, `server.py:170-300`.

Validate:

- Định dạng: content type phải ảnh hoặc octet-stream; Pillow format cho phép JPEG/PNG/WEBP.
- Giá trị mặc định thực tế của `MAX_IMAGE_SIZE_MB`: **8 MB** trong `server.py`. Hàm `_lay_gioi_han_mb()` đọc biến môi trường, nếu không đặt hoặc không parse được số thì trả fallback 8; dòng 32. Khối server tính `MAX_IMAGE_BYTES = ...` tại dòng 38.
- Giá trị trong `.env.example`: **10 MB** tại dòng 8. Đây là giá trị mẫu; code chỉ dùng 10MB nếu biến môi trường được nạp thành công từ `.env`, không tự đọc mặc định 10 khi biến không tồn tại. Nguồn: `server.py:29-38`, `.env.example:8`.
- Tối đa 25MP.
- Ảnh trống trả 400; định dạng sai trả 400; độ phân giải/dung lượng quá lớn trả 413.
- `_OCR_SEMAPHORE=asyncio.Semaphore(1)` giới hạn một tác vụ OCR.
- `run_in_threadpool(doc_chu, image_bytes)` gọi OCR không block event loop.
- CORS `_lay_allowed_origins`, mặc định `*`, cho phép GET/POST/OPTIONS và header `*`.

Nguồn: `server.py:25-45`, `server.py:92-105`, `server.py:105-169`, `server.py:170-300`, `.env.example:1-11`.

Giao diện có khối OCR thô, KWE, mã linh kiện, thông số, công dụng, link/nguồn web và lỗi/toast. Nút chụp/chọn ảnh, `capture="environment"`; 6 mẫu `gpu/cpu/ram/ssd/monitor/mouse`; Tailwind CDN và Lucide pinned `0.468.0`; timeout client 60 giây; xử lý 502/504 và JSON không hợp lệ. Nguồn: `static/index.html:15-19`, `static/index.html:203-259`, `static/index.html:844-912`, `static/index.html:1020-1120`.

## 8. Bảo mật và xử lý lỗi

Secret:

- `.env` bị ignore; `.env.example` chứa tên biến nhưng giá trị tìm kiếm/runtime trống.
- Render cần cài key bằng Environment Variables, không ghi giá trị trong repository.
- Git history quét: **KHÔNG TÌM THẤY giá trị key/token/mật khẩu thật**; chỉ tên biến `GOOGLE_API_KEY`, `GOOGLE_CX` xuất hiện trong code/README/env mẫu.
- Lệnh quét hiện chỉ dựa trên workspace; không in giá trị secret, quy tắc chỉ ghi tên file: `.env.example`, `server.py`, `tim_kiem_google.py`, `README.md`.

Nguồn: `.gitignore:1-6`, `.env.example:1-11`, `README.md:39-43`, `tim_kiem_google.py:9-10`, `tim_kiem_google.py:81-97`.

| Tình huống | Cách code xử lý | File |
|---|---|---|
| Ảnh quá dung lượng | 413 + thông báo, đọc theo chunk 1MB | `server.py:105-117`, `server.py:170-190` |
| Ảnh hỏng/rỗng | 400, kiểm tra Pillow/header/dimensions | `server.py:121-145`, `server.py:192-220` |
| Định dạng khác JPEG/PNG/WEBP | 400 | `server.py:121-145` |
| OCR không ra chữ | JSON `thanh_cong=false`, thông báo thử ảnh rõ/sáng | `server.py:178-206` |
| Không khớp mã | Tra web, tạo query/Google URL; nếu không có mã trả thông báo kho | `server.py:230-278` |
| Mất mạng/timeout web | Bắt exception, trả `du_lieu_web=None`, vẫn tạo Google URL | `server.py:230-235`, `tim_kiem_google.py:79-123` |
| OCR engine lỗi nạp | `EnvironmentError`, HTTP 503; `_lay_ocr_engine` trả `None` | `doc_anh.py:12-32`, `server.py:292-297` |
| Mã lỗi hệ thống | HTTP 500 fallback | `server.py:298-300` |

Code tiêu biểu:

```python
if not image_bytes:
    return JSONResponse(status_code=400, ...)
```

Nguồn: `server.py:192-195`.

```python
if w <= 0 or h <= 0:
    return False, "Kích thước ảnh không hợp lệ."
if w * h > MAX_IMAGE_PIXELS:
    return False, ...
```

Nguồn: `server.py:121-136`.

```python
async with _OCR_SEMAPHORE:
    chu_ocr_raw = await run_in_threadpool(doc_chu, image_bytes)
```

Nguồn: `server.py:216-218`.

```python
except EnvironmentError as exc:
    return JSONResponse(status_code=503, ...)
```

Nguồn: `server.py:292-297`.

```python
except HetGio:
    print("Hết 7 giây, dùng các kết quả đã có.")
```

Nguồn: `tim_kiem_google.py:114-123`.

## 9. Triển khai (Render)

- Environment: Python 3 native, không Dockerfile. README nêu gói Free 512MB RAM.
- Python khuyến nghị: `3.11.9`.
- Build: `pip install -r requirements.txt`
- Start: `uvicorn server:app --host 0.0.0.0 --port $PORT`
- Config file: không tìm thấy `render.yaml` hoặc `Procfile`; chỉ README ghi lệnh triển khai. `Dockerfile`: KHÔNG TÌM THẤY.
- Biến môi trường: `PYTHON_VERSION`, `PORT`, `UVICORN_RELOAD`, `ALLOWED_ORIGINS`, `MAX_IMAGE_SIZE_MB`, `GOOGLE_API_KEY`, `GOOGLE_CX`.
- Không ghi secret trong `.env.example`, chỉ tên biến.
- Cold start/ngủ gói free: README chỉ ghi gói Free 512MB; không ghi riêng cơ chế cold start/ngủ sleep. **KHÔNG TÌM THẤY – cần tài liệu/bảng điều khiển Render bổ sung**.

Nguồn: `README.md:25-52`, `.env.example:1-11`.

### Chạy local Windows

Theo README:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe -m uvicorn server:app --reload
```

Mở `http://localhost:8000`; camera điện thoại cần HTTPS/tunnel. Nguồn: `README.md:12-24`.

## 10. Kiểm thử và số liệu

- Thư mục `tests/` có tồn tại; file: `tests/test_pipeline.py`.
- Không tồn tại `test_he_thong.py` trong workspace. Ghi `.gitignore` không liệt kê tên test đó, và glob repo không tìm thấy file.
- Chạy lệnh yêu cầu bằng môi trường ảo: `.venv\Scripts\python.exe -m unittest discover -s tests -v` (tương đương `python -m unittest discover -s tests -v` sau khi kích hoạt `.venv`). Kết quả: **12 test, pass 12, fail 0, chạy trong 3.238 giây**.
- Bảng tên từng test:

| Tên test đầy đủ | Kết quả |
|---|---|
| `test_pipeline.TestDocAnhVaServer.test_ocr_reading_order_sort` | OK |
| `test_pipeline.TestDocAnhVaServer.test_server_endpoints_and_validation` | OK |
| `test_pipeline.TestDocAnhVaServer.test_timeout_budget_aligned` | OK |
| `test_pipeline.TestDocAnhVaServer.test_transparent_png_exif_orientation_preserved` | OK |
| `test_pipeline.TestKhoDuLieu.test_all_keys_and_aliases_self_match` | OK |
| `test_pipeline.TestKhoDuLieu.test_no_ambiguous_multi_brand_gpu_aliases_or_wrong_aliases` | OK |
| `test_pipeline.TestKhoDuLieu.test_schema_and_no_duplicate_aliases` | OK |
| `test_pipeline.TestLocMaVaKWE.test_cpu_suffix_and_capacity_strict_distinction` | OK |
| `test_pipeline.TestLocMaVaKWE.test_display_model_fallback_for_unmatched_gpu_ocr` | OK |
| `test_pipeline.TestLocMaVaKWE.test_kwe_glued_ocr_and_pn_priority` | OK |
| `test_pipeline.TestLocMaVaKWE.test_positive_matching_and_ocr_degluing` | OK |
| `test_pipeline.TestLocMaVaKWE.test_rtx_4060_ti_khong_nham_voi_rtx_4060` | OK |

- Tổng số test chính xác: **12 test; 12 OK; 0 FAIL**.
- Mục đích: schema/alias, test L1/L2/L3, OCR dính chữ, đọc EXIF PNG trong suốt, thứ tự OCR, timeout budget và endpoint validation.
- Cảnh báo không làm test fail: `StarletteDeprecationWarning` về `httpx`/FastAPI TestClient và `DecompressionBombWarning` ở ảnh test 30 MP. Kết quả cuối vẫn OK.
- Ảnh mẫu/test trong workspace: không tìm thấy file `.jpg/.jpeg/.png/.webp/.bmp/.tif/.tiff` ngoài 2 icon PWA. Không có ảnh linh kiện test. Nguồn: glob workspace.
- Sản phẩm `report_tools/` đã tạo:
  - `report_tools/benchmark.py`
  - `report_tools/labels.csv` 3 dòng mẫu:
    - `gpu_sample.png`, mong đợi `GV-N4060EAGLE OC-8GD`, GPU
    - `cpu_sample.png`, mong đợi `I5-12400F`, CPU
    - `ssd_sample.png`, mong đợi `MZ-V8P1T0`, SSD
  - Script ghi `report_tools/results.csv`.
- Benchmark đã chạy bằng `.venv\Scripts\python.exe report_tools/benchmark.py`, nhưng thư mục `report_tools/images/` không tồn tại. Kết quả: `results.csv` chỉ có header; không tính tỉ lệ hoặc thời gian. Không tự điền kết quả.
- Nếu workspace đã có ảnh: không có ảnh thẻ linh kiện; không chạy benchmark có kết quả thực.

Nguồn test: `tests/test_pipeline.py:43-224`.

## 11. XÁC MINH LẠI BÁO CÁO KIỂM ĐỊNH (07/12/2026)

### L1 — Hậu tố CPU/dung lượng

**Trạng thái: ĐÃ SỬA**

Test `test_cpu_suffix_and_capacity_strict_distinction` đã chạy và pass. Năm chuỗi liên quan trong test đều mong đợi `None`, gồm I5-12400, Ryzen 5 5600X, Ryzen 7 7800X, Samsung 980 PRO 2TB và Kingston Fury 32GB.

Mã/commit liên quan: `23884c1?` Fix đầu PNG là OCR, không phù hợp; commit `af41db269` thêm RTX 4060 Ti; `3a68f847` sửa exact OCR model recognition; test nằm `tests/test_pipeline.py:90-122`.

### L2 — OCR dính chữ

**Trạng thái: ĐÃ SỬA**

Test `test_kwe_glued_ocr_and_pn_priority` đã chạy và pass; chuỗi `ASUSGEFORCERTX408016GB` mong đợi chứa `ASUS RTX 4080 16GB`.

Nguồn: `loc_ma.py:138-188`, `loc_ma.py:330-483`, `tests/test_pipeline.py:171-176`, commit `3a68f8473a440`.

### L3 — Alias chip chung và alias sai

**Trạng thái: ĐÃ SỬA**

Test `test_no_ambiguous_multi_brand_gpu_aliases_or_wrong_aliases` và `test_cpu_suffix_and_capacity_strict_distinction` đã pass: `RTX 3060`, `RTX 4060`, `CMK8GX4M1E3200C16`, `SUV500` và `ASUS DUAL GEFORCE RTX 4060 8GB` đều không được test coi là alias chung/sai.

Nguồn: `tests/test_pipeline.py:70-76`, `tests/test_pipeline.py:90-122`, `kho_du_lieu.py:20-58`.

### L4 — Giao diện

**Trạng thái: ĐÃ SỬA**

- `#spec-detail` hiện có class `text-xs font-semibold text-heading mt-1 block whitespace-pre-line break-words leading-relaxed`, không còn `truncate`. Nguồn: `static/index.html:409`.
- Dòng ưu tiên hiện là `databaseItem.ma_linh_kien || data.ma_linh_kien || ...`, đúng database trước API. Nguồn: `static/index.html:878`.

### L5 — EXIF trong `_ghep_nen_neu_trong_suot`

**Trạng thái: ĐÃ SỬA**

Hàm gọi `ImageOps.exif_transpose(img)` trước `convert("RGBA")`. Nguồn: `doc_anh.py:42-73`; test PNG trong suốt/EXIF tại `tests/test_pipeline.py:189-206`.

### L6 — Manifest và SAMPLES

**Trạng thái: ĐÃ SỬA**

- `static/manifest.json` tồn tại.
- Có 6 mẫu `gpu/cpu/ram/ssd/monitor/mouse` tại `static/index.html:1020-1112`.
- 6 model demo khớp kho (kiểm tra static): GPU `GV-N4060EAGLE OC-8GD`; CPU `I5-12400F`; RAM `KF432C16BB1/16`; SSD `MZ-V8P1T0`; Monitor `27GP850-B`; Mouse `910-005882`. RAM/mouse kèm model cần đối chiếu repo kho; không chạy browser.

### Đối chiếu SAMPLES với kho

| SAMPLES | Mã | Mã chính trong kho | Alias trong kho | Kết quả |
|---|---|---|---|---|
| RAM | `KF432C16BB1/16` | Có: dòng 322 là khóa `"KF432C16BB1/16"` và `ma_linh_kien` | Không cần alias, vì là mã chính | **ĐÚNG** |
| Chuột | `910-005882` | Có: dòng 605 là khóa `"910-005882"` và `ma_linh_kien` | Không cần alias, vì là mã chính | **ĐÚNG** |

Nguồn SAMPLES: `static/index.html:1055-1059`, `static/index.html:1097-1101`.
Nguồn kho: `kho.json:321-327`, `kho.json:604-610`.

Nguồn: `static/manifest.json:1-20`, `static/index.html:1020-1112`, `kho.json:309-327`, `kho.json:380-396`, `kho.json:517-533`, `kho.json:654-670`.

### R1 — Timeout lệch 6/10s vs 12s

**Trạng thái: ĐÃ SỬA**

`GOOGLE_API_TIMEOUT=4`, `DDGS_TOTAL_TIMEOUT=7`, tổng 11 giây <= `THOI_GIAN_CHO=12`; backend web pool timeout 12 giây. Test `test_timeout_budget_aligned`. Nguồn: `tim_kiem_google.py:53-55`, `thong_tin_web.py:8-14`, `tests/test_pipeline.py:218-222`.

### R2 — `duckduckgo-search` vs `ddgs`

**Trạng thái: ĐÃ SỬA**

`requirements.txt` khai báo `ddgs`; code thử import `ddgs` trước, rồi fallback `duckduckgo_search` để tương thích. Nguồn: `requirements.txt:10`, `tim_kiem_google.py:38-49`.

### R3 — `res.json()` khi 502/504

**Trạng thái: ĐÃ SỬA**

Frontend kiểm tra content-type và trả riêng cho 502/504 trước `await res.json()`; nếu JSON không hợp lệ vẫn có nhánh HTTP. Nguồn: `static/index.html:853-866`.

### R4 — Lucide `@latest`

**Trạng thái: ĐÃ SỬA**

Lucide được pin `lucide@0.468.0`, không phải `@latest`. Nguồn: `static/index.html:19`.

### R5 — `_OCR_AVAILABLE` khóa vĩnh viễn

**Trạng thái: ĐÃ SỬA**

Không tồn tại `_OCR_AVAILABLE`; engine là `_OCR_ENGINE` lazy singleton và lock, nạp lại/constructor fallback. Tuy nhiên đây không thay đổi khả năng OCR nếu engine không có package. Nguồn: `doc_anh.py:12-32`.

### R6 — CORS `allow_origins=["*"]`

**Trạng thái: CHƯA SỬA**

Code vẫn cho `["*"]` mặc định nhưng hỗ trợ cấu hình `ALLOWED_ORIGINS`. Khi không đặt biến, CORS vẫn wildcard. Nguồn: `server.py:50-54`, `server.py:88-94`, `README.md:35-38`.

### Bảng tóm tắt

| Mã | Mô tả | Trạng thái hôm nay |
|---|---|---|
| L1 | Hậu tố CPU/dung lượng | ĐÃ SỬA |
| L2 | OCR dính chuỗi | ĐÃ SỬA |
| L3 | Alias sai/chung | ĐÃ SỬA |
| L4 | Giao diện/spec/model | ĐÃ SỬA |
| L5 | EXIF PNG trong suốt | ĐÃ SỬA |
| L6 | Manifest/SAMPLES | ĐÃ SỬA |
| R1 | Timeout | ĐÃ SỬA |
| R2 | Package ddgs | ĐÃ SỬA |
| R3 | res.json 502/504 | ĐÃ SỬA |
| R4 | Lucide pin | ĐÃ SỬA |
| R5 | OCR lock | ĐÃ SỬA |
| R6 | CORS wildcard mặc định | CHƯA SỬA |

### Test tương ứng từng mục L1–L6 và R1–R6

| Mã | Test hiện có | File:dòng | Đánh giá tương ứng |
|---|---|---|---|
| L1 | `test_cpu_suffix_and_capacity_strict_distinction` | `tests/test_pipeline.py:90-122` | Có kiểm tra trực tiếp hậu tố CPU và dung lượng, gồm Samsung 2TB/Kingston 32GB |
| L2 | `test_kwe_glued_ocr_and_pn_priority` | `tests/test_pipeline.py:171-186` | Có kiểm tra chuỗi dính `ASUSGEFORCERTX408016GB` |
| L3 | `test_no_ambiguous_multi_brand_gpu_aliases_or_wrong_aliases` | `tests/test_pipeline.py:70-76` | Có kiểm tra RTX 3060/4060, CMK8GX4M1E3200C16, SUV500 và mã 980/990 |
| L3 | `test_cpu_suffix_and_capacity_strict_distinction` | `tests/test_pipeline.py:90-122` | Có kiểm tra `ASUS DUAL GEFORCE RTX 4060 8GB` phải `None` |
| L4 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test assert class `truncate` hoặc ưu tiên `databaseItem.ma_linh_kien`; kết luận dựa file static |
| L5 | `test_transparent_png_exif_orientation_preserved` | `tests/test_pipeline.py:189-206` | Có kiểm tra PNG trong suốt và EXIF=6, pass |
| L6 | `test_server_endpoints_and_validation` | `tests/test_pipeline.py:224-278` | Có kiểm tra manifest/icon/service worker qua HTTP; không có test 6 phần tử SAMPLES đối chiếu kho |
| R1 | `test_timeout_budget_aligned` | `tests/test_pipeline.py:218-222` | Có kiểm tra tổng timeout Google+DDGS <= timeout tầng web |
| R2 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test import fallback `ddgs`/`duckduckgo_search` hay requirements |
| R3 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test trình duyệt cho 502/504 và `res.json()` |
| R4 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test Lucide không dùng `@latest` |
| R5 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test singleton `_OCR_ENGINE`/khóa vĩnh viễn |
| R6 | KHÔNG TÌM THẤY test tương ứng trực tiếp | — | Không có test CORS wildcard/default origin |

### Commit sau 07/12/2026 liên quan

- `af41db2694ae4d599a3229bf01a8faece5fa00a4` — giảm RAM OCR, thu nhỏ ảnh trước gửi, thêm RTX 4060 Ti.
- `7db95206c541047fd4896a95112d053768f576c0` — cập nhật app/PWA/icon/manifest.
- `1240269c8d231077ddfceda2829301ceed3a384b` — commit `RÀ SOÁT`, sửa `static/index.html`.
- `321090108263e5e23aee9cb2cf3884519811b315` — merge frontend conflict.
- `4e3ed2d2cfa5cf4aae152e1040d005f361a3c7a9` — APP-FIXED, README/static.
- `33f18387d0236b9c541f4086f7c113ceef07c562` — thay đổi loc_ma/server/test.
- `3a68f847a440ee7101c0af0d447109c28ad9d1d7` — Fix exact OCR model recognition.

Nguồn: `git log --since=2026-12-07`.

## 12. Quản lý dự án (git)

- Số commit HEAD: 25.
- Branch hiện tại: `main`.
- Branch remote: `main`, `bug-fix`, `bug-fix-2`.
- Commit đầu: `a642a12e4...` của `mdtb12334`, `2026-12-04 15:45:18 +0700`, thông điệp `Project 2`.
- Commit cuối: `3a68f847a440ee7101c0af0d447109c28ad9d1d7`, `Skylary`, `2026-12-09 16:02:09 +0700`.
- Có merge/PR: 6 merge commit; có PR merge `4d80a46fa3...` “Merge pull request #2”.

Tác giả theo git (gộp cùng tên):

| Tác giả | Số commit |
|---|---|
| Skylary | 10 |
| Dao Nguyen Anh Khoa | 6 tổng cả merge/alias |
| Hufing08 | 3 |
| ToanLor-0110 | 3 |
| mdtb12334 | 3 |

Nguồn: `git shortlog -sne --all`, `git log --reverse`, `git log --merges`.

## Cập nhật trạng thái và benchmark (14/12/2026)

Cập nhật này bổ sung kết quả sau phần khảo sát lịch sử ở trên; các mô tả cũ về việc chưa có ảnh mẫu và chưa chạy được benchmark không còn là trạng thái mới nhất.

- Workspace đang làm việc: `C:\Users\ADMIN\OneDrive\Documents\GitHub\pc-hardware-scanner`, nhánh `add-ocr-kwe-benchmark-tools`, HEAD `9524d1a`.
- Bộ ảnh đã thu thập trong `report_tools/dataset/` được giữ nguyên nhưng không dùng để công bố metric: kiểm tra trực quan cho thấy một số ảnh lệch loại/nội dung so với manifest (ví dụ biểu đồ RTX thay ảnh nhãn GPU, bài báo thay ảnh SSD, tài liệu môi trường thay nhãn màn hình).
- Tạo bộ benchmark tổng hợp có thể tái lập bằng `report_tools/create_synthetic_dataset.py`: 24 ảnh (4 mỗi loại CPU/GPU/RAM/SSD/MONITOR/MOUSE), ground truth đầy đủ và mã sản phẩm được kiểm tra với `kho.json`. Checker báo 24/24 ảnh đọc được, không thiếu nhãn, không ảnh lỗi và RapidOCR chạy đủ 24 ảnh.
- RapidOCR trên bộ tổng hợp: CER trung bình **0.0443**; đọc chính xác mã **21/24 (87.50%)**; partial match ≥90% **21/24 (87.50%)**; thời gian trung bình **1.5539 giây/ảnh**.
- Pipeline ứng dụng: **24/24 mã khớp**, 0 nhận sai, 0 bỏ sót trên bộ tổng hợp.
- KWE F1 trung bình: spaCy rule-based **0.5347** trên văn bản chuẩn, **0.5181** trên OCR; KWE ứng dụng **0.3139** ở cả hai kịch bản; YAKE **0.0000** và **0.0278**. Đây là kết quả thực đo, không điều chỉnh nhãn để làm đẹp điểm.
- Các metric trên chỉ mô tả nhãn tổng hợp, không đại diện cho hiệu năng với ảnh linh kiện chụp thật. Đánh giá ảnh thật vẫn cần thay/duyệt bộ ảnh không phù hợp và gán nhãn thủ công. KeyBERT, PaddleOCR, Tesseract và các dịch vụ cloud bị bỏ qua do thiếu package, cấu hình hoặc API credentials.
- Kiểm thử hiện tại: **13/13 unittest PASS**, gồm test mới xác nhận 24 mẫu tạo ra có ảnh đọc được, mã nằm trong kho, đúng loại và được pipeline nhận diện; test `/health` trả HTTP 200.
- Pull Request đã tồn tại: `mdtb12334/pc-hardware-scanner#3`, đang mở từ nhánh này vào `main`. Chưa có review; giao diện GitHub khả dụng trong phiên chỉ đọc nên chưa thể yêu cầu review hoặc cập nhật PR từ đây.

Lệnh tái lập: `python report_tools\create_synthetic_dataset.py`, sau đó đặt `$env:REPORT_DATASET_DIR = "report_tools\dataset_verified"` trong PowerShell và chạy các script ở `report_tools/README.md`.

### Dòng thêm/xóa và 5 file thay đổi nhiều nhất

Kết quả chạy `git log --no-merges --author=<tên/email> --numstat`, gộp các alias email của cùng một người:

| Tác giả/alias | Commit (cả merge, toàn repo) | Commit no-merge | Dòng thêm (`main`) | Dòng xóa (`main`) | 5 file thay đổi nhiều nhất trên `main` (theo tổng add+delete) |
|---|---:|---:|---:|---:|---|
| Skylary — `lamthienbaotrunghocthuchanh@gmail.com` | 16 (10 trên `main`) | 14 (8 trên `main`) | 2132 | 1202 | `static/index.html` 3195; `loc_ma.py` 57; `static/manifest.json` 32; `server.py` 22; `tests/test_pipeline.py` 15 |
| Dao Nguyen Anh Khoa — `dnak2607@clc.fitus.edu.vn` + `dnakhoa2607@clc.fitus.edu.vn` | 6 | 5 | 2638 | 2265 | `static/index.html` 2337; `kho.json` 1344; `tests/test_pipeline.py` 548; `doc_anh.py` 436; `thong_tin_web.py` 187 |
| Hufing08 — `vednguyenviethun@gmail.com` | 3 | 2 | 412 | 50 | `server.py` 266; `doc_anh.py` 64; `README.md` 64; `static/manifest.json` 39; `static/sw.js` 14 |
| ToanLor-0110 — `phangiatoan2000@gmail.com` | 3 | 2 | 978 | 222 | `loc_ma.py` 496; `tests/test_pipeline.py` 273; `static/index.html` 184; `doc_anh.py` 77; `server.py` 38 |
| mdtb12334 — `mdtb12334@gmail.com` | 3 | 2 | 1769 | 79 | `kho.json` 660; `loc_ma.py` 467; `static/index.html` 285; `tim_kiem_google.py` 114; `doc_anh.py` 88 |

Lưu ý: số commit là của nhánh hiện tại; số trong ngoặc là của `main`. Các số dòng/file được tính trên `main` bằng `git log --no-merges --author=<tên/email> --numstat`; số dòng được cộng trên từng lần xuất hiện file trong commit, file nhị phân có thể không cung cấp numstat text đầy đủ.

### Ngày commit và kế hoạch thực tế

Chạy `git log --date=short --pretty=format:'%ad|%h|%an|%s'` và đếm tất cả commit hiện tại, không loại merge:

| Ngày | Số commit |
|---|---:|
| 2026-12-04 | 1 |
| 2026-12-07 | 13 |
| 2026-12-08 | 9 |
| 2026-12-09 | 2 |

- Ngày commit đầu: **2026-12-04** — `a642a12e4f23330093ea3a9bb10f844539067103`, tác giả `mdtb12334`, thông điệp `Project 2`.
- Ngày commit cuối: **2026-12-09** — commit cuối `3a68f847a440ee7101c0af0d447109c28ad9d1d7`, tác giả `Skylary`, thông điệp `Fix exact OCR model recognition`.
- Tổng commit HEAD: **25**.

### File sửa nhiều nhất theo tác giả

KHÔNG TÌM THẤY thống kê ghép tự động đầy đủ bằng `git shortlog + git log --stat` cho từng tác giả trong bản phân tích này. Có thể trích file theo commit gần ngày 07/12:

- Dao Nguyen Anh Khoa: `doc_anh.py`, `kho.json`, `static/index.html`, `tests/test_pipeline.py`, `tim_kiem_google.py`.
- Hufing08: `server.py`, `README.md`, `static/manifest.json`, `static/sw.js`.
- Skylary: `static/index.html`, `loc_ma.py`, `server.py`, `kho_du_lieu.py`, `manifest`.
- ToanLor-0110: `loc_ma.py`, `doc_anh.py`, `server.py`, `.env`, README/test.
- mdtb12334: các commit upload/merge, chưa đủ chi tiết file từ log stat hiện tại.

Nguồn: `git log --stat --no-merges --since=2026-12-07`.

### Đối chiếu phân công

- Người 1 `doc_anh.py`: git có commit trực tiếp của Dao Nguyen Anh Khoa (`c9a6b94`, `23884c1`) và `af41db269`; không khớp tên thiết kế nhưng có tác giả code rõ.
- Người 2 `loc_ma.py`: Skylary/ToanLor/Dao đều có commit; không có một người duy nhất.
- Người 3 `kho_du_lieu.py/kho.json`: Dao và Skylary/mdtb12334 có thay đổi; chênh so với phân công.
- Người 4 `static/index.html`: Skylary có nhiều commit giao diện.
- Người 5 `server.py`: Hufing08 và Dao/Skylary có thay đổi.

Chỗ lệch là **phân công thiết kế 1 người/module không hoàn toàn khớp git log**, cần bảng phân công chi tiết nhóm để đối chiếu chính xác.

### Fix/bug/hotfix/revert

- `23884c1` PNG trong suốt/EXIF → thêm `ImageOps.exif_transpose`, nền tương phản.
- `9c0e622` thông tin web/terminal → tìm thông tin nhiều nguồn và log lỗi terminal.
- `30462720` bug-fix-1 → cập nhật OCR, loc_ma, README, requirements, server, manifest/test.
- `305917d` PWA/stats → thêm giới hạn upload, cache lookup và `/stats`.
- `af41db269` RAM OCR → resize ảnh trước gửi, giảm RAM, thêm RTX 4060 Ti.
- `33f18387` exact OCR → sửa loc_ma/server/test.
- `3a68f847` exact OCR model recognition → sửa kho/loc_ma/server/test.

## 13. Hạn chế và hướng phát triển

Hạn chế thực có trong code:

- OCR chủ yếu xử lý chữ Latin/label PC; README không có xác nhận tiếng Việt.
- Kho hiện 54 bản ghi chính, linh kiện ngoài kho cần fallback.
- Ảnh nghiêng/mờ/chất lượng kém: không có cơ chế đo góc nghiêng hoặc nhắc chụp lại khác ngoài tiền xử lý; OCR có thể trống.
- RAM Render 512MB, code giới hạn 25MP/1024px và nạp OCR lazy/semaphore.
- Timeout client 60 giây, timeout web nhiều tầng.
- CORS mặc định wildcard.
- `TODO/FIXME`: không tìm thấy trong workspace.
- Hard-code: có danh sách `SAMPLES`, domain brands, regex, unit maps, timeout.

Hướng phát triển:

1. Mở rộng kho.json và alias theo loại CPU/GPU/RAM/SSD/HDD/màn hình/chuột.
2. Thêm test benchmark ảnh thật và CI tự động.
3. Tách module OCR/KWE/database/search thành package module rõ ràng.
4. Hoàn thiện PWA offline cache và thông báo cài đặt.
5. Đo độ nghiêng/mờ, crop vùng nhãn, hỗ trợ nhiều ngôn ngữ.

Thư viện/API bên thứ ba:

- FastAPI: https://fastapi.tiangolo.com/
- Uvicorn: https://www.uvicorn.org/
- RapidOCR: https://github.com/RapidAI/RapidOCR
- RapidFuzz: https://rapidfuzz.github.io/RapidFuzz/
- OpenCV: https://opencv.org/
- NumPy: https://numpy.org/
- Pillow: https://python-pillow.org/
- Google Custom Search JSON API: https://developers.google.com/custom-search/v1/overview
- DDGS: https://github.com/deedy5/ddgs
- Render: https://render.com/docs
- Tailwind CDN: https://tailwindcss.com/
- Lucide: https://lucide.dev/

## 14. DANH SÁCH THIẾU

- Workspace ban đầu không chứa `pc-hardware-scanner`; repo được clone từ GitHub vào thư mục `pc-hardware-scanner/`.
- Python 3.11.9 đã được cài chính thức; `.venv` và dependencies đã được tạo/cài cho repo.
- Không có ảnh linh kiện test/benchmark trong workspace.
- Không có `test_he_thong.py`.
- Không có `render.yaml`, `Procfile`, `Dockerfile`.
- Không tìm thấy CHANGELOG.
- Không tìm thấy ghi chú Azure/Google Vision/Tesseract/PaddleOCR và lý do thay đổi engine.
- Không tìm thấy thời gian OCR đo thật, cold start/benchmark Render.
- Không tìm thấy tài liệu screenshot hoặc kết quả 181/181.
- Không tìm thấy thông tin key secret thật, chỉ tên biến môi trường.

### Ảnh chụp màn hình cần tự chụp

| STT | Trang/URL | Nội dung cần chụp | Trạng thái |
|---|---|---|---|
| 1 | `/` | Giao diện trống | CHƯA CÓ |
| 2 | `/` | Sau khi chọn ảnh | CHƯA CÓ |
| 3 | `/` | Overlay đang xử lý | CHƯA CÓ |
| 4 | `/` | Kết quả khớp kho có thông số | CHƯA CÓ |
| 5 | `/` | Không có kho, có link tra web | CHƯA CÓ |
| 6 | `/predict`/giao diện | Lỗi ảnh hỏng hoặc không đọc được chữ | CHƯA CÓ |
| 7 | `/` trên điện thoại | Giao diện responsive/camera | CHƯA CÓ |
| 8 | Terminal Windows | Test/benchmark pass-fail/CSV | CHƯA CÓ |
| 9 | Render Dashboard | Deploy/log với secret đã ẩn | CHƯA CÓ |
