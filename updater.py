# -*- coding: utf-8 -*-
"""
Auto-updater cho TimSoDienThoai.

Quy trình:
  1. Khi app khởi động (hoặc theo yêu cầu), gọi GitHub Releases API để lấy
     phiên bản mới nhất.
  2. Nếu version trên remote > version cục bộ → frontend hiển thị dialog.
  3. User bấm "Tải về và cài đặt" → app tải installer (.dmg/.exe) vào
     thư mục tạm bằng `requests`. Vì file được tải bởi tiến trình app
     đang chạy (không phải trình duyệt) nên KHÔNG bị gán xattr
     `com.apple.quarantine` → Gatekeeper sẽ không chặn.
  4. Auto-install:
     - macOS: spawn helper bash script (stage 1: mount DMG → ditto vào
       /Applications → atomic swap; stage 2: relaunch app mới). App cũ
       tự thoát ngay sau khi spawn.
     - Windows: spawn Setup.exe với cờ /SILENT (Inno Setup tự đóng app
       cũ + relaunch sau khi cài).
     - Fail → fallback mở file installer cho user cài thủ công.
"""

import os
import re
import sys
import threading
import subprocess
import tempfile
import time
from typing import Optional, Tuple, Dict, Any, Callable

import requests

try:
    from version import __version__ as CURRENT_VERSION
except Exception:
    CURRENT_VERSION = "0.0.0"


GITHUB_OWNER = "binhbitec"
GITHUB_REPO = "timso-releases"
RELEASES_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
REQUEST_TIMEOUT = 10
DOWNLOAD_TIMEOUT = 600


# ─── Version compare ──────────────────────────────────────────────────────────

_VERSION_RE = re.compile(r"(\d+)")


def _parse(v: str) -> Tuple[int, ...]:
    """Lightweight semver-ish parser: '0.1.10' → (0, 1, 10). Bỏ tiền tố 'v'."""
    if not v:
        return (0,)
    v = v.strip().lstrip("vV")
    parts = _VERSION_RE.findall(v)
    return tuple(int(p) for p in parts) if parts else (0,)


def is_newer(remote: str, local: str) -> bool:
    return _parse(remote) > _parse(local)


# ─── Asset selection ─────────────────────────────────────────────────────────

def _platform_key() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform == "win32":
        return "windows"
    return "linux"


def _pick_asset(assets: list) -> Optional[Dict[str, Any]]:
    """Chọn asset phù hợp platform.
    macOS → file .dmg, Windows → file .exe."""
    plat = _platform_key()
    for a in assets:
        name = (a.get("name") or "").lower()
        url = a.get("browser_download_url")
        if not url:
            continue
        if plat == "macos" and name.endswith(".dmg"):
            return a
        if plat == "windows" and name.endswith(".exe"):
            return a
    return None


# ─── Check ──────────────────────────────────────────────────────────────────

def check_for_update() -> Dict[str, Any]:
    """Trả về dict mô tả trạng thái cập nhật.
    Keys: available, current, latest, notes, html_url, asset_name, asset_url,
          asset_size, error."""
    result: Dict[str, Any] = {
        "available": False,
        "current": CURRENT_VERSION,
        "latest": None,
        "notes": "",
        "html_url": "",
        "asset_name": "",
        "asset_url": "",
        "asset_size": 0,
        "error": None,
    }
    try:
        r = requests.get(
            RELEASES_API,
            timeout=REQUEST_TIMEOUT,
            headers={"Accept": "application/vnd.github+json"},
        )
        if r.status_code != 200:
            result["error"] = f"GitHub API trả về {r.status_code}"
            return result
        data = r.json()
        tag = (data.get("tag_name") or "").strip()
        result["latest"] = tag.lstrip("vV") or tag
        result["notes"] = data.get("body") or ""
        result["html_url"] = data.get("html_url") or ""

        asset = _pick_asset(data.get("assets") or [])
        if asset:
            result["asset_name"] = asset.get("name", "")
            result["asset_url"] = asset.get("browser_download_url", "")
            result["asset_size"] = int(asset.get("size") or 0)

        result["available"] = bool(tag) and is_newer(tag, CURRENT_VERSION)
        return result
    except requests.RequestException as e:
        result["error"] = f"Lỗi kết nối: {e}"
        return result
    except Exception as e:
        result["error"] = f"Lỗi: {e}"
        return result


# ─── State (in-memory) ──────────────────────────────────────────────────────

_state_lock = threading.Lock()
_state: Dict[str, Any] = {
    "status": "idle",      # idle | downloading | installing | done | error
    "percent": 0,
    "downloaded": 0,
    "total": 0,
    "message": "",
    "file_path": "",
    "last_file": "",       # path file đã tải xong gần nhất — dùng cho fallback thủ công
}


