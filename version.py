# -*- coding: utf-8 -*-
# Giá trị mặc định khi chạy dev. Khi build qua GitHub Actions, file này
# sẽ được ghi đè bởi scripts/build_macos.py / scripts/build_windows.py
# với giá trị từ biến môi trường APP_VERSION (lấy từ git tag, vd: v0.1.5).
__version__ = "0.0.0"
