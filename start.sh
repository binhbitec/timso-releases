#!/bin/bash

# PhoneCrawl Launcher Script
# Khởi động Flask server app.py (đã tích hợp cả Crawl + Check)

# Lấy đường dẫn thư mục chứa script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "============================================================"
echo "📱 PHONE CRAWLER - Starting..."
echo "============================================================"

# Dừng tiến trình cũ nếu có
pkill -f "python app.py" 2>/dev/null
pkill -f "python3 app.py" 2>/dev/null

sleep 1

# Kích hoạt virtual environment nếu có
if [ -d "venv" ]; then
    echo "🔧 Activating virtual environment..."
    source venv/bin/activate
elif [ -d ".venv" ]; then
    echo "🔧 Activating virtual environment (.venv)..."
    source .venv/bin/activate
fi

# Khởi động app.py (port 8080)
echo "🔄 Starting Phone Crawler (port 8080)..."
python3 app.py &
APP_PID=$!

sleep 2

echo ""
echo "============================================================"
echo "✅ PHONE CRAWLER - Started Successfully!"
echo "============================================================"
echo "🌐 URL: http://localhost:8080"
echo "============================================================"
echo ""
echo "💡 Nhấn Ctrl+C để dừng server"
echo ""

# Mở trình duyệt
open "http://localhost:8080"

# Chờ và xử lý tín hiệu dừng
trap "echo ''; echo '🛑 Đang dừng server...'; kill $APP_PID 2>/dev/null; echo '✅ Đã dừng!'; exit 0" SIGINT SIGTERM

# Giữ script chạy
wait