def get_progress() -> Dict[str, Any]:
    with _state_lock:
        return dict(_state)


def _set(**kwargs):
    with _state_lock:
        _state.update(kwargs)


def _reset():
    # Giữ last_file để fallback nếu user muốn mở installer thủ công sau lỗi.
    with _state_lock:
        last = _state.get("last_file", "")
        _state.update(status="idle", percent=0, downloaded=0, total=0,
                      message="", file_path="", last_file=last)


# ─── Exit callback (app.py inject) ───────────────────────────────────────────

_exit_cb: Optional[Callable[[float], None]] = None


def set_exit_callback(cb: Callable[[float], None]) -> None:
    """app.py đăng ký hàm shutdown ở đây. Helper gọi cb(delay_seconds)
    để báo cho app cũ tự thoát."""
    global _exit_cb
    _exit_cb = cb


# ─── Download ───────────────────────────────────────────────────────────────

def _download(url: str, dest: str) -> bool:
    try:
        with requests.get(url, stream=True, timeout=DOWNLOAD_TIMEOUT) as r:
            r.raise_for_status()
            total = int(r.headers.get("Content-Length") or 0)
            _set(status="downloading", percent=0, downloaded=0, total=total,
                 message="Đang tải bản cập nhật…")
            downloaded = 0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 64):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    percent = int(downloaded * 100 / total) if total else 0
                    _set(percent=percent, downloaded=downloaded, total=total)
        return True
    except Exception as e:
        _set(status="error", message=f"Lỗi tải file: {e}")
        return False


# ─── Manual launch (fallback) ───────────────────────────────────────────────

def _launch_installer(file_path: str) -> bool:
    """Mở installer kiểu cũ (DMG trong Finder / Setup.exe wizard). Dùng
    cho fallback khi auto-install fail."""
    try:
        if sys.platform == "darwin":
            try:
                subprocess.run(
                    ["xattr", "-d", "com.apple.quarantine", file_path],
                    check=False, capture_output=True,
                )
            except Exception:
                pass
            subprocess.Popen(["open", file_path])
            return True

        if sys.platform == "win32":
            os.startfile(file_path)  # type: ignore[attr-defined]
            return True

        subprocess.Popen(["xdg-open", file_path])
        return True
    except Exception as e:
        _set(status="error", message=f"Không mở được installer: {e}")
        return False


def launch_manual() -> Dict[str, Any]:
    """Endpoint /api/update/launch-manual gọi vào đây để mở installer
    đã tải xuống theo flow cũ (kéo thả / wizard)."""
    with _state_lock:
        path = _state.get("last_file") or ""
    if not path or not os.path.exists(path):
        return {"success": False, "error": "Không có file cài đặt đã tải."}
    if _launch_installer(path):
        return {"success": True}
    return {"success": False, "error": "Không mở được installer."}


# ─── macOS auto-install helper ───────────────────────────────────────────────

