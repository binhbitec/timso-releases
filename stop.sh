#!/bin/bash

# PhoneCrawl Stop Script

echo "🛑 Đang dừng Phone Crawler server..."

pkill -f "python app.py" 2>/dev/null
pkill -f "python3 app.py" 2>/dev/null

echo "✅ Đã dừng!"
