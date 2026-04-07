#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Script for Phone Crawler macOS Application
Creates a standalone .app bundle using PyInstaller
"""

import os
import sys
import subprocess
import shutil

# App configuration
APP_NAME = "PhoneCrawler"
MAIN_SCRIPT = "simthanglong.py"  # Main entry point
ICON_FILE = None  # Can add .icns file path here

# Get the directory where this script is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"\n{'='*50}")
    print(f"🔧 {description}")
    print(f"{'='*50}")
    print(f"$ {cmd}\n")
    
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print(f"❌ Lỗi: {description}")
        return False
    return True

def clean_build():
    """Clean previous build artifacts"""
    dirs_to_clean = ['build', 'dist', '__pycache__']
    files_to_clean = [f'{APP_NAME}.spec']
    
    for d in dirs_to_clean:
        if os.path.exists(d):
            print(f"🧹 Xóa thư mục: {d}")
            shutil.rmtree(d)
    
    for f in files_to_clean:
        if os.path.exists(f):
            print(f"🧹 Xóa file: {f}")
            os.remove(f)

def build_app():
    """Build the application"""
    print("\n" + "="*60)
    print("📱 PHONE CRAWLER - Build macOS Application")
    print("="*60)
    
    # Step 1: Clean previous builds
    print("\n📦 Bước 1: Dọn dẹp build cũ...")
    clean_build()
    
    # Step 2: Install/update PyInstaller
    print("\n📦 Bước 2: Kiểm tra PyInstaller...")
    if not run_command("pip install --upgrade pyinstaller", "Cài đặt PyInstaller"):
        return False
    
    # Step 3: Build with PyInstaller
    print("\n📦 Bước 3: Đóng gói ứng dụng...")
    
    # PyInstaller command
    pyinstaller_cmd = [
        "pyinstaller",
        "--name", APP_NAME,
        "--onedir",  # Create a directory bundle
        "--windowed",  # No console window (for macOS .app)
        "--noconfirm",  # Overwrite without asking
        
        # Add data files
        "--add-data", "templates:templates",
        "--add-data", "simthanglong.py:.",
        "--add-data", "vinaphone_app.py:.",
        "--add-data", "mobifone_app.py:.",
        
        # Hidden imports that PyInstaller might miss
        "--hidden-import", "flask",
        "--hidden-import", "flask_cors", 
        "--hidden-import", "pandas",
        "--hidden-import", "selenium",
        "--hidden-import", "selenium.webdriver",
        "--hidden-import", "selenium.webdriver.chrome.service",
        "--hidden-import", "selenium.webdriver.chrome.options",
        "--hidden-import", "webdriver_manager",
        "--hidden-import", "webdriver_manager.chrome",
        
        # Additional imports for requests/http
        "--hidden-import", "requests",
        "--hidden-import", "urllib3",
        "--hidden-import", "certifi",
        "--hidden-import", "idna",
        "--hidden-import", "charset_normalizer",
        "--hidden-import", "charset_normalizer.md",
        "--hidden-import", "charset_normalizer.api",
        "--hidden-import", "charset_normalizer.cd",
        "--hidden-import", "charset_normalizer.utils",
        
        # Collect all packages
        "--collect-all", "selenium",
        "--collect-all", "webdriver_manager",
        "--collect-all", "requests",
        "--collect-all", "charset_normalizer",
        "--collect-all", "certifi",
        
        # Main script
        MAIN_SCRIPT
    ]
    
    # Add icon if exists
    if ICON_FILE and os.path.exists(ICON_FILE):
        pyinstaller_cmd.extend(["--icon", ICON_FILE])
    
    cmd = " ".join(pyinstaller_cmd)
    if not run_command(cmd, "Build ứng dụng với PyInstaller"):
        return False
    
    # Step 4: Create necessary directories in dist
    print("\n📦 Bước 4: Tạo thư mục cần thiết...")
    dist_app_dir = os.path.join(BASE_DIR, "dist", APP_NAME)
    
    # Create uploads and results directories
    for dir_name in ['uploads', 'results']:
        dir_path = os.path.join(dist_app_dir, dir_name)
        os.makedirs(dir_path, exist_ok=True)
        print(f"  ✓ Tạo thư mục: {dir_name}")
    
    # Step 5: Create run script for easy execution
    print("\n📦 Bước 5: Tạo script chạy ứng dụng...")
    run_script_path = os.path.join(dist_app_dir, "run.command")
    with open(run_script_path, 'w') as f:
        f.write(f'''#!/bin/bash
cd "$(dirname "$0")"
open "http://localhost:8082"
./{APP_NAME}
''')
    os.chmod(run_script_path, 0o755)
    print(f"  ✓ Tạo: run.command")
    
    # Success message
    print("\n" + "="*60)
    print("✅ BUILD THÀNH CÔNG!")
    print("="*60)
    print(f"\n📂 Ứng dụng đã được tạo tại:")
    print(f"   {dist_app_dir}")
    print(f"\n🚀 Để chạy ứng dụng:")
    print(f"   1. Mở thư mục: dist/{APP_NAME}")
    print(f"   2. Double-click vào 'run.command' hoặc '{APP_NAME}'")
    print(f"\n💡 Bạn có thể copy thư mục '{APP_NAME}' đi bất kỳ đâu!")
    print("="*60 + "\n")
    
    return True

if __name__ == '__main__':
    success = build_app()
    sys.exit(0 if success else 1)