_INSTALL_SH = r"""#!/bin/bash
# install.sh — stage 1 auto-update macOS
# args: $1=parent_pid $2=install_target $3=dmg_path $4=log $5=workdir

PARENT_PID="$1"
INSTALL_TARGET="$2"
DMG_PATH="$3"
LOG="$4"
WORKDIR="$5"
RELAUNCH="$WORKDIR/relaunch.sh"
LOCK_DIR="/tmp/timso_install.lock.d"

exec >> "$LOG" 2>&1
echo "[install] $(date '+%F %T') start pid=$PARENT_PID target=$INSTALL_TARGET"

# Atomic mkdir-based lock (flock không có sẵn trên macOS)
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    if [ -f "$LOCK_DIR/pid" ] && kill -0 "$(cat "$LOCK_DIR/pid" 2>/dev/null)" 2>/dev/null; then
        echo "[install] another helper running — exit"
        exit 0
    fi
    rm -rf "$LOCK_DIR" 2>/dev/null
    mkdir "$LOCK_DIR" 2>/dev/null || { echo "[install] cannot lock"; exit 1; }
fi
echo $$ > "$LOCK_DIR/pid"
trap 'rm -rf "$LOCK_DIR"' EXIT

MOUNT_POINT=""
STAGING="$INSTALL_TARGET.new"
BACKUP="$INSTALL_TARGET.bak"

fail_fallback() {
    local msg="$1"
    echo "[install] FAIL: $msg"
    [ -n "$MOUNT_POINT" ] && [ -d "$MOUNT_POINT" ] && hdiutil detach "$MOUNT_POINT" -force 2>/dev/null
    rm -rf "$STAGING" 2>/dev/null
    if [ -d "$BACKUP" ] && [ ! -d "$INSTALL_TARGET" ]; then
        mv "$BACKUP" "$INSTALL_TARGET" 2>/dev/null
    fi
    rm -rf "$BACKUP" 2>/dev/null
    osascript -e "display dialog \"Tự động cài đặt thất bại: $msg.\n\nDMG đã tải về sẽ được mở để cài thủ công.\" buttons {\"OK\"} default button \"OK\" with icon caution" 2>/dev/null
    open "$DMG_PATH" 2>/dev/null
    exit 1
}

# Chờ parent process exit (max 10s)
for _ in $(seq 1 50); do
    if ! kill -0 "$PARENT_PID" 2>/dev/null; then break; fi
    sleep 0.2
done

# Giết WebKit XPC / con của bundle cũ còn sót
pkill -f "$INSTALL_TARGET/Contents/MacOS/" 2>/dev/null || true
sleep 2

# Mount DMG
MOUNT_OUT=$(hdiutil attach -nobrowse -readonly -mountrandom /tmp "$DMG_PATH" 2>&1)
echo "$MOUNT_OUT"
MOUNT_POINT=$(echo "$MOUNT_OUT" | awk -F'\t' '$NF ~ /^\// {print $NF}' | tail -1)
if [ -z "$MOUNT_POINT" ]; then
    MOUNT_POINT=$(echo "$MOUNT_OUT" | grep -Eo '/(Volumes|tmp/dmg)[^[:space:]]*' | tail -1)
fi
[ -z "$MOUNT_POINT" ] || [ ! -d "$MOUNT_POINT" ] && fail_fallback "không mount được DMG"
echo "[install] mount=$MOUNT_POINT"

# Tìm .app trong DMG
SRC_APP=""
for f in "$MOUNT_POINT"/*.app; do
    if [ -d "$f" ]; then SRC_APP="$f"; break; fi
done
[ -z "$SRC_APP" ] && fail_fallback "không tìm thấy .app trong DMG"
echo "[install] src=$SRC_APP"

# Dọn staging cũ + copy bundle qua ditto (giữ symlink/xattr trong bundle)
rm -rf "$STAGING" "$BACKUP" 2>/dev/null
if ! ditto "$SRC_APP" "$STAGING"; then
    fail_fallback "ditto lỗi khi copy bundle"
fi

# Xoá quarantine xattr (KHÔNG re-codesign — giữ nguyên signature gốc từ pipeline build)
xattr -cr "$STAGING" 2>/dev/null || true

# Atomic swap
if [ -d "$INSTALL_TARGET" ]; then
    if ! mv "$INSTALL_TARGET" "$BACKUP"; then
        fail_fallback "không di chuyển được bundle cũ — kiểm tra quyền /Applications"
    fi
fi
if ! mv "$STAGING" "$INSTALL_TARGET"; then
    [ -d "$BACKUP" ] && mv "$BACKUP" "$INSTALL_TARGET" 2>/dev/null
    fail_fallback "không gắn được bundle mới"
fi
rm -rf "$BACKUP" 2>/dev/null

# Refresh LaunchServices để Finder không cache Info.plist cũ
LSREG="/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/LaunchServices.framework/Versions/A/Support/lsregister"
[ -x "$LSREG" ] && "$LSREG" -f "$INSTALL_TARGET" 2>/dev/null || true

hdiutil detach "$MOUNT_POINT" -force 2>/dev/null

echo "[install] success — exec relaunch"
exec "$RELAUNCH" "$INSTALL_TARGET" "$DMG_PATH" "$LOG" "$WORKDIR"
"""


_RELAUNCH_SH = r"""#!/bin/bash
# relaunch.sh — stage 2 auto-update macOS
# args: $1=install_target $2=dmg_path $3=log $4=workdir

INSTALL_TARGET="$1"
DMG_PATH="$2"
LOG="$3"
WORKDIR="$4"

exec >> "$LOG" 2>&1
echo "[relaunch] $(date '+%F %T') start"

open "$INSTALL_TARGET"
sleep 3

if ! pgrep -f "$INSTALL_TARGET/Contents/MacOS/" >/dev/null 2>&1; then
    echo "[relaunch] app không tự khởi động — báo user"
    osascript -e 'display dialog "Đã cài đặt phiên bản mới nhưng không tự khởi động được. Hãy mở từ Applications." buttons {"OK"} default button "OK"' 2>/dev/null
fi

rm -f "$DMG_PATH" 2>/dev/null
# Tự xoá workdir sau 1s để không tự huỷ khi đang exec
( sleep 1; rm -rf "$WORKDIR" ) &
echo "[relaunch] done"
"""


