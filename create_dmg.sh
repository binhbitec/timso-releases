#!/bin/bash
set -e

APP_NAME="PhoneCrawler"
DMG_NAME="TimSoDienThoai_Installer"
DIST_DIR="$(cd "$(dirname "$0")" && pwd)/dist"
APP_PATH="${DIST_DIR}/${APP_NAME}.app"
DMG_PATH="${DIST_DIR}/${DMG_NAME}.dmg"
TEMP_DMG="${DIST_DIR}/${DMG_NAME}_temp.dmg"
VOLUME_NAME="Tìm Số Điện Thoại"
STAGING_DIR="${DIST_DIR}/_dmg_staging"

echo "============================================================"
echo "📦 Tạo file cài đặt DMG cho macOS"
echo "============================================================"

# Kiểm tra app bundle
if [ ! -d "$APP_PATH" ]; then
    echo "❌ Không tìm thấy ${APP_PATH}"
    echo "   Hãy chạy build_app.py trước!"
    exit 1
fi

# Xóa file DMG cũ nếu có
rm -f "$DMG_PATH" "$TEMP_DMG"
rm -rf "$STAGING_DIR"

# Tạo thư mục staging
echo "📁 Chuẩn bị nội dung DMG..."
mkdir -p "$STAGING_DIR"
cp -R "$APP_PATH" "$STAGING_DIR/"

# Tạo symlink tới Applications
ln -s /Applications "$STAGING_DIR/Applications"

# Tạo file hướng dẫn
cat > "$STAGING_DIR/Hướng dẫn cài đặt.txt" << 'EOF'
╔══════════════════════════════════════════════════════════╗
║        HƯỚNG DẪN CÀI ĐẶT - TÌM SỐ ĐIỆN THOẠI         ║
╠══════════════════════════════════════════════════════════╣
║                                                          ║
║  1. Kéo thả PhoneCrawler.app vào thư mục Applications   ║
║                                                          ║
║  2. Mở ứng dụng từ Launchpad hoặc thư mục Applications  ║
║                                                          ║
║  3. Nếu macOS chặn ứng dụng:                            ║
║     → System Settings > Privacy & Security               ║
║     → Nhấn "Open Anyway" bên cạnh PhoneCrawler          ║
║                                                          ║
║  Hoặc dùng Terminal:                                     ║
║     xattr -cr /Applications/PhoneCrawler.app             ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
EOF

# Tạo DMG
echo "💿 Đang tạo DMG..."
APP_SIZE=$(du -sm "$STAGING_DIR" | cut -f1)
DMG_SIZE=$((APP_SIZE + 20))

hdiutil create -volname "$VOLUME_NAME" \
    -srcfolder "$STAGING_DIR" \
    -ov -format UDRW \
    -size "${DMG_SIZE}m" \
    "$TEMP_DMG"

# Mount DMG để tùy chỉnh
echo "🎨 Đang tùy chỉnh giao diện DMG..."
MOUNT_DIR=$(hdiutil attach -readwrite -noverify "$TEMP_DMG" | grep "Volumes" | awk '{print $3}')

# Đợi mount hoàn tất
sleep 2

# Tạo AppleScript để set giao diện DMG
osascript << APPLESCRIPT
tell application "Finder"
    tell disk "$VOLUME_NAME"
        open
        set current view of container window to icon view
        set toolbar visible of container window to false
        set statusbar visible of container window to false
        set bounds of container window to {100, 100, 720, 480}
        set theViewOptions to the icon view options of container window
        set arrangement of theViewOptions to not arranged
        set icon size of theViewOptions to 96
        set position of item "${APP_NAME}.app" of container window to {160, 180}
        set position of item "Applications" of container window to {460, 180}
        close
    end tell
end tell
APPLESCRIPT

# Sync và unmount
sync
hdiutil detach "$MOUNT_DIR" -quiet 2>/dev/null || true
sleep 1

# Chuyển sang định dạng nén
echo "🗜️  Đang nén DMG..."
hdiutil convert "$TEMP_DMG" -format UDZO -imagekey zlib-level=9 -o "$DMG_PATH"

# Dọn dẹp
rm -f "$TEMP_DMG"
rm -rf "$STAGING_DIR"

# Kết quả
DMG_SIZE_MB=$(du -h "$DMG_PATH" | cut -f1)
echo ""
echo "============================================================"
echo "✅ ĐÃ TẠO FILE CÀI ĐẶT THÀNH CÔNG!"
echo "============================================================"
echo ""
echo "📦 File:  ${DMG_PATH}"
echo "💾 Kích thước: ${DMG_SIZE_MB}"
echo ""
echo "📋 Hướng dẫn sử dụng:"
echo "   1. Double-click vào file .dmg"
echo "   2. Kéo PhoneCrawler.app vào thư mục Applications"
echo "   3. Mở ứng dụng từ Applications hoặc Launchpad"
echo "============================================================"
