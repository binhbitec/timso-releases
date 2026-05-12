#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import subprocess
import shutil

APP_NAME = "TimSoDienThoai"
MAIN_SCRIPT = "../app.py"
ICON_FILE = "assets/app_icon.icns"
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
    print(f"\n🚀 BẮT ĐẦU BUILD macOS: {APP_NAME}")
    
    # 1. Clean
    for d in ['build', 'dist']:
        if os.path.exists(d): shutil.rmtree(d)
    
    # 2. PyInstaller
    cmd = [
        "pyinstaller",
        "--name", APP_NAME,
        "--windowed", # App bundle
        "--noconfirm",
        "--add-data", "templates:templates",
        "--add-data", "assets:assets",
        "--icon", ICON_FILE,
        "--hidden-import", "flask",
        "--hidden-import", "flask_cors", 
        "--hidden-import", "pandas",
        "--hidden-import", "selenium",
        "--hidden-import", "webview",
        "--hidden-import", "bs4",
        "--hidden-import", "requests",
        "--collect-all", "webview",
        "--collect-all", "selenium",
        "--collect-all", "webdriver_manager",
        "--exclude-module", "matplotlib",
        "--exclude-module", "PyQt5",
        "--exclude-module", "PySide6",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PySide2",
        "app.py"
    ]
    run_command(" ".join(cmd), "Build với PyInstaller")
    
    # 3. Create DMG (nếu có create-dmg)
    dist_app = f"dist/{APP_NAME}.app"
    version = os.environ.get("APP_VERSION", "")
    if version:
        dmg_name = f"dist/Setup_TimSoDienThoai_macOS_{version}.dmg"
    else:
        dmg_name = f"dist/{APP_NAME}-macOS.dmg"
    
    if shutil.which("create-dmg"):
        run_command(f"create-dmg --volname '{APP_NAME}' --window-pos 200 120 --window-size 800 400 --icon-size 100 --icon '{APP_NAME}.app' 200 190 --hide-extension '{APP_NAME}.app' --app-drop-link 600 185 {dmg_name} {dist_app}", "Đóng gói file .dmg")
        print(f"\n✅ Đã tạo file cài đặt: {dmg_name}")
    else:
        print("\n⚠️ Không tìm thấy 'create-dmg' (cài đặt qua: brew install create-dmg).")
        print(f"✅ Đã tạo file thư mục app: {dist_app}")

if __name__ == '__main__':
    build()
