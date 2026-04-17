#!/bin/bash

# PhoneCrawl Stop Script
# Dừng tất cả servers

echo "🛑 Đang dừng Phone Crawler servers..."

pkill -f "python check_app.py" 2>/dev/null
pkill -f "python main_crawler.py" 2>/dev/null
pkill -f "python3 check_app.py" 2>/dev/null
pkill -f "python3 main_crawler.py" 2>/dev/null

echo "✅ Đã dừng tất cả servers!"
