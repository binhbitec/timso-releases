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
  4. Sau khi tải xong, app mở installer (mở .dmg trên macOS / chạy .exe
     trên Windows) rồi thoát để user tiến hành cài đè.
"""

import os
import re
import sys
import json
import shutil
import threading
import subprocess
import tempfile
from typing import Optional, Tuple, Dict, Any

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


# ─── Download state (in-memory) ─────────────────────────────────────────────

_state_lock = threading.Lock()
_state: Dict[str, Any] = {
    "status": "idle",      # idle | downloading | done | error | installing
    "percent": 0,
    "downloaded": 0,
    "total": 0,
    "message": "",
    "file_path": "",
}


def get_progress() -> Dict[str, Any]:
    with _state_lock:
        return dict(_state)


def _set(**kwargs):
    with _state_lock:
        _state.update(kwargs)


def _reset():
    _set(status="idle", percent=0, downloaded=0, total=0, message="", file_path="")


# ─── Download + launch ──────────────────────────────────────────────────────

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


def _launch_installer(file_path: str) -> bool:
    """Mở installer cho user cài. Trả về True nếu mở thành công."""
    try:
        if sys.platform == "darwin":
            # Đảm bảo file không có quarantine xattr (về lý thuyết là không
            # có vì tải bằng requests, nhưng làm sạch cho chắc chắn).
            try:
                subprocess.run(
                    ["xattr", "-d", "com.apple.quarantine", file_path],
                    check=False, capture_output=True,
                )
            except Exception:
                pass
            # Mở DMG trong Finder → user kéo .app sang Applications.
            subprocess.Popen(["open", file_path])
            return True

        if sys.platform == "win32":
            # Chạy Setup.exe (Inno Setup): cờ /SILENT để cài bớt tương tác,
            # bỏ qua nếu muốn user thấy wizard thì để mặc định.
            os.startfile(file_path)  # type: ignore[attr-defined]
            return True

        # Linux fallback
        subprocess.Popen(["xdg-open", file_path])
        return True
    except Exception as e:
        _set(status="error", message=f"Không mở được installer: {e}")
        return False


def _worker(asset_url: str, asset_name: str):
    tmpdir = tempfile.mkdtemp(prefix="timso_update_")
    safe_name = asset_name or "Setup_TimSoDienThoai"
    dest = os.path.join(tmpdir, safe_name)

    ok = _download(asset_url, dest)
    if not ok:
        return

    _set(status="installing", message="Đang mở installer…", file_path=dest)
    if not _launch_installer(dest):
        return

    _set(status="done", percent=100, message="Đã mở installer. Hãy hoàn tất cài đặt.",
         file_path=dest)


def start_update(asset_url: str, asset_name: str = "") -> Dict[str, Any]:
    """Khởi động tải về + cài đặt trong background thread."""
    with _state_lock:
        if _state["status"] == "downloading":
            return {"started": False, "reason": "already_running"}
        _state.update(status="downloading", percent=0, downloaded=0, total=0,
                      message="Bắt đầu tải…", file_path="")
    t = threading.Thread(target=_worker, args=(asset_url, asset_name), daemon=True)
    t.start()
    return {"started": True}


def reset():
    _reset()
