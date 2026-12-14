# Kiểm tra dataset

- Ảnh trong thư mục: **24**
- Dòng nhãn trong CSV: **24**
- RapidOCR: không cần chạy: chưa có nhãn co_nhan=1

## Ảnh thiếu dòng nhãn
- Không có.

## Dòng labels.csv không có ảnh tương ứng
- Không có.

## Ảnh lỗi/không đọc được
- Không có.

## Độ phân giải
- `01_cpu_01_01.png`: 1920x1080
- `01_cpu_02_01.png`: 1920x3413
- `01_cpu_03_01.png`: 1920x1920
- `01_cpu_04_01.png`: 960x1263
- `02_gpu_01_01.png`: 1920x1047
- `02_gpu_02_01.png`: 1920x1280
- `02_gpu_03_01.png`: 1920x1818
- `02_gpu_04_01.png`: 1920x1480
- `03_ram_01_01.png`: 1920x1440
- `03_ram_02_01.png`: 1920x2302
- `03_ram_03_01.png`: 960x1358
- `03_ram_04_01.png`: 1920x467
- `04_ssd_01_01.png`: 1920x684
- `04_ssd_02_01.png`: 960x1358
- `04_ssd_03_01.png`: 1200x1600
- `04_ssd_04_01.png`: 777x1600
- `05_monitor_01_01.png`: 1280x1641
- `05_monitor_02_01.png`: 1920x927
- `05_monitor_03_01.png`: 1920x1280
- `05_monitor_04_01.png`: 960x1270
- `06_mouse_01_01.png`: 1920x1080
- `06_mouse_02_01.png`: 960x1236
- `06_mouse_03_01.png`: 2000x2000
- `06_mouse_04_01.png`: 1920x2560

## Nghi ngờ nhãn sai: co_nhan=1 nhưng RapidOCR trả 0 ký tự
- Không phát hiện trong các ảnh đã kiểm tra.

## Ảnh RapidOCR không chạy được
- Không có.

## Trường ground truth còn trống
- 01_cpu_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 01_cpu_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 01_cpu_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 01_cpu_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 02_gpu_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 02_gpu_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 02_gpu_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 02_gpu_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 03_ram_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 03_ram_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 03_ram_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 03_ram_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 04_ssd_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 04_ssd_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 04_ssd_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 04_ssd_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 05_monitor_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 05_monitor_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 05_monitor_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 05_monitor_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 06_mouse_01_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 06_mouse_02_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 06_mouse_03_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
- 06_mouse_04_01.png: loai, co_nhan, van_ban_chuan, tu_khoa_chuan, ma_dung
