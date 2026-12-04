Hướng dẫn chạy hệ thống Nhận diện Linh kiện AI dùng **RapidOCR** kết hợp **Domain-aware KWE + Regex + RapidFuzz** cho 6 nhóm linh kiện PC/Laptop và mở Google Search:

### Bước 1: Cài đặt thư viện và khởi động máy chủ
```bash
pip install -r requirements.txt
python server.py
```

### Bước 2: Mở giao diện
Truy cập `http://localhost:8000` trên máy tính hoặc dùng tunnel HTTPS (`npx cloudflared tunnel --url http://localhost:8000` / `ngrok http 8000`) nếu test camera trên điện thoại.