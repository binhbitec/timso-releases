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
APP_NAME = "TimSoDienThoai"
MAIN_SCRIPT = "app.py"  # Main entry point
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "AppIcon.icns")

# Get the directory where this script is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"\n{'='*50}")
    print(f"🔧 {description}")
    print(f"{'='*50}")
    if isinstance(cmd, list):
        print(f"$ {' '.join(cmd)}\n")
    else:
        print(f"$ {cmd}\n")
    
    result = subprocess.run(cmd, shell=not isinstance(cmd, list))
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
        "--add-data", "assets:assets",
        "--add-data", "app.py:.",
        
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
        
        # Exclude conflicting Qt bindings (pywebview on macOS doesn't need them)
        "--exclude-module", "PySide6",
        "--exclude-module", "PyQt5",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PySide2",
        "--exclude-module", "qtpy",
        
        # Exclude heavy packages not needed by this app
        "--exclude-module", "torch",
        "--exclude-module", "torchvision",
        "--exclude-module", "torchaudio",
        "--exclude-module", "tensorflow",
        "--exclude-module", "transformers",
        "--exclude-module", "scipy",
        "--exclude-module", "sklearn",
        "--exclude-module", "scikit-learn",
        "--exclude-module", "matplotlib",
        "--exclude-module", "numpy.distutils",
        "--exclude-module", "cv2",
        "--exclude-module", "PIL",
        "--exclude-module", "bokeh",
        "--exclude-module", "dask",
        "--exclude-module", "distributed",
        "--exclude-module", "numba",
        "--exclude-module", "llvmlite",
        "--exclude-module", "h5py",
        "--exclude-module", "tables",
        "--exclude-module", "pyarrow",
        "--exclude-module", "sqlalchemy",
        "--exclude-module", "notebook",
        "--exclude-module", "jupyterlab",
        "--exclude-module", "IPython",
        "--exclude-module", "ipykernel",
        "--exclude-module", "ipywidgets",
        "--exclude-module", "zmq",
        "--exclude-module", "yt_dlp",
        "--exclude-module", "av",
        "--exclude-module", "botocore",
        "--exclude-module", "boto3",
        "--exclude-module", "tkinter",
        "--exclude-module", "test",
        "--exclude-module", "pytest",
        "--exclude-module", "docutils",
        "--exclude-module", "sphinx",
        "--exclude-module", "black",
        "--exclude-module", "yapf_third_party",
        "--exclude-module", "jedi",
        "--exclude-module", "parso",
        "--exclude-module", "pydantic",
        "--exclude-module", "Cryptodome",
        "--exclude-module", "openpyxl",
        "--exclude-module", "rich",
        
        # pywebview support
        "--hidden-import", "webview",
        
        # Main script
        MAIN_SCRIPT
    ]
    
    # Add icon if exists
    if ICON_FILE and os.path.exists(ICON_FILE):
        pyinstaller_cmd.extend(["--icon", ICON_FILE])
    
    if not run_command(pyinstaller_cmd, "Build ứng dụng với PyInstaller"):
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
open "http://localhost:8080"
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