def _detect_macos_install_target() -> str:
    """Tìm đường dẫn .app sẽ được cài đè.
    - Mặc định: bundle hiện tại nơi app đang chạy.
    - Nếu app đang chạy từ DMG (/Volumes/) hoặc AppTranslocation → fallback /Applications.
    """
    default = "/Applications/TimSoDienThoai.app"
    try:
        exe = os.path.realpath(sys.executable)
    except Exception:
        return default

    parts = exe.split(os.sep)
    bundle = None
    for i in range(len(parts) - 1, -1, -1):
        if parts[i].endswith(".app"):
            bundle = os.sep.join(parts[: i + 1])
            break

    if not bundle:
        return default

    real = os.path.realpath(bundle)
    if "/Volumes/" in real or "/AppTranslocation/" in real:
        return default

    return bundle


def _spawn_auto_install_macos(dmg_path: str) -> bool:
    """Spawn helper script chạy nền để mount DMG → swap bundle → relaunch.
    Trả về True nếu đã spawn thành công (app cũ nên thoát ngay)."""
    try:
        install_target = _detect_macos_install_target()
        workdir = tempfile.mkdtemp(prefix="timso_install_")
        install_path = os.path.join(workdir, "install.sh")
        relaunch_path = os.path.join(workdir, "relaunch.sh")
        log_path = os.path.join(workdir, "install.log")

        with open(install_path, "w", encoding="utf-8") as f:
            f.write(_INSTALL_SH)
        with open(relaunch_path, "w", encoding="utf-8") as f:
            f.write(_RELAUNCH_SH)
        os.chmod(install_path, 0o755)
        os.chmod(relaunch_path, 0o755)

        parent_pid = str(os.getpid())
        args = [install_path, parent_pid, install_target, dmg_path, log_path, workdir]

        # Detach hoàn toàn: setsid + redirect stdio
        subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        return True
    except Exception as e:
        _set(status="error", message=f"Không spawn được helper cài đặt: {e}")
        return False


# ─── Windows auto-install helper ─────────────────────────────────────────────

def _spawn_auto_install_windows(exe_path: str) -> bool:
    """Chạy Setup.exe với cờ /SILENT. Inno Setup sẽ tự đóng app cũ
    (CloseApplications=yes) và relaunch sau khi cài xong ([Run] entry)."""
    try:
        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

        proc = subprocess.Popen(
            [
                exe_path,
                "/SILENT",
                "/SUPPRESSMSGBOXES",
                "/NOCANCEL",
                "/NORESTART",
                "/CLOSEAPPLICATIONS",
            ],
            creationflags=flags,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        # Đợi 2s để bắt trường hợp antivirus/SmartScreen nuốt mất exe
        time.sleep(2)
        rc = proc.poll()
        if rc is not None and rc != 0:
            _set(status="error", message=f"Installer trả về mã lỗi {rc}")
            return False
        return True
    except Exception as e:
        _set(status="error", message=f"Không chạy được installer: {e}")
        return False


# ─── Worker ─────────────────────────────────────────────────────────────────

def _worker(asset_url: str, asset_name: str, auto_install: bool):
    tmpdir = tempfile.mkdtemp(prefix="timso_update_")
    safe_name = asset_name or "Setup_TimSoDienThoai"
    dest = os.path.join(tmpdir, safe_name)

    if not _download(asset_url, dest):
        return

    # Lưu lại để fallback thủ công nếu auto-install fail
    _set(file_path=dest, last_file=dest)

    if not auto_install:
        _set(status="installing", message="Đang mở installer…")
        if _launch_installer(dest):
            _set(status="done", percent=100,
                 message="Đã mở installer. Hãy hoàn tất cài đặt.")
        return

    _set(status="installing", percent=100,
         message="Đang cài đặt phiên bản mới — vui lòng không tắt cửa sổ…")

    if sys.platform == "darwin":
        ok = _spawn_auto_install_macos(dest)
    elif sys.platform == "win32":
        ok = _spawn_auto_install_windows(dest)
    else:
        # Linux: chưa hỗ trợ auto-install → fallback
        ok = _launch_installer(dest)

    if not ok:
        # _spawn_* đã set status=error. Không shutdown app — frontend
        # sẽ hiện nút "Mở installer thủ công" để user fallback.
        return

    # Đã spawn xong → yêu cầu app cũ tự thoát sau 1s (cho frontend render overlay).
    if _exit_cb:
        try:
            _exit_cb(1.0)
        except Exception:
            pass


def start_update(asset_url: str, asset_name: str = "",
                 auto_install: bool = True) -> Dict[str, Any]:
    """Khởi động tải về (+ optionally auto-install) trong background thread."""
    with _state_lock:
        if _state["status"] in ("downloading", "installing"):
            return {"started": False, "reason": "already_running"}
        _state.update(status="downloading", percent=0, downloaded=0, total=0,
                      message="Bắt đầu tải…", file_path="")
    t = threading.Thread(
        target=_worker, args=(asset_url, asset_name, auto_install), daemon=True
    )
    t.start()
    return {"started": True}


def reset():
    _reset()
