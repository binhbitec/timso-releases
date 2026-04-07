#!/bin/bash

# PhoneCrawl Stop Script
# Dừng tất cả servers

echo "🛑 Đang dừng Phone Crawler servers..."

pkill -f "python check_app.py" 2>/dev/null
pkill -f "python simthanglong.py" 2>/dev/null
pkill -f "python vinaphone_app.py" 2>/dev/null
pkill -f "python mobifone_app.py" 2>/dev/null
pkill -f "python3 check_app.py" 2>/dev/null
pkill -f "python3 simthanglong.py" 2>/dev/null
pkill -f "python3 vinaphone_app.py" 2>/dev/null
pkill -f "python3 mobifone_app.py" 2>/dev/null

echo "✅ Đã dừng tất cả servers!"
