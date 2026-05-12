#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Script for Phone Crawler Windows Application
Creates a standalone .exe bundle using PyInstaller
Run this on a Windows machine or via GitHub Actions.
"""

import os
import sys
import subprocess
import shutil

# Fix Windows encoding issues (cp1252 doesn't support emoji/Vietnamese)
os.environ['PYTHONUTF8'] = '1'
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

APP_NAME = "TimSoDienThoai"
ICON_FILE = "assets/app_icon.ico"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)

os.chdir(PROJECT_DIR)


def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"\n{'='*60}")
    print(f"🔧 {description}")
    print(f"{'='*60}")
    if isinstance(cmd, list):
        print(f"$ {' '.join(cmd)}\n")
    else:
        print(f"$ {cmd}\n")

    result = subprocess.run(cmd, shell=not isinstance(cmd, list))
    if result.returncode != 0:
        print(f"❌ Lỗi: {description}")
        sys.exit(1)
    return True


def clean_build():
    """Clean previous build artifacts"""
    for d in ['build', 'dist', '__pycache__']:
        if os.path.exists(d):
            print(f"🧹 Xóa thư mục: {d}")
            shutil.rmtree(d)
    for f in [f'{APP_NAME}.spec']:
        if os.path.exists(f):
            print(f"🧹 Xóa file: {f}")
            os.remove(f)


def build():
    """Build the Windows application"""
    print("\n" + "="*60)
    print("🖥️  PHONE CRAWLER - Build Windows Application (.exe)")
    print("="*60)

    # Step 1: Clean
    print("\n📦 Bước 1: Dọn dẹp build cũ...")
    clean_build()

    # Step 2: Ensure PyInstaller is installed
    print("\n📦 Bước 2: Kiểm tra PyInstaller...")
    run_command("pip install --upgrade pyinstaller", "Cài đặt PyInstaller")

    # Step 3: Build with PyInstaller
    print("\n📦 Bước 3: Đóng gói ứng dụng...")

    # NOTE: Windows uses ';' as separator for --add-data (not ':')
    pyinstaller_cmd = [
        "pyinstaller",
        "--name", APP_NAME,
        "--onedir",           # Directory bundle (faster startup than --onefile)
        "--windowed",         # No console window (GUI app)
        "--noconfirm",        # Overwrite without asking

        # Data files (Windows separator is ';')
        "--add-data", "templates;templates",
        "--add-data", "assets;assets",

        # Icon
        "--icon", ICON_FILE,

        # Hidden imports - Flask & web
        "--hidden-import", "flask",
        "--hidden-import", "flask_cors",
        "--hidden-import", "pandas",
        "--hidden-import", "requests",
        "--hidden-import", "urllib3",
        "--hidden-import", "certifi",
        "--hidden-import", "idna",
        "--hidden-import", "charset_normalizer",
        "--hidden-import", "charset_normalizer.md",
        "--hidden-import", "charset_normalizer.api",
        "--hidden-import", "charset_normalizer.cd",
        "--hidden-import", "charset_normalizer.utils",

        # Hidden imports - Selenium
        "--hidden-import", "selenium",
        "--hidden-import", "selenium.webdriver",
        "--hidden-import", "selenium.webdriver.chrome.service",
        "--hidden-import", "selenium.webdriver.chrome.options",
        "--hidden-import", "webdriver_manager",
        "--hidden-import", "webdriver_manager.chrome",

        # Hidden imports - BeautifulSoup
        "--hidden-import", "bs4",
        "--hidden-import", "soupsieve",

        # Hidden imports - pywebview (Windows uses EdgeChromium/MSHTML)
        "--hidden-import", "webview",
        "--hidden-import", "webview.platforms.edgechromium",
        "--hidden-import", "webview.platforms.mshtml",
        "--hidden-import", "webview.platforms.winforms",
        "--hidden-import", "clr",
        "--hidden-import", "pythonnet",
        "--hidden-import", "System",
        "--hidden-import", "System.Windows.Forms",
        "--hidden-import", "System.Drawing",
        "--hidden-import", "System.Threading",

        # Collect all packages
        "--collect-all", "webview",
        "--collect-all", "selenium",
        "--collect-all", "webdriver_manager",
        "--collect-all", "requests",
        "--collect-all", "charset_normalizer",
        "--collect-all", "certifi",
        "--collect-all", "bs4",

        # Exclude heavy/unnecessary packages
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

        # Exclude macOS-specific Qt bindings
        "--exclude-module", "PySide6",
        "--exclude-module", "PyQt5",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PySide2",
        "--exclude-module", "qtpy",

        # Main script
        "app.py"
    ]

    run_command(pyinstaller_cmd, "Build ứng dụng với PyInstaller")

    # Step 4: Create necessary directories in dist
    print("\n📦 Bước 4: Tạo thư mục cần thiết...")
    dist_app_dir = os.path.join(PROJECT_DIR, "dist", APP_NAME)

    for dir_name in ['uploads', 'results']:
        dir_path = os.path.join(dist_app_dir, dir_name)
        os.makedirs(dir_path, exist_ok=True)
        print(f"  ✓ Tạo thư mục: {dir_name}")

    # Step 5: Verify build
    exe_path = os.path.join(dist_app_dir, f"{APP_NAME}.exe")
    if os.path.exists(exe_path):
        exe_size_mb = os.path.getsize(exe_path) / (1024 * 1024)
        print("\n" + "="*60)
        print("✅ BUILD THÀNH CÔNG!")
        print("="*60)
        print(f"\n📂 Thư mục ứng dụng:")
        print(f"   {dist_app_dir}")
        print(f"\n🖥️  File chạy:")
        print(f"   {exe_path}")
        print(f"   Kích thước: {exe_size_mb:.1f} MB")
        print(f"\n📦 Để đóng gói thành file cài đặt Setup.exe:")
        print(f"   Chạy Inno Setup với file: scripts/installer.iss")
        print("="*60 + "\n")
    else:
        print("\n❌ Không tìm thấy file .exe sau build!")
        sys.exit(1)


if __name__ == '__main__':
    build()
