#!/bin/bash

# PhoneCrawl Launcher Script
# Khởi động cả hai server: check_app.py và simthanglong.py

# Lấy đường dẫn thư mục chứa script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "============================================================"
echo "📱 PHONE CRAWLER - Starting..."
echo "============================================================"

# Dừng các tiến trình cũ nếu có
pkill -f "python check_app.py" 2>/dev/null
pkill -f "python simthanglong.py" 2>/dev/null
pkill -f "python vinaphone_app.py" 2>/dev/null
pkill -f "python mobifone_app.py" 2>/dev/null

sleep 1

# Kích hoạt virtual environment nếu có
if [ -d "venv" ]; then
    echo "🔧 Activating virtual environment..."
    source venv/bin/activate
fi

# Khởi động check_app.py (port 8083)
echo "🔄 Starting Phone Checker (port 8083)..."
python3 check_app.py &
CHECK_PID=$!

# Khởi động simthanglong.py (port 8082)
echo "🔄 Starting Simthanglong Crawler (port 8082)..."
python3 simthanglong.py &
SIM_PID=$!

# Khởi động vinaphone_app.py (port 8080)
echo "🔄 Starting Vinaphone Crawler (port 8080)..."
python3 vinaphone_app.py &
VINA_PID=$!

# Khởi động mobifone_app.py (port 8081)
echo "🔄 Starting Mobifone Crawler (port 8081)..."
python3 mobifone_app.py &
MOBI_PID=$!

sleep 2

echo ""
echo "============================================================"
echo "✅ PHONE CRAWLER - Started Successfully!"
echo "============================================================"
echo "🌐 Phone Checker:    http://localhost:8083"
echo "🌐 Simthanglong:     http://localhost:8082"
echo "🌐 Vinaphone:        http://localhost:8080"
echo "🌐 Mobifone:         http://localhost:8081"
echo "============================================================"
echo ""
echo "💡 Nhấn Ctrl+C để dừng tất cả servers"
echo ""

# Mở trình duyệt
open "http://localhost:8083"

# Chờ và xử lý tín hiệu dừng
trap "echo ''; echo '🛑 Đang dừng servers...'; kill $CHECK_PID $SIM_PID $VINA_PID $MOBI_PID 2>/dev/null; echo '✅ Đã dừng tất cả servers!'; exit 0" SIGINT SIGTERM

# Giữ script chạy
wait
