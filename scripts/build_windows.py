#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import subprocess
import shutil

APP_NAME = "TimSoDienThoai"
ICON_FILE = "assets/app_icon.ico"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)

os.chdir(PROJECT_DIR)

def run_command(cmd, description):
    print(f"\n{'='*50}\n🔧 {description}\n{'-'*50}\n$ {cmd}\n")
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print(f"❌ Lỗi: {description}")
        sys.exit(1)

def build():
    print(f"\n🚀 BẮT ĐẦU BUILD Windows: {APP_NAME}")
    
    # 1. Clean
    for d in ['build', 'dist']:
        if os.path.exists(d): shutil.rmtree(d)
    
    # 2. PyInstaller
    cmd = [
        "pyinstaller",
        "--name", APP_NAME,
        "--windowed", # Không hiện console
        "--noconfirm",
        "--add-data", "templates;templates",
        "--add-data", "assets;assets",
        "--icon", ICON_FILE,
        "--hidden-import", "flask",
        "--hidden-import", "flask_cors", 
        "--hidden-import", "pandas",
        "--hidden-import", "selenium",
        "--hidden-import", "webview",
        "--collect-all", "webview",
        "--collect-all", "selenium",
        "--collect-all", "webdriver_manager",
        "app.py"
    ]
    # Trên Windows đường dẫn add-data dùng dấu ; thay vì :
    run_command(" ".join(cmd), "Build với PyInstaller")
    
    # 3. Create Setup with Inno Setup (nếu có ISCC trong PATH)
    dist_app = f"dist/{APP_NAME}.exe"
    
    print(f"\n✅ Đã tạo file thực thi: {dist_app}")
    print("💡 Chạy Inno Setup (scripts/installer.iss) để đóng gói thành Setup.exe")

if __name__ == '__main__':
    build()
