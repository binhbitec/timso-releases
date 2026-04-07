# 📱 PhoneCrawl

Ứng dụng thu thập & kiểm tra số điện thoại từ nhiều nhà mạng: **Vinaphone**, **Mobifone**, **Simthanglong**.

![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.0+-green?logo=flask&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-4.0+-orange?logo=selenium&logoColor=white)
![macOS](https://img.shields.io/badge/macOS-Compatible-lightgrey?logo=apple&logoColor=white)

---

## ✨ Tính Năng

| Tính năng | Mô tả |
|-----------|--------|
| 🔍 **Crawl Vinaphone** | Tìm số theo pattern, đầu số, loại hình (Trả trước / Trả sau) |
| 📡 **Crawl Mobifone** | Tìm số từ chonso.mobifone.vn, duyệt tất cả trang kết quả |
| ⚡ **Crawl Simthanglong** | Crawl song song 3 luồng, tích hợp Driver Pool tái sử dụng |
| 🛑 **Dừng uyển chuyển** | Gửi tín hiệu dừng mà không kill process |
| 📄 **Upload/Download CSV** | Import pattern từ CSV, xuất kết quả với tên `phone_numbers_N.csv` |
| 📊 **Realtime progress** | Tiến độ, log, số lượng cập nhật liên tục qua polling |
| 🖥️ **Web UI** | Dark-mode, responsive, quản lý từng nguồn độc lập |
| 🍎 **macOS App** | Chạy như native app — không cần terminal |

---

## 🚀 Cài Đặt & Khởi Chạy

### Yêu cầu

- Python 3.8+
- Google Chrome (phiên bản mới nhất)

### Cài đặt

```bash
cd /Users/macbook/Downloads/PhoneCrawl

# Tạo virtual environment (nếu chưa có)
python3 -m venv venv
source venv/bin/activate

# Cài đặt dependencies
pip install -r requirements.txt
```

### Khởi chạy

**Cách 1 — Unified Server** (khuyên dùng):

```bash
python vinaphone_app.py
```

> Tất cả 3 nguồn (Vinaphone, Mobifone, Simthanglong) chạy trong **1 server duy nhất** tại `http://localhost:8080`.

**Cách 2 — Chạy qua Launcher:**

```bash
python launcher.py
```

**Cách 3 — Script khởi động:**

```bash
./start.sh       # Khởi động tất cả
./stop.sh        # Dừng tất cả
```

**Cách 4 — macOS App:**

| App | Mô tả |
|-----|-------|
| `PhoneCrawl.app` | Khởi động server và mở trình duyệt |
| `StopPhoneCrawl.app` | Dừng tất cả server |

---

## 📖 Hướng Dẫn Sử Dụng

### 🔍 Tìm Số — Vinaphone

1. Chọn **Nguồn** → `Vinaphone`
2. Thêm **Pattern** (nhập thủ công hoặc upload CSV)
3. Chọn **Đầu số** — một hoặc nhiều trong: `091` `094` `088` `081`–`085`
4. Chọn **Loại hình** — `Trả trước` / `Trả sau` / cả hai
   - Đầu số `091` chỉ hỗ trợ **Trả sau**
5. Bấm 🚀 **Bắt đầu** → theo dõi log và tiến độ realtime
6. Bấm ⏹️ **Dừng** để dừng uyển chuyển sau pattern hiện tại
7. Bấm 📥 **Tải về** → file `phone_numbers_N.csv` (N = số lượng)

### 📡 Tìm Số — Mobifone

1. Chọn **Nguồn** → `Mobifone`
2. Thêm **Pattern**
3. Bấm 🚀 **Bắt đầu** — crawler tự duyệt tất cả trang kết quả

### ⚡ Tìm Số — Simthanglong

1. Chọn **Nguồn** → `Simthanglong`
2. Thêm **Pattern**
3. Nhập **Đầu số** (text, ví dụ: `0386,0387`)
4. Bấm 🚀 **Bắt đầu** — crawler chạy song song 3 luồng

### 📋 Cú pháp Pattern

| Pattern | Ý nghĩa | Ví dụ kết quả |
|---------|----------|---------------|
| `*31` | Số **kết thúc** bằng 31 | 0912345**31** |
| `*68` | Số **kết thúc** bằng 68 | 0881234**68** |
| `888` | Số **chứa** chuỗi 888 | 0912**888**12 |
| `*99*` | Số **chứa** 99 ở giữa | 0912**99**345 |

> Nhập nhiều pattern cách nhau bằng dấu phẩy hoặc upload file CSV (một cột, mỗi dòng một pattern).

---

## 📁 Cấu Trúc Dự Án

```
PhoneCrawl/
├── vinaphone_app.py       # 🖥️  Unified Backend (Vinaphone + Mobifone + Simthanglong)
├── launcher.py            # 🚀  Launcher hợp nhất
├── check_app.py           # ✅  Server kiểm tra trạng thái số
├── check_numbers.py       # 🔎  Logic kiểm tra số (concurrent)
├── mobifone_app.py        # 📦  (legacy) Mobifone standalone
├── simthanglong.py        # 📦  (legacy) Simthanglong standalone
├── templates/
│   └── index.html         # 🌐  Giao diện web (dark-mode)
├── results/               # 💾  Kết quả crawl (CSV — tự tạo)
├── uploads/               # 📂  File upload tạm thời
├── start.sh               # ▶️   Script khởi động tất cả server
├── stop.sh                # ⏹️   Script dừng tất cả server
├── build_app.py           # 🔨  Build .app macOS bằng PyInstaller
├── PhoneCrawler.spec      # 📋  PyInstaller spec file
├── requirements.txt       # 📦  Python dependencies
├── phonecrawl.log         # 📝  Log file
├── PhoneCrawl.app/        # 🍎  App macOS (start)
└── StopPhoneCrawl.app/    # 🍎  App macOS (stop)
```

---

## 🔌 API Reference

Tất cả endpoint đều nhận/trả JSON, phân biệt nguồn qua param `source` (`vinaphone` | `mobifone` | `simthanglong`).

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| `POST` | `/api/upload?source=X` | Upload file CSV chứa danh sách pattern |
| `POST` | `/api/start` | Bắt đầu crawl |
| `POST` | `/api/stop` | Gửi tín hiệu dừng (graceful stop) |
| `GET` | `/api/status?source=X` | Lấy trạng thái + log + kết quả |
| `GET` | `/api/download?source=X` | Tải file CSV kết quả (`phone_numbers_N.csv`) |
| `GET` | `/api/clear?source=X` | Xóa kết quả và reset trạng thái |

### Payload `/api/start`

```json
{
  "source": "vinaphone",
  "patterns": ["*31", "*68", "888"],
  "prefixes": ["091", "094", "088"],
  "plan_types": ["Trả trước", "Trả sau"]
}
```

> `prefixes` và `plan_types` chỉ áp dụng cho Vinaphone.  
> Simthanglong nhận `prefixes` dạng mảng chuỗi đầu số.

### Response `/api/status`

```json
{
  "is_running": true,
  "stop_requested": false,
  "progress": 3,
  "total": 10,
  "current_pattern": "*68",
  "found_count": 142,
  "logs": ["[10:15:30] ▶ *68 / 094 / Trả trước", "..."],
  "results": ["0941234568", "..."],
  "error": null
}
```

---

## ⚙️ Dependencies

| Package | Phiên bản | Vai trò |
|---------|-----------|---------|
| `flask` | ≥ 2.0.0 | Web server & REST API |
| `flask-cors` | ≥ 3.0.0 | CORS support |
| `pandas` | ≥ 1.3.0 | Đọc/ghi CSV |
| `selenium` | ≥ 4.0.0 | Tự động hóa trình duyệt |
| `webdriver-manager` | ≥ 3.8.0 | Tự động quản lý ChromeDriver |
| `pyinstaller` | ≥ 5.0.0 | Đóng gói macOS `.app` |

---

## 🔧 Chi Tiết Kỹ Thuật

### Vinaphone Crawler
- Duyệt theo thứ tự đầu số: `091 → 094 → 088 → 081 → 082 → 083 → 084 → 085`
- Restart browser tự động mỗi 50 patterns để tránh memory leak
- Pagination: tối đa 100 trang/pattern, dừng khi stuck ≥ 3 lần liên tiếp
- ChromeDriver cache — chỉ download một lần duy nhất

### Simthanglong Crawler
- **Driver Pool**: pool 3 browser instances, tái sử dụng giữa các pattern
- **ThreadPoolExecutor**: tối đa 3 workers chạy song song
- Auto-retry 3 lần nếu URL thất bại
- Timeout trang: 20 giây; `page_load_strategy = eager`

### Graceful Stop
- Gọi `POST /api/stop` → set flag `stop_requested = True`
- Crawler kiểm tra flag sau mỗi pattern → dừng sạch sẽ
- Kết quả đã crawl được vẫn được lưu

### Dynamic CSV Filename
- Download trả về file tên `phone_numbers_{N}.csv` (N = tổng số tìm được)
- Ví dụ: `phone_numbers_1432.csv`

---

## 🛑 Dừng Ứng Dụng

| Cách | Lệnh / Hành động |
|------|-----------------|
| Terminal | `Ctrl+C` |
| Script | `./stop.sh` |
| macOS App | Mở `StopPhoneCrawl.app` |
| API | `curl -X POST http://localhost:8080/api/stop -d '{"source":"vinaphone"}'` |

---

## 📝 Ghi Chú

- Kết quả crawl lưu trong `results/` — ghi đè mỗi lần chạy mới
- Log realtime: `phonecrawl.log`  
- Mỗi nguồn có **trạng thái độc lập** — có thể monitor đồng thời
- Headless Chrome: không mở cửa sổ trình duyệt khi crawl
