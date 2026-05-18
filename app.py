# -*- coding: utf-8 -*-
"""
Phone Crawler - Unified Backend (Vinaphone + Mobifone + Simthanglong)
Port: 8080
"""

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import time
import csv
from io import StringIO, BytesIO
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException, TimeoutException,
    ElementNotInteractableException, StaleElementReferenceException,
    WebDriverException, ElementClickInterceptedException,
    InvalidSessionIdException
)
from webdriver_manager.chrome import ChromeDriverManager
import os
import sys
import shutil
import threading
import random
import re
import queue
import requests
import uuid
import json
from bs4 import BeautifulSoup
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed, wait as futures_wait, ALL_COMPLETED
import webview
import socket
import updater
from version import __version__ as APP_VERSION

# Pick fastest available BeautifulSoup parser
try:
    import lxml  # noqa: F401
    _BS_PARSER = 'lxml'
except ImportError:
    _BS_PARSER = 'html.parser'

# Pre-compiled hot-path regex
_RE_PHONE_CLEAN  = re.compile(r'[\s.\-]')
_RE_PHONE_VALID  = re.compile(r'^0\d{9}$')
_RE_DIGITS       = re.compile(r'\d+')
_RE_PRICE_VND    = re.compile(r'[\d,.]+\s*₫')
_RE_PATTERN_VALID = re.compile(r'^[\d\*]{1,10}$')


def _sanitize_patterns(patterns):
    """Loại bỏ pattern không khớp [0-9*]{1,10}. Trả về (valid_list, invalid_list)."""
    valid, invalid = [], []
    for p in patterns or []:
        s = str(p).strip()
        if s and _RE_PATTERN_VALID.match(s):
            valid.append(s)
        elif s:
            invalid.append(s)
    return valid, invalid

# Fix encoding issues on Windows when printing emojis to hidden console
if sys.platform == 'win32':
    try:
        if sys.stdout is not None:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        if sys.stderr is not None:
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

app = Flask(__name__, static_folder='assets', static_url_path='/static')
CORS(app)

# ─── Directories ───────────────────────────────────────────────────────────────
def get_app_data_dir():
    if sys.platform == 'win32':
        base_dir = os.environ.get('APPDATA', os.path.expanduser('~'))
        app_dir = os.path.join(base_dir, 'TimSoDienThoai')
    elif sys.platform == 'darwin':
        base_dir = os.path.expanduser('~/Library/Application Support')
        app_dir = os.path.join(base_dir, 'TimSoDienThoai')
    else:
        app_dir = os.path.join(os.path.expanduser('~'), '.timsodienthoai')
    os.makedirs(app_dir, exist_ok=True)
    return app_dir

APP_DATA_DIR = get_app_data_dir()
UPLOAD_DIR = os.path.join(APP_DATA_DIR, 'uploads')
RESULTS_DIR = os.path.join(APP_DATA_DIR, 'results')
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# ─── License Settings ──────────────────────────────────────────────────────────
# TODO: Thay thế bằng URL API Google Sheets của Admin
LICENSE_API_URL = "https://script.google.com/macros/s/AKfycbw5LEnMmzgXIki5XzihIYuzUlrKB1EgqkbbCDYRfeA6Idkyb4yqJdh5G_u9XWlAZEw/exec"
LICENSE_FILE = os.path.join(APP_DATA_DIR, 'license.json')
APP_START_TIME = time.time()
TRIAL_DURATION = 180  # 3 phút

def get_machine_id():
    # Lấy MAC address kết hợp với một chút OS info để tạo ID duy nhất cho máy
    mac = uuid.getnode()
    return f"{sys.platform}-{mac:012x}".upper()

def get_saved_license():
    if os.path.exists(LICENSE_FILE):
        try:
            with open(LICENSE_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            pass
    return None

def verify_license_online(key, machine_id):
    if not LICENSE_API_URL or LICENSE_API_URL == "YOUR_GOOGLE_APPS_SCRIPT_URL_HERE":
        # Bỏ qua kiểm tra nếu admin chưa setup
        return {"success": True, "expiryDate": None, "message": "Development mode"}
        
    try:
        payload = {
            "action": "check",
            "key": key,
            "machineId": machine_id
        }
        resp = requests.post(LICENSE_API_URL, json=payload, timeout=5)
        return resp.json()
    except Exception as e:
        return {"success": False, "error": f"Lỗi kết nối server: {str(e)}", "network_error": True}

def activate_license_online(key, machine_id):
    if not LICENSE_API_URL or LICENSE_API_URL == "YOUR_GOOGLE_APPS_SCRIPT_URL_HERE":
        return {"success": True, "expiryDate": None, "message": "Development mode"}
        
    try:
        payload = {
            "action": "activate",
            "key": key,
            "machineId": machine_id
        }
        resp = requests.post(LICENSE_API_URL, json=payload, timeout=8)
        return resp.json()
    except Exception as e:
        return {"success": False, "error": f"Lỗi kết nối server: {str(e)}"}

def deactivate_license_online(key, machine_id):
    if not LICENSE_API_URL or LICENSE_API_URL == "YOUR_GOOGLE_APPS_SCRIPT_URL_HERE":
        return {"success": True, "message": "Development mode"}
        
    try:
        payload = {
            "action": "deactivate",
            "key": key,
            "machineId": machine_id
        }
        resp = requests.post(LICENSE_API_URL, json=payload, timeout=8)
        return resp.json()
    except Exception as e:
        return {"success": False, "error": f"Lỗi kết nối server: {str(e)}"}

def is_trial_valid():
    saved = get_saved_license()
    if saved:
        expiry = saved.get("expiryDate")
        if expiry:
            try:
                exp_date = datetime.fromisoformat(expiry.replace('Z', '+00:00')).replace(tzinfo=None)
                if datetime.utcnow() > exp_date:
                    pass # expired
                else:
                    return True
            except Exception:
                pass
        else:
            return True
            
    now = time.time()
    return (now - APP_START_TIME) <= TRIAL_DURATION


# ─── Constants ─────────────────────────────────────────────────────────────────
SOURCES = ('vinaphone', 'mobifone', 'simthanglong', 'check')
CRAWL_SOURCES = ('vinaphone', 'mobifone', 'simthanglong')
MAX_PAGES = None  # Không giới hạn số trang
LOG_BUFFER_SIZE = 200

RESULT_FILES = {
    'vinaphone':    'vinaphone_numbers.csv',
    'mobifone':     'mobifone_numbers.csv',
    'simthanglong': 'simthanglong_numbers.csv',
    'check':        'check_results.csv',
}

# ─── Per-source state & locks ──────────────────────────────────────────────────
def _make_state(source=None):
    base = {
        'is_running': False,
        'stop_requested': False,
        'progress': 0,
        'total': 0,
        'logs': deque(maxlen=LOG_BUFFER_SIZE),
        'log_sequence': 0,
        'error': None,
    }
    if source == 'check':
        base.update({
            'current_phone': '',
            'exists_count': 0,
            'sold_count': 0,
            'error_count': 0,
            'results': [],
        })
    else:
        base.update({
            'current_pattern': '',
            'found_count': 0,
            'results': [],
        })
    return base

crawl_states = {s: _make_state(s) for s in SOURCES}
crawl_locks  = {s: threading.Lock() for s in SOURCES}

# ─── ChromeDriver cache ────────────────────────────────────────────────────────
cached_driver_path = None
cached_chrome_binary = None
driver_path_lock = threading.Lock()


def _find_chrome_binary():
    """Locate the Chrome (or Chromium-based) browser executable.

    Selenium's "cannot find Chrome binary" error happens when the browser is
    installed in a non-default location, so we probe the common install paths
    on each OS and fall back to whatever is on PATH.
    """
    candidates = []
    if sys.platform == 'win32':
        env_paths = [
            os.environ.get('PROGRAMFILES', r'C:\Program Files'),
            os.environ.get('PROGRAMFILES(X86)', r'C:\Program Files (x86)'),
            os.environ.get('LOCALAPPDATA', os.path.expanduser(r'~\AppData\Local')),
        ]
        for base in env_paths:
            if not base:
                continue
            candidates.append(os.path.join(base, 'Google', 'Chrome', 'Application', 'chrome.exe'))
            candidates.append(os.path.join(base, 'Google', 'Chrome Beta', 'Application', 'chrome.exe'))
            candidates.append(os.path.join(base, 'Chromium', 'Application', 'chrome.exe'))
            candidates.append(os.path.join(base, 'Microsoft', 'Edge', 'Application', 'msedge.exe'))
    elif sys.platform == 'darwin':
        candidates += [
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta',
            '/Applications/Chromium.app/Contents/MacOS/Chromium',
            os.path.expanduser('~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
        ]
    else:
        candidates += [
            '/usr/bin/google-chrome',
            '/usr/bin/google-chrome-stable',
            '/usr/bin/chromium',
            '/usr/bin/chromium-browser',
            '/snap/bin/chromium',
        ]

    for path in candidates:
        if path and os.path.isfile(path):
            return path

    # Last resort: PATH lookup
    for name in ('google-chrome', 'chrome', 'chromium', 'chromium-browser', 'chrome.exe', 'msedge.exe'):
        found = shutil.which(name)
        if found:
            return found
    return None


def get_chrome_binary():
    global cached_chrome_binary
    with driver_path_lock:
        if cached_chrome_binary is None:
            cached_chrome_binary = _find_chrome_binary() or ''
        return cached_chrome_binary or None


def _clear_macos_quarantine(path):
    """Remove macOS quarantine / provenance xattrs so Gatekeeper won't kill the binary."""
    if sys.platform != 'darwin':
        return
    try:
        import subprocess
        # Clear xattrs on the binary itself and its parent directory
        parent = os.path.dirname(path)
        subprocess.run(['xattr', '-cr', parent], capture_output=True, timeout=10)
        subprocess.run(['xattr', '-cr', path], capture_output=True, timeout=10)
    except Exception:
        pass


def get_driver_path():
    global cached_driver_path
    with driver_path_lock:
        if cached_driver_path is None:
            cached_driver_path = ChromeDriverManager().install()
            _clear_macos_quarantine(cached_driver_path)
        return cached_driver_path

# ─── Helpers ───────────────────────────────────────────────────────────────────
def add_log(source, message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    lock  = crawl_locks[source]
    state = crawl_states[source]
    with lock:
        state['logs'].append(f"[{timestamp}] {message}")
        state['log_sequence'] += 1


def _valid_source(source):
    return source in SOURCES


def _safe_quit(driver):
    if driver is None:
        return
    try:
        driver.quit()
    except Exception:
        pass


def _count_csv_rows(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return max(0, sum(1 for _ in f) - 1)
    except Exception:
        return 0


def _stop_requested(source):
    with crawl_locks[source]:
        return crawl_states[source]['stop_requested']


# ─── Unified Chrome driver factory ─────────────────────────────────────────────
if sys.platform == 'win32':
    DEFAULT_UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    )
else:
    DEFAULT_UA = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    )
_BASE_CHROME_ARGS = (
    "--headless=new", "--disable-gpu", "--window-size=1920,1080",
    "--no-sandbox", "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
)


class ChromeNotInstalledError(WebDriverException):
    """Raised when no Chrome/Chromium binary can be located on the system."""


def _create_chrome_driver(extra_args=None, prefs=None, page_load_strategy=None,
                          page_load_timeout=None, implicit_wait=None, user_agent=DEFAULT_UA):
    opts = Options()
    for arg in _BASE_CHROME_ARGS:
        opts.add_argument(arg)
    opts.add_argument(f"--user-agent={user_agent}")
    if extra_args:
        for arg in extra_args:
            opts.add_argument(arg)
    if prefs:
        opts.add_experimental_option("prefs", prefs)
    if page_load_strategy:
        opts.page_load_strategy = page_load_strategy

    chrome_binary = get_chrome_binary()
    if chrome_binary:
        opts.binary_location = chrome_binary
    elif sys.platform == 'win32':
        raise ChromeNotInstalledError(
            "Không tìm thấy trình duyệt Google Chrome trên máy. "
            "Vui lòng tải và cài đặt Chrome tại https://www.google.com/chrome/ "
            "rồi khởi động lại ứng dụng."
        )

    service = Service(get_driver_path())
    try:
        driver = webdriver.Chrome(service=service, options=opts)
    except WebDriverException as e:
        msg = str(e)
        if 'cannot find Chrome binary' in msg or 'binary not found' in msg.lower():
            raise ChromeNotInstalledError(
                "Không tìm thấy trình duyệt Google Chrome. "
                "Vui lòng cài đặt Chrome tại https://www.google.com/chrome/ "
                "rồi mở lại ứng dụng."
            ) from e
        raise
    if page_load_timeout is not None:
        driver.set_page_load_timeout(page_load_timeout)
    if implicit_wait is not None:
        driver.implicitly_wait(implicit_wait)
    return driver


# ══════════════════════════════════════════════════════════════════════════════
#  VINAPHONE CRAWLER
# ══════════════════════════════════════════════════════════════════════════════

# Selectors
SEL_INPUT          = "div#inapp-popup input"
SEL_PLAN_COMBOBOX  = "div#inapp-popup button[role='combobox'][data-slot='select-trigger']"
PLAN_TYPE_VALUES   = {"Trả trước": "21", "Trả sau": "20"}
SEL_PREFIX_BTN     = "div#inapp-popup div:nth-child(2) > div > div > button[type='button']"
SEL_PHONE_GRID     = "div#inapp-popup div[class*='grid-cols'] button"
SEL_NEXT_PAGE      = (
    r"#inapp-popup > div > div.w-full.max-w-\[1200px\].mx-auto > div.gap-6 > "
    r"div.w-full.sm\:max-w-\[758px\].max-w-\[359px\].mx-auto.bg-white"
    r".rounded-\[20px\].sm\:rounded-\[30px\].shadow-sm.p-4.sm\:p-6.md\:p-8.mb-7 > "
    r"div.space-y-3.sm\:space-y-4 > div.flex.justify-center.mt-6.sm\:mt-10 > "
    r"div > button:last-child"
)
PREFIX_TRA_SAU_ONLY   = {"091"}
VINAPHONE_PREFIX_ORDER = ["091", "094", "088", "081", "082", "083", "084", "085"]

# Parallel crawling for Vinaphone — conservative to avoid rate-limit
VINA_POOL_SIZE   = 2
VINA_MAX_WORKERS = 2

vina_driver_pool = None  # DriverPool instance (reset per run)


def _vina_create_driver():
    return _create_chrome_driver()


def _vina_extract_phones(driver):
    phones = []
    try:
        btns = driver.find_elements(By.CSS_SELECTOR, SEL_PHONE_GRID)
        for btn in btns:
            raw = btn.text.strip().split('\n')[0]
            cleaned = _RE_PHONE_CLEAN.sub('', raw)
            if _RE_PHONE_VALID.match(cleaned):
                phones.append(cleaned)
    except Exception as e:
        add_log('vinaphone', f"  [extract] {str(e)[:80]}")
    return phones


def _vina_click_plan_type(driver, wait, plan_label):
    from selenium.webdriver.common.keys import Keys
    target_value = PLAN_TYPE_VALUES.get(plan_label, "")
    add_log('vinaphone', f"  [plan] Mục tiêu: '{plan_label}' (value='{target_value}')")
    try:
        combos = driver.find_elements(By.CSS_SELECTOR, SEL_PLAN_COMBOBOX)
        plan_combo = None
        for c in combos:
            v = c.get_attribute("value") or ""
            if v in ("20", "21"):
                plan_combo = c
                break
        if plan_combo is None:
            for c in combos:
                if "trả" in c.text.strip().lower():
                    plan_combo = c
                    break
        if plan_combo is None:
            add_log('vinaphone', "  [plan] ❌ Không tìm được combobox loại hình")
            return False
        current_val = plan_combo.get_attribute("value") or ""
        if current_val == target_value:
            add_log('vinaphone', f"  [plan] ✅ Đã sẵn sàng '{plan_label}'")
            return True
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", plan_combo)
        time.sleep(0.2)
        driver.execute_script("arguments[0].click();", plan_combo)
        time.sleep(0.8 + random.uniform(0, 0.2))
        opts = driver.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option']")
        if not opts:
            opts = driver.find_elements(By.CSS_SELECTOR, "[role='option']")
        for opt in opts:
            opt_val  = opt.get_attribute("data-value") or ""
            opt_text = opt.text.strip()
            if opt_val == target_value or plan_label in opt_text:
                driver.execute_script("arguments[0].click();", opt)
                time.sleep(0.8)
                add_log('vinaphone', f"  [plan] ✅ Đã chọn '{opt_text}'")
                return True
        add_log('vinaphone', f"  [plan] ❌ Không tìm thấy option '{plan_label}'")
        try:
            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        except Exception:
            pass
        return False
    except Exception as e:
        add_log('vinaphone', f"  [plan] ❌ Lỗi: {str(e)[:100]}")
        return False


def _vina_select_prefix(driver, wait, prefix_name):
    from selenium.webdriver.common.keys import Keys
    try:
        combo_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, SEL_PREFIX_BTN)))
        driver.execute_script("arguments[0].click();", combo_btn)
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "[role='listbox']")))
        except TimeoutException:
            pass
        time.sleep(0.5 + random.uniform(0, 0.2))
        opts = driver.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option']")
        if not opts:
            opts = driver.find_elements(By.CSS_SELECTOR, "[role='option']")
        for opt in opts:
            if opt.text.strip() == prefix_name:
                driver.execute_script("arguments[0].click();", opt)
                time.sleep(0.6)
                add_log('vinaphone', f"  [2] Đã chọn đầu số: {prefix_name}")
                return True
        try:
            opt = driver.find_element(
                By.XPATH,
                f"//*[@role='listbox']//*[@role='option' and normalize-space(text())='{prefix_name}']"
            )
            driver.execute_script("arguments[0].click();", opt)
            time.sleep(0.6)
            return True
        except NoSuchElementException:
            pass
        try:
            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        except Exception:
            pass
        return False
    except (TimeoutException, NoSuchElementException):
        return False


def _vina_verify_badge(driver, prefix_name, plan_label):
    try:
        badges_els = driver.find_elements(By.CSS_SELECTOR, "div#inapp-popup div.flex.flex-wrap.gap-2 > div")
        badge_texts = [b.text.strip() for b in badges_els]
        badge_plan = ""; badge_prefix_val = ""
        for txt in badge_texts:
            tl = txt.lower()
            if "trả" in tl:
                badge_plan = txt
            elif any(p in txt for p in ["08", "09", "07"]):
                badge_prefix_val = txt
        if not badge_plan and badge_texts:
            badge_plan = badge_texts[0]
        if not badge_prefix_val and len(badge_texts) >= 2:
            badge_prefix_val = badge_texts[1]
        ok = True
        if plan_label not in badge_plan and badge_plan not in plan_label:
            ok = False
        if prefix_name not in badge_prefix_val and badge_prefix_val not in prefix_name:
            ok = False
        return ok
    except Exception:
        return True


def _vina_apply_plan_retry(driver, wait, plan_label, prefix_name, max_retries=3):
    for attempt in range(1, max_retries + 1):
        if not _vina_click_plan_type(driver, wait, plan_label):
            time.sleep(0.5)
            continue
        time.sleep(0.5)
        if _vina_verify_badge(driver, prefix_name, plan_label):
            return True
        time.sleep(0.8)
    return False


def _vina_input_and_search(driver, wait, pattern):
    from selenium.webdriver.common.keys import Keys
    from selenium.common.exceptions import ElementClickInterceptedException
    try:
        try:
            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        except Exception:
            pass
        time.sleep(0.5)
        inp = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, SEL_INPUT)))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", inp)
        time.sleep(0.3)
        driver.execute_script("arguments[0].click(); arguments[0].value = '';", inp)
        time.sleep(0.15)
        inp.send_keys(str(pattern))
        time.sleep(0.4 + random.uniform(0, 0.2))
        inp.send_keys(Keys.RETURN)
        add_log('vinaphone', f"  [4] Đã nhập & Enter: {pattern}")
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, SEL_PHONE_GRID))
            )
        except TimeoutException:
            add_log('vinaphone', "  [4] Grid chưa xuất hiện (có thể không có số)")
        time.sleep(0.5)
        return True
    except Exception as e:
        add_log('vinaphone', f"  [4] Lỗi ô tìm kiếm: {str(e)[:80]}")
        return False


def _vina_find_next_page(driver):
    def _is_disabled(btn):
        return (
            btn.get_attribute("disabled") is not None
            or btn.get_attribute("aria-disabled") == "true"
            or "disabled" in (btn.get_attribute("class") or "")
            or "opacity-50" in (btn.get_attribute("class") or "")
            or "cursor-not-allowed" in (btn.get_attribute("class") or "")
        )
    css_list = [
        ("CSS_COMPLEX",  SEL_NEXT_PAGE),
        ("CSS_ARIA",     "button[aria-label*='next' i], button[aria-label*='tiếp' i]"),
    ]
    xpath_list = [
        ("XPATH_ICON",
         "//div[@id='inapp-popup']//button["
         "normalize-space(.)='›' or normalize-space(.)='»' "
         "or normalize-space(.)='>' or normalize-space(.)='→'"
         "]"),
        ("XPATH_LAST",
         "//div[@id='inapp-popup']//*[count(.//button)>=3]//button[last()]"),
    ]
    for name, sel in css_list:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            return btn, _is_disabled(btn), name
        except NoSuchElementException:
            continue
    for name, xpath in xpath_list:
        try:
            btn = driver.find_element(By.XPATH, xpath)
            return btn, _is_disabled(btn), name
        except NoSuchElementException:
            continue
    return None, None, None


def _vina_collect_all_pages(driver):
    page_num = 0; all_phones = []; seen = set()
    prev_set = None; stuck = 0; MAX_STUCK = 3; PAGE_WAIT = 6
    while True:
        page_num += 1
        try:
            WebDriverWait(driver, PAGE_WAIT).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, SEL_PHONE_GRID)) > 0 or page_num > 1
            )
        except TimeoutException:
            pass
        time.sleep(0.5 + random.uniform(0, 0.2))
        page_phones = _vina_extract_phones(driver)
        page_set = frozenset(page_phones)
        if page_phones and page_set == prev_set:
            stuck += 1
            if stuck >= MAX_STUCK:
                add_log('vinaphone', f"  Pagination stuck – dừng tại trang {page_num}")
                break
        else:
            stuck = 0; prev_set = page_set
        new_count = 0
        for p in page_phones:
            if p not in seen:
                seen.add(p)
                all_phones.append(p)
                new_count += 1
        add_log('vinaphone', f"  Trang {page_num}: {new_count} mới / {len(page_phones)} tổng")
        if not page_phones:
            break
        next_btn, is_disabled, via = _vina_find_next_page(driver)
        if next_btn is None:
            break
        if is_disabled:
            add_log('vinaphone', f"  Trang cuối: {page_num}")
            break
        prev_first = page_phones[0] if page_phones else None
        driver.execute_script("arguments[0].click();", next_btn)
        if prev_first:
            try:
                WebDriverWait(driver, PAGE_WAIT).until(
                    lambda d: (
                        (els := d.find_elements(By.CSS_SELECTOR, SEL_PHONE_GRID))
                        and len(els) > 0
                        and els[0].text.strip().split('\n')[0].replace(' ', '') != prev_first
                    )
                )
            except TimeoutException:
                time.sleep(1.0)
        else:
            time.sleep(1.5)
    return all_phones, page_num


def _vina_crawl_pattern(driver, wait, pattern, prefixes, allowed_plans):
    found_numbers = []; seen = set()
    try:
        for prefix_name in prefixes:
            if prefix_name in PREFIX_TRA_SAU_ONLY:
                active_plans = ["Trả sau"]
            else:
                active_plans = [p for p in ["Trả trước", "Trả sau"] if p in allowed_plans]
            if not active_plans:
                continue
            for plan_label in active_plans:
                try:
                    add_log('vinaphone', f"▶ {pattern} / {prefix_name} / {plan_label}")
                    driver.get("https://digishop.vnpt.vn/sim-so?tab=c320")
                    time.sleep(2.5 + random.uniform(0, 0.8))
                    if not _vina_select_prefix(driver, wait, prefix_name):
                        continue
                    time.sleep(0.6 + random.uniform(0, 0.2))
                    if not _vina_apply_plan_retry(driver, wait, plan_label, prefix_name):
                        continue
                    if not _vina_input_and_search(driver, wait, pattern):
                        continue
                    phones, pages = _vina_collect_all_pages(driver)
                    new_count = 0
                    for ph in phones:
                        if ph not in seen:
                            seen.add(ph); found_numbers.append(ph); new_count += 1
                    add_log('vinaphone', f"✓ {prefix_name}/{plan_label} & {pattern}: {new_count} số mới / {pages} trang")
                except Exception as e:
                    add_log('vinaphone', f"Lỗi {prefix_name}/{plan_label}: {str(e)[:120]}")
    except Exception as e:
        add_log('vinaphone', f"Lỗi chung: {str(e)[:120]}")
    return found_numbers


def _vina_pattern_worker(pattern, prefixes, allowed_plans):
    """Process one pattern using a driver from the shared Vinaphone pool."""
    global vina_driver_pool
    if _stop_requested('vinaphone'):
        return []
    driver = None
    try:
        driver = vina_driver_pool.get_driver() if vina_driver_pool else _vina_create_driver()
        wait = WebDriverWait(driver, 10)
        return _vina_crawl_pattern(driver, wait, pattern, prefixes, allowed_plans)
    except InvalidSessionIdException:
        add_log('vinaphone', f"⚠️ Session hết hạn ở pattern {pattern} – driver sẽ được pool thay thế")
        _safe_quit(driver)
        driver = None
        return []
    except Exception as e:
        add_log('vinaphone', f"Lỗi pattern {pattern}: {str(e)[:120]}")
        return []
    finally:
        if driver and vina_driver_pool:
            vina_driver_pool.release_driver(driver)
        else:
            _safe_quit(driver)


def run_crawl_vinaphone(patterns, prefixes, plan_types=None):
    global vina_driver_pool
    source = 'vinaphone'
    allowed_plans = plan_types if plan_types else ["Trả trước", "Trả sau"]
    prefixes_sorted = [p for p in VINAPHONE_PREFIX_ORDER if p in prefixes]
    prefixes_sorted += [p for p in prefixes if p not in VINAPHONE_PREFIX_ORDER]
    prefixes = prefixes_sorted

    state = crawl_states[source]; lock = crawl_locks[source]
    with lock:
        state.update(_make_state())
        state['is_running'] = True
        state['total'] = len(patterns)

    add_log(source, f"🚀 Bắt đầu crawl {len(patterns)} patterns ({VINA_MAX_WORKERS} worker song song)")
    add_log(source, f"📶 Đầu số: {' → '.join(prefixes)}")
    add_log(source, f"🎯 Loại hình: {', '.join(allowed_plans)}")

    try:
        get_driver_path()
        add_log(source, "ChromeDriver sẵn sàng!")
        vina_driver_pool = DriverPool(VINA_POOL_SIZE, _vina_create_driver, 'vinaphone')
        vina_driver_pool.initialize()

        all_results = []
        seen_global = set()
        completed = 0

        with ThreadPoolExecutor(max_workers=VINA_MAX_WORKERS) as executor:
            future_map = {
                executor.submit(_vina_pattern_worker, p, prefixes, allowed_plans): p
                for p in patterns
            }
            for future in as_completed(future_map):
                if _stop_requested(source):
                    break
                if not is_trial_valid():
                    with lock:
                        state['stop_requested'] = True
                    add_log(source, "🛑 Hết thời gian dùng thử. Đã ép dừng.")
                    break

                pat = future_map[future]
                completed += 1
                try:
                    found = future.result()
                    new_count = 0
                    for ph in found:
                        if ph not in seen_global:
                            seen_global.add(ph)
                            all_results.append(ph)
                            new_count += 1
                    with lock:
                        state['progress'] = completed
                        state['found_count'] = len(all_results)
                        state['current_pattern'] = pat
                    add_log(source, f"[{completed}/{len(patterns)}] ✓ {pat}: +{new_count} số")
                except Exception as e:
                    add_log(source, f"✗ Lỗi pattern {pat}: {str(e)[:120]}")

        if all_results:
            out = os.path.join(RESULTS_DIR, RESULT_FILES[source])
            pd.DataFrame({'Số điện thoại': all_results}).to_csv(out, index=False)
            add_log(source, f"💾 Đã lưu {len(all_results)} số!")
        add_log(source, f"🎉 HOÀN THÀNH! Tổng: {len(all_results)}")
    except Exception as e:
        with lock: state['error'] = str(e)
        add_log(source, f"❌ LỖI: {str(e)}")
    finally:
        if vina_driver_pool:
            add_log(source, "🔧 Đang đóng Driver Pool...")
            vina_driver_pool.shutdown()
            vina_driver_pool = None
        with lock: state['is_running'] = False


# ══════════════════════════════════════════════════════════════════════════════
#  MOBIFONE CRAWLER
# ══════════════════════════════════════════════════════════════════════════════

MOBI_URL          = "https://chonso.mobifone.vn/so-dep"
MOBI_POOL_SIZE    = 2
MOBI_MAX_WORKERS  = 2

mobi_driver_pool = None  # DriverPool instance (reset per run)


MOBI_SEARCH_INPUT_SELECTORS = (
    "div[id^='nz-tabs-'][id$='-tab-0'] input",
    "nz-tabset input[type='text']",
    "nz-tabset input",
    ".ant-tabs-tabpane-active input",
    "input[placeholder*='nhập' i]",
    "input[placeholder*='tìm' i]",
    "input[type='search']",
    "input[type='text']",
)

MOBI_ROW_SELECTOR        = "tr:nth-child(n+2) > td:nth-child(1) > span"
MOBI_FIRST_ROW_SELECTOR  = "tr:nth-child(2) > td:nth-child(1) > span"


def _mobi_create_driver():
    """Tuned Chrome driver: images off, eager load, short waits — then preload Mobifone page."""
    driver = _create_chrome_driver(
        extra_args=[
            "--disable-extensions", "--disable-infobars",
            "--blink-settings=imagesEnabled=false", "--disable-notifications",
            "--disable-logging", "--disable-background-networking",
            "--disable-default-apps", "--disable-sync", "--disable-translate",
            "--metrics-recording-only", "--mute-audio", "--no-first-run",
        ],
        prefs={
            "profile.managed_default_content_settings.images": 2,
            "profile.default_content_setting_values.notifications": 2,
            "profile.managed_default_content_settings.plugins": 2,
            "profile.managed_default_content_settings.popups": 2,
        },
        page_load_strategy='eager',
        page_load_timeout=25,
        implicit_wait=1,
    )
    try:
        driver.get(MOBI_URL)
        WebDriverWait(driver, 20).until(
            lambda d: any(
                d.find_elements(By.CSS_SELECTOR, sel)
                for sel in MOBI_SEARCH_INPUT_SELECTORS
            )
        )
    except Exception:
        pass
    return driver


def _mobi_find_search_input(wait):
    """Try multiple selectors to find the Mobifone search input."""
    last_err = None
    for sel in MOBI_SEARCH_INPUT_SELECTORS:
        try:
            el = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))
            if el.is_displayed():
                return el, sel
        except TimeoutException as e:
            last_err = e
            continue
        except Exception as e:
            last_err = e
            continue
    if last_err:
        raise last_err
    raise NoSuchElementException("Mobifone search input not found")


def _mobi_find_next_button(driver):
    """Return (btn, is_disabled, via_name) or (None, None, None) using a chain of fallbacks."""
    selectors = [
        ("CSS_DEEP",
         "body > app-root > app-layouts > main > div > app-manage-select-number > "
         "app-select-number > div.filter-table-fm > div:nth-child(2) > "
         "app-table-common > app-pagination > div > button:nth-child(7)"),
        ("CSS_ARIA", "app-pagination button[aria-label*='next' i]"),
        ("CSS_PAGINATION_LAST", "app-pagination button:last-child"),
    ]
    for name, sel in selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            cls = btn.get_attribute("class") or ""
            is_disabled = (
                btn.get_attribute("disabled") is not None
                or "disabled" in cls
                or not btn.is_enabled()
            )
            return btn, is_disabled, name
        except NoSuchElementException:
            continue
    return None, None, None


def _mobi_submit_search(driver, wait, pattern):
    """Type pattern into search box and submit. Returns True if results page is ready."""
    for attempt in range(1, 3):
        try:
            search_box, _sel_used = _mobi_find_search_input(wait)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", search_box)
            try:
                search_box.click()
            except (ElementNotInteractableException, ElementClickInterceptedException):
                driver.execute_script("arguments[0].click();", search_box)
            driver.execute_script("arguments[0].value = '';", search_box)
            try:
                search_box.clear()
            except Exception:
                pass
            search_box.send_keys(str(pattern))
            search_box.send_keys(Keys.RETURN)
            try:
                WebDriverWait(driver, 6).until(lambda d: (
                    len(d.find_elements(By.CSS_SELECTOR, MOBI_FIRST_ROW_SELECTOR)) > 0
                    or len(d.find_elements(By.CSS_SELECTOR, ".ant-empty, .no-data")) > 0
                ))
            except TimeoutException:
                pass
            return True
        except InvalidSessionIdException:
            raise
        except (TimeoutException, NoSuchElementException,
                StaleElementReferenceException, ElementNotInteractableException,
                ElementClickInterceptedException, WebDriverException) as e:
            err_msg = (str(e).strip().split('\n')[0])[:120] or "(empty)"
            add_log('mobifone', f"⚠️ Lỗi nhập pattern {pattern} (lần {attempt}, {type(e).__name__}): {err_msg}")
            if attempt == 1:
                try:
                    driver.get(MOBI_URL)
                    WebDriverWait(driver, 15).until(
                        lambda d: any(
                            d.find_elements(By.CSS_SELECTOR, sel)
                            for sel in MOBI_SEARCH_INPUT_SELECTORS
                        )
                    )
                except WebDriverException:
                    return False
    return False


def _mobi_extract_page(driver):
    """Batch-extract all phone-number rows on the current page in a single CDP call."""
    try:
        spans = driver.find_elements(By.CSS_SELECTOR, MOBI_ROW_SELECTOR)
    except WebDriverException:
        return [], None
    phones = []
    first_phone = None
    for span in spans:
        try:
            text = span.text.strip()
        except StaleElementReferenceException:
            continue
        if not text:
            continue
        if first_phone is None:
            first_phone = text
        phones.append(text)
    return phones, first_phone


def _mobi_crawl_pattern(driver, wait, pattern):
    """Search one pattern, paginate, return unique phone numbers."""
    if not _mobi_submit_search(driver, wait, pattern):
        return []

    if not driver.find_elements(By.CSS_SELECTOR, MOBI_FIRST_ROW_SELECTOR):
        return []

    found = []
    seen_local = set()
    page_number = 1
    previous_first = None
    consecutive_same = 0

    while True:
        if _stop_requested('mobifone'):
            break

        page_phones, first_this_page = _mobi_extract_page(driver)
        new_count = 0
        for ph in page_phones:
            if ph not in seen_local:
                seen_local.add(ph)
                found.append(ph)
                new_count += 1

        if first_this_page == previous_first:
            consecutive_same += 1
            if consecutive_same >= 3:
                break
        else:
            consecutive_same = 0
        previous_first = first_this_page

        next_btn, is_disabled, _via = _mobi_find_next_button(driver)
        if next_btn is None or is_disabled:
            break

        try:
            driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
            prev_text = first_this_page
            driver.execute_script("arguments[0].click();", next_btn)
            if prev_text:
                try:
                    WebDriverWait(driver, 6).until(lambda d: (
                        (els := d.find_elements(By.CSS_SELECTOR, MOBI_FIRST_ROW_SELECTOR))
                        and els[0].text.strip() != prev_text
                    ))
                except TimeoutException:
                    time.sleep(0.4)
            else:
                time.sleep(0.4)
            page_number += 1
        except StaleElementReferenceException:
            time.sleep(0.3)
            continue
        except Exception as e:
            add_log('mobifone', f"Lỗi click trang: {str(e)[:50]}")
            break

    if found:
        add_log('mobifone', f"  ↳ {pattern}: {len(found)} số / {page_number} trang")
    return found


def _mobi_pattern_worker(pattern):
    """Pool worker: take a driver, crawl one pattern, release driver."""
    global mobi_driver_pool
    if _stop_requested('mobifone'):
        return []
    driver = None
    try:
        driver = mobi_driver_pool.get_driver() if mobi_driver_pool else _mobi_create_driver()
        wait = WebDriverWait(driver, 15)
        return _mobi_crawl_pattern(driver, wait, pattern)
    except InvalidSessionIdException:
        add_log('mobifone', f"⚠️ Session hết hạn ở pattern {pattern} – driver sẽ được pool thay thế")
        _safe_quit(driver)
        driver = None
        return []
    except Exception as e:
        add_log('mobifone', f"✗ Lỗi pattern {pattern}: {str(e)[:120]}")
        return []
    finally:
        if driver and mobi_driver_pool:
            mobi_driver_pool.release_driver(driver)
        else:
            _safe_quit(driver)


def run_crawl_mobifone(patterns):
    global mobi_driver_pool
    source = 'mobifone'
    state = crawl_states[source]; lock = crawl_locks[source]
    with lock:
        state.update(_make_state(source))
        state['is_running'] = True
        state['total'] = len(patterns)

    add_log(source, f"🚀 Bắt đầu crawl {len(patterns)} patterns từ Mobifone ({MOBI_MAX_WORKERS} worker song song)")

    try:
        get_driver_path()
        add_log(source, "✅ ChromeDriver sẵn sàng!")
        mobi_driver_pool = DriverPool(MOBI_POOL_SIZE, _mobi_create_driver, 'mobifone')
        mobi_driver_pool.initialize()

        all_results = []
        seen_global = set()
        completed = 0

        with ThreadPoolExecutor(max_workers=MOBI_MAX_WORKERS) as executor:
            future_map = {
                executor.submit(_mobi_pattern_worker, p): p for p in patterns
            }
            for future in as_completed(future_map):
                if _stop_requested(source):
                    break
                if not is_trial_valid():
                    with lock:
                        state['stop_requested'] = True
                    add_log(source, "🛑 Hết thời gian dùng thử (3 phút). Đã ép dừng.")
                    break

                pat = future_map[future]
                completed += 1
                try:
                    found = future.result()
                    new_count = 0
                    for ph in found:
                        if ph not in seen_global:
                            seen_global.add(ph)
                            all_results.append(ph)
                            new_count += 1
                    with lock:
                        state['progress'] = completed
                        state['found_count'] = len(all_results)
                        state['current_pattern'] = pat
                    add_log(source, f"[{completed}/{len(patterns)}] ✓ {pat}: +{new_count} số")
                except Exception as e:
                    add_log(source, f"✗ Lỗi pattern {pat}: {str(e)[:120]}")

        if all_results:
            out = os.path.join(RESULTS_DIR, RESULT_FILES[source])
            pd.DataFrame({'Số điện thoại': all_results}).to_csv(out, index=False)
            add_log(source, f"💾 Đã lưu {len(all_results)} số!")
        add_log(source, f"🎉 HOÀN THÀNH! Tổng: {len(all_results)}")
    except Exception as e:
        with lock: state['error'] = str(e)
        add_log(source, f"❌ LỖI: {str(e)}")
    finally:
        if mobi_driver_pool:
            add_log(source, "🔧 Đang đóng Driver Pool...")
            mobi_driver_pool.shutdown()
            mobi_driver_pool = None
        with lock: state['is_running'] = False


# ══════════════════════════════════════════════════════════════════════════════
#  SIMTHANGLONG CRAWLER
# ══════════════════════════════════════════════════════════════════════════════

STL_POOL_SIZE    = 3
STL_MAX_WORKERS  = 3
STL_MAX_RETRIES  = 3
STL_SMART_WAIT   = 5
STL_EMPTY_THRESH = 3

stl_driver_pool = None  # DriverPool instance (reset per run)


class DriverPool:
    def __init__(self, pool_size, factory, source):
        self.pool_size = pool_size
        self.factory = factory
        self.source = source
        self.available = queue.Queue()
        self.all_drivers = []
        self.lock = threading.Lock()
        self._initialized = False

    def initialize(self):
        if self._initialized: return
        add_log(self.source, f"🔧 Đang khởi tạo {self.pool_size} browser instances...")
        for i in range(self.pool_size):
            try:
                d = self.factory()
                self.available.put(d)
                self.all_drivers.append(d)
                add_log(self.source, f"  ✓ Browser {i+1}/{self.pool_size} sẵn sàng")
            except Exception as e:
                add_log(self.source, f"  ✗ Lỗi tạo browser {i+1}: {str(e)}")
        self._initialized = True

    def get_driver(self, timeout=30):
        try:
            d = self.available.get(timeout=timeout)
            try:
                d.current_url  # raise nếu session đã chết
                return d
            except (InvalidSessionIdException, WebDriverException):
                _safe_quit(d)
                new_d = self.factory()
                with self.lock:
                    if d in self.all_drivers: self.all_drivers.remove(d)
                    self.all_drivers.append(new_d)
                return new_d
        except queue.Empty:
            return self.factory()

    def release_driver(self, driver):
        if driver:
            try:
                driver.delete_all_cookies()
                self.available.put(driver)
            except Exception:
                _safe_quit(driver)
                try:
                    new_d = self.factory()
                    self.available.put(new_d)
                    with self.lock:
                        if driver in self.all_drivers: self.all_drivers.remove(driver)
                        self.all_drivers.append(new_d)
                except Exception:
                    pass

    def shutdown(self):
        for d in self.all_drivers:
            _safe_quit(d)
        self.all_drivers.clear()
        self._initialized = False
        while not self.available.empty():
            try: self.available.get_nowait()
            except queue.Empty: break


def _stl_create_driver():
    return _create_chrome_driver(
        extra_args=[
            "--disable-extensions", "--disable-infobars",
            "--blink-settings=imagesEnabled=false", "--disable-notifications",
            "--disable-logging", "--disable-background-networking",
            "--disable-default-apps", "--disable-sync", "--disable-translate",
            "--metrics-recording-only", "--mute-audio", "--no-first-run",
        ],
        prefs={
            "profile.managed_default_content_settings.images": 2,
            "profile.default_content_setting_values.notifications": 2,
            "profile.managed_default_content_settings.plugins": 2,
            "profile.managed_default_content_settings.popups": 2,
        },
        page_load_strategy='eager',
        page_load_timeout=20,
        implicit_wait=1,
    )


def _stl_extract_phones(driver):
    try:
        phones = []
        links = driver.find_elements(By.CSS_SELECTOR, 'main#contents tr > td.simso > a')
        for link in links:
            number = link.get_attribute('title')
            if number:
                number = number.strip()
            else:
                number = link.text.strip()
            if number:
                phones.append(number)
        if not phones:
            cells = driver.find_elements(By.CSS_SELECTOR, 'main#contents tr > td.simso')
            for cell in cells:
                n = cell.text.strip()
                if n: phones.append(n)
        return phones
    except Exception:
        return []


def _stl_search_url(driver, search_url):
    try:
        add_log('simthanglong', f"  Đang truy cập: {search_url}")
        driver.get(search_url)
        try:
            WebDriverWait(driver, STL_SMART_WAIT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents'))
            )
        except TimeoutException:
            time.sleep(1)
    except Exception as e:
        add_log('simthanglong', f"  Lỗi truy cập URL: {str(e)}")
        try:
            driver.refresh(); time.sleep(1)
        except: return [], 0, 0

    try:
        total_count = 0
        try:
            el = WebDriverWait(driver, STL_SMART_WAIT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents div.page-title-block > span'))
            )
            result_text = el.text.strip()
            if result_text:
                add_log('simthanglong', f"◉ {search_url.split('/')[-1]}: {result_text}")
                nums = re.findall(r'\d+', result_text)
                if nums: total_count = int(nums[0])
        except (TimeoutException, Exception):
            pass

        all_phones = []
        current_page = 1
        page_phones = _stl_extract_phones(driver)
        all_phones.extend(page_phones)
        add_log('simthanglong', f"  Trang 1: {len(page_phones)} số")

        consecutive_empty = 0
        while True:
            if _stop_requested('simthanglong'):
                break
            current_page += 1
            next_url = f"{search_url}?p={current_page}"
            try:
                driver.get(next_url)
                try:
                    WebDriverWait(driver, STL_SMART_WAIT).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents'))
                    )
                except TimeoutException:
                    time.sleep(0.5)
                page_phones = _stl_extract_phones(driver)
                if page_phones:
                    all_phones.extend(page_phones)
                    add_log('simthanglong', f"  Trang {current_page}: {len(page_phones)} số")
                    consecutive_empty = 0
                else:
                    consecutive_empty += 1
                    if consecutive_empty >= STL_EMPTY_THRESH:
                        break
            except Exception as e:
                consecutive_empty += 1
                if consecutive_empty >= STL_EMPTY_THRESH: break
        return all_phones, total_count, current_page
    except Exception as e:
        add_log('simthanglong', f"✗ Lỗi: {str(e)}")
        return [], 0, 0


def _stl_search_with_retry(driver, search_pattern):
    search_url = f"https://simthanglong.vn/tim-sim/{search_pattern}.html"
    for attempt in range(STL_MAX_RETRIES):
        try:
            result = _stl_search_url(driver, search_url)
            if result[0]: return result
            elif attempt < STL_MAX_RETRIES - 1:
                time.sleep(0.5)
                driver.refresh()
        except Exception as e:
            if attempt < STL_MAX_RETRIES - 1:
                time.sleep(1)
    return [], 0, 0


def _stl_crawl_pattern(pattern, prefixes=None):
    global stl_driver_pool
    if _stop_requested('simthanglong'):
        return []
    driver = None; found = set()
    try:
        driver = stl_driver_pool.get_driver() if stl_driver_pool else _stl_create_driver()
        if prefixes and len(prefixes) > 0:
            for prefix in prefixes:
                if _stop_requested('simthanglong'):
                    break
                search_pattern = (
                    f"{prefix}*{pattern}" if '*' not in prefix and '*' not in pattern
                    else f"{prefix}{pattern}"
                )
                add_log('simthanglong', f"🔍 Tìm kiếm: {search_pattern}")
                phones, _, pages = _stl_search_with_retry(driver, search_pattern)
                for ph in phones:
                    clean = ph.replace('.', '').replace(' ', '').replace('-', '')
                    if clean: found.add(clean)
                if phones:
                    add_log('simthanglong', f"✓ {search_pattern}: {len(phones)} số từ {pages} trang")
        else:
            phones, _, pages = _stl_search_with_retry(driver, pattern)
            for ph in phones:
                clean = ph.replace('.', '').replace(' ', '').replace('-', '')
                if clean: found.add(clean)
            if phones:
                add_log('simthanglong', f"✓ {pattern}: {len(phones)} số từ {pages} trang")
        if not found:
            add_log('simthanglong', f"✗ {pattern}: Không tìm thấy số")
    except Exception as e:
        add_log('simthanglong', f"✗ Lỗi xử lý {pattern}: {str(e)}")
    finally:
        if driver and stl_driver_pool:
            stl_driver_pool.release_driver(driver)
        else:
            _safe_quit(driver)
    return list(found)


def run_crawl_simthanglong(patterns, prefixes=None):
    global stl_driver_pool
    source = 'simthanglong'
    state = crawl_states[source]; lock = crawl_locks[source]
    with lock:
        state.update(_make_state(source))
        state['is_running'] = True
        state['total'] = len(patterns)

    add_log(source, f"🚀 Bắt đầu crawl {len(patterns)} patterns từ Simthanglong.vn")
    add_log(source, f"⚡ Parallel Crawling ({STL_MAX_WORKERS} workers)")
    if prefixes:
        add_log(source, f"🔢 Đầu số: {', '.join(prefixes)}")

    try:
        get_driver_path()
        add_log(source, "✅ ChromeDriver sẵn sàng!")
        stl_driver_pool = DriverPool(STL_POOL_SIZE, _stl_create_driver, 'simthanglong')
        stl_driver_pool.initialize()

        all_results = set(); completed = 0
        worker_args = [(p, prefixes, i+1, len(patterns)) for i, p in enumerate(patterns)]

        add_log(source, f"🔄 Bắt đầu crawl song song...")
        def _stl_worker(args):
                if _stop_requested('simthanglong'): return set()
                pattern_w, prefixes_w, idx, total = args
                with crawl_locks['simthanglong']:
                    crawl_states['simthanglong']['current_pattern'] = pattern_w
                add_log('simthanglong', f"▶ [{idx}/{total}] Đang xử lý: {pattern_w}")
                return _stl_crawl_pattern(pattern_w, prefixes_w)

        with ThreadPoolExecutor(max_workers=STL_MAX_WORKERS) as executor:
            future_map = {
                executor.submit(_stl_worker, args): args[0]
                for args in worker_args
            }
            for future in as_completed(future_map):
                if not is_trial_valid():
                    with crawl_locks['simthanglong']:
                        crawl_states['simthanglong']['stop_requested'] = True
                    add_log('simthanglong', "🛑 Hết thời gian dùng thử (3 phút). Đã ép dừng.")
                
                pat = future_map[future]
                completed += 1
                try:
                    found = future.result()
                    for ph in found: all_results.add(ph)
                    with lock:
                        state['progress'] = completed
                        state['found_count'] = len(all_results)
                except Exception as e:
                    add_log(source, f"✗ Lỗi pattern {pat}: {str(e)}")

        final = list(all_results)
        if final:
            out = os.path.join(RESULTS_DIR, RESULT_FILES[source])
            pd.DataFrame({'Số điện thoại': final}).to_csv(out, index=False)
            add_log(source, f"💾 Đã lưu {len(final)} số!")
        add_log(source, f"🎉 HOÀN THÀNH! Tổng: {len(final)}")
    except Exception as e:
        with lock: state['error'] = str(e)
        add_log(source, f"❌ LỖI: {str(e)}")
    finally:
        if stl_driver_pool:
            add_log(source, "🔧 Đang đóng Driver Pool...")
            stl_driver_pool.shutdown()
            stl_driver_pool = None
        with lock: state['is_running'] = False


# ══════════════════════════════════════════════════════════════════════════════
#  CHECK – Kiểm tra số trên simthanglong.vn (requests + BeautifulSoup)
# ══════════════════════════════════════════════════════════════════════════════

CHECK_DEFAULT_CONCURRENCY = 20
CHECK_DEFAULT_BATCH_SIZE  = 50
CHECK_TIMEOUT             = 3
CHECK_RETRY               = 1

_CHECK_USER_AGENTS = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
)

_check_session = requests.Session()
_check_session.mount('https://', requests.adapters.HTTPAdapter(
    pool_connections=50, pool_maxsize=50, max_retries=0
))
_check_session.mount('http://', requests.adapters.HTTPAdapter(
    pool_connections=50, pool_maxsize=50, max_retries=0
))


def _check_one_phone(phone_number):
    """Check a single number on simthanglong.vn. Returns dict with phone/price/status/success."""
    url = f"https://simthanglong.vn/{phone_number}"
    headers = {
        'User-Agent': random.choice(_CHECK_USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
    }
    for _ in range(CHECK_RETRY):
        try:
            resp = _check_session.get(url, headers=headers, timeout=CHECK_TIMEOUT)
            if resp.status_code == 404:
                return {"phone": phone_number, "price": "Không có", "status": "Không tồn tại", "success": True}
            if resp.status_code == 429:
                time.sleep(1); continue
            if resp.status_code != 200:
                continue

            html = resp.text

            # Fast pre-check on raw HTML title before paying for full DOM parse
            tm = re.search(r'<title[^>]*>([^<]*)</title>', html, re.IGNORECASE)
            title_text = tm.group(1) if tm else ""
            if phone_number not in title_text and phone_number.lstrip('0') not in title_text:
                return {"phone": phone_number, "price": "Không có", "status": "Không tồn tại", "success": True}

            soup = BeautifulSoup(html, _BS_PARSER)

            if soup.select_one("form#formOrder"):
                price = "N/A"
                pe = soup.select_one("div#price-value")
                if pe:
                    price = pe.text.strip()
                else:
                    m = _RE_PRICE_VND.search(html)
                    if m: price = m.group(0)
                return {"phone": phone_number, "price": price, "status": "Tồn tại", "success": True}

            if soup.select_one("section.sim-da-ban") or soup.select_one(".sim-da-ban"):
                return {"phone": phone_number, "price": "Đã bán", "status": "Đã bán", "success": True}

            main = soup.select_one("main#contents")
            if main:
                mtext = main.get_text().lower()
                if "đã bán" in mtext or "sim đã bán" in mtext:
                    return {"phone": phone_number, "price": "Đã bán", "status": "Đã bán", "success": True}

            if "₫" in html:
                return {"phone": phone_number, "price": "Có giá", "status": "Tồn tại", "success": True}
            return {"phone": phone_number, "price": "N/A", "status": "Không xác định", "success": True}
        except Exception:
            continue
    return {"phone": phone_number, "price": "Lỗi", "status": "Lỗi", "success": False}


def _check_process_batch(batch, concurrency):
    results = []
    exists = sold = errors = 0
    source = 'check'
    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        future_map = {ex.submit(_check_one_phone, ph): ph for ph in batch}
        done, not_done = futures_wait(future_map.keys(), timeout=60, return_when=ALL_COMPLETED)
        for fut in done:
            phone = future_map[fut]
            try:
                r = fut.result(timeout=1)
            except Exception as e:
                r = {"phone": phone, "price": f"Lỗi: {e}", "status": "Lỗi", "success": False}
            results.append(r)
            status = r['status']
            if status == "Tồn tại":
                exists += 1
                add_log(source, f"✅ {phone} - {status} ({r['price']})")
            elif status == "Đã bán":
                sold += 1
                add_log(source, f"❌ {phone} - {status}")
            elif status == "Lỗi":
                errors += 1
                add_log(source, f"⚠️ {phone} - {status}")
            else:
                add_log(source, f"❓ {phone} - {status}")
        for fut in not_done:
            phone = future_map[fut]
            fut.cancel()
            results.append({"phone": phone, "price": "Timeout", "status": "Lỗi", "success": False})
            errors += 1
            add_log(source, f"⏰ {phone} - Timeout")

    # Batched state update
    state = crawl_states[source]; lock = crawl_locks[source]
    with lock:
        state['progress'] += len(results)
        state['exists_count'] += exists
        state['sold_count'] += sold
        state['error_count'] += errors
        if batch:
            state['current_phone'] = batch[-1]
    return results


def run_check_phones(phones, only_existing=True, concurrency=CHECK_DEFAULT_CONCURRENCY,
                     batch_size=CHECK_DEFAULT_BATCH_SIZE):
    source = 'check'
    state = crawl_states[source]; lock = crawl_locks[source]
    with lock:
        state.update(_make_state(source))
        state['is_running'] = True
        state['total'] = len(phones)

    add_log(source, f"🔍 Bắt đầu kiểm tra {len(phones)} số (concurrency={concurrency}, batch={batch_size})")
    all_results = []
    try:
        total = len(phones)
        batch_count = (total + batch_size - 1) // batch_size
        for bi in range(batch_count):
            with lock:
                if state['stop_requested']:
                    add_log(source, "🛑 Đã dừng theo yêu cầu")
                    break
                if not is_trial_valid():
                    state['stop_requested'] = True
                    add_log(source, "🛑 Hết thời gian dùng thử (3 phút). Đã ép dừng.")
                    break
            start = bi * batch_size
            batch = phones[start:start + batch_size]
            add_log(source, f"📦 Batch {bi+1}/{batch_count} (số {start+1}–{start+len(batch)})")
            all_results.extend(_check_process_batch(batch, concurrency))

        # Filter + save
        if only_existing:
            to_save = [r for r in all_results if r.get('status') == "Tồn tại"]
        else:
            to_save = all_results

        out = os.path.join(RESULTS_DIR, RESULT_FILES[source])
        if to_save:
            df = pd.DataFrame([
                {"Số điện thoại": r["phone"], "Giá bán": r["price"], "Trạng thái": r["status"]}
                for r in to_save
            ])
            df.to_csv(out, index=False, encoding='utf-8-sig', quoting=csv.QUOTE_ALL)
            add_log(source, f"💾 Đã lưu {len(to_save)} số → {RESULT_FILES[source]}")

        with lock:
            state['results'] = to_save[-200:]
        add_log(source, (
            f"✅ Hoàn thành! Tồn tại: {state['exists_count']}, "
            f"Đã bán: {state['sold_count']}, Lỗi: {state['error_count']}"
        ))
    except Exception as e:
        with lock: state['error'] = str(e)
        add_log(source, f"❌ LỖI: {str(e)}")
    finally:
        with lock: state['is_running'] = False


# ══════════════════════════════════════════════════════════════════════════════
#  FLASK ROUTES – Unified
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    if not is_trial_valid():
        return jsonify({'error': 'Hết thời gian dùng thử (3 phút). Vui lòng tắt và mở lại phần mềm để tiếp tục, hoặc nhập License Key để sử dụng không giới hạn.'}), 403

    source = request.args.get('source', 'vinaphone')
    if not _valid_source(source):
        return jsonify({'error': f'Nguồn không hợp lệ: {source}'}), 400
    if 'file' not in request.files:
        return jsonify({'error': 'Không có file được gửi lên'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Không có file được chọn'}), 400
    if not file.filename.lower().endswith('.csv'):
        return jsonify({'error': 'Chỉ hỗ trợ file CSV'}), 400

    # Read with encoding fallback (handles UTF-8 BOM and legacy encodings)
    raw = file.read()
    content = None
    for enc in ('utf-8-sig', 'utf-8', 'latin-1', 'cp1252'):
        try:
            content = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        return jsonify({'error': 'Không thể đọc file – encoding không hỗ trợ'}), 400

    # Persist for audit/debug
    filepath = os.path.join(UPLOAD_DIR, f'{source}_input.csv')
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
    except Exception:
        pass

    try:
        df = pd.read_csv(StringIO(content), dtype=str)
        if df.empty:
            return jsonify({'error': 'File CSV rỗng'}), 400

        if source == 'check':
            phone_col = None
            for col in ('Số điện thoại', 'Phone', 'phone', 'SDT', 'sdt', 'so_dien_thoai', 'mobile'):
                if col in df.columns:
                    phone_col = col; break
            if phone_col is None:
                phone_col = df.columns[0]
            phones = df[phone_col].astype(str).str.strip().tolist()
            phones = [p for p in phones if p and p.lower() != 'nan' and len(p) >= 9]
            return jsonify({'success': True, 'phones': phones, 'count': len(phones)})

        patterns = df.iloc[:, 0].astype(str).str.strip().tolist()
        patterns = [p for p in patterns if p and p.lower() != 'nan']
        return jsonify({'success': True, 'patterns': patterns, 'count': len(patterns)})
    except Exception as e:
        return jsonify({'error': f'Lỗi đọc file: {str(e)}'}), 400


@app.route('/api/start', methods=['POST'])
def start_crawl():
    data = request.json or {}
    source = data.get('source', 'vinaphone')
    if not _valid_source(source):
        return jsonify({'error': f'Nguồn không hợp lệ: {source}'}), 400

    state = crawl_states[source]
    if state['is_running']:
        return jsonify({'error': 'Đang có tiến trình đang chạy'}), 400

    if not is_trial_valid():
        return jsonify({'error': 'Hết thời gian dùng thử (3 phút). Vui lòng tắt và mở lại phần mềm để tiếp tục, hoặc nhập License Key để sử dụng không giới hạn.'}), 400

    # Reset stop flag
    with crawl_locks[source]:
        crawl_states[source]['stop_requested'] = False

    if source == 'check':
        phones = data.get('phones', [])
        if not phones:
            return jsonify({'error': 'Không có số điện thoại để kiểm tra'}), 400
        only_existing = bool(data.get('only_existing', True))
        try:
            concurrency = max(1, min(50, int(data.get('concurrency', CHECK_DEFAULT_CONCURRENCY))))
            batch_size  = max(1, min(500, int(data.get('batch_size',  CHECK_DEFAULT_BATCH_SIZE))))
        except (TypeError, ValueError):
            concurrency = CHECK_DEFAULT_CONCURRENCY
            batch_size  = CHECK_DEFAULT_BATCH_SIZE
        t = threading.Thread(
            target=run_check_phones,
            args=(phones, only_existing, concurrency, batch_size),
        )
    else:
        patterns   = data.get('patterns', [])
        prefixes   = data.get('prefixes', [])
        plan_types = data.get('plan_types', ['Trả trước', 'Trả sau'])
        patterns, invalid_patterns = _sanitize_patterns(patterns)
        if invalid_patterns:
            add_log(source, f"⚠️ Bỏ qua {len(invalid_patterns)} pattern không hợp lệ: {', '.join(invalid_patterns[:5])}")
        if not patterns:
            return jsonify({'error': 'Không có patterns hợp lệ để crawl (chỉ chấp nhận chữ số và dấu *)'}), 400

        if source == 'vinaphone':
            if not prefixes:
                return jsonify({'error': 'Vui lòng chọn đầu số'}), 400
            if not plan_types:
                return jsonify({'error': 'Vui lòng chọn ít nhất một loại hình'}), 400
            t = threading.Thread(target=run_crawl_vinaphone, args=(patterns, prefixes, plan_types))
        elif source == 'mobifone':
            t = threading.Thread(target=run_crawl_mobifone, args=(patterns,))
        else:  # simthanglong
            if not prefixes:
                return jsonify({'error': 'Vui lòng nhập đầu số'}), 400
            t = threading.Thread(target=run_crawl_simthanglong, args=(patterns, prefixes))

    t.daemon = True
    t.start()
    return jsonify({'success': True, 'message': f'Đã bắt đầu từ {source}'})


@app.route('/api/stop', methods=['POST'])
def stop_crawl():
    source = request.args.get('source')
    if not source and request.is_json:
        source = (request.json or {}).get('source')
    source = source or 'vinaphone'
    if not _valid_source(source):
        return jsonify({'error': 'Nguồn không hợp lệ'}), 400
    state = crawl_states[source]
    if not state['is_running']:
        return jsonify({'error': 'Không có tiến trình nào đang chạy'}), 400
    with crawl_locks[source]:
        state['stop_requested'] = True
    add_log(source, "⏸️ Yêu cầu dừng được gửi...")
    return jsonify({'success': True, 'message': 'Đã gửi yêu cầu dừng'})


@app.route('/api/status')
def get_status():
    source = request.args.get('source', 'vinaphone')
    if not _valid_source(source):
        return jsonify({'error': 'Nguồn không hợp lệ'}), 400
    with crawl_locks[source]:
        snap = crawl_states[source].copy()
        snap['logs'] = list(snap['logs'])
        return jsonify(snap)


@app.route('/api/download')
def download_results():
    source = request.args.get('source', 'vinaphone')
    if not _valid_source(source):
        return jsonify({'error': 'Nguồn không hợp lệ'}), 400
    filename = RESULT_FILES[source]
    output_path = os.path.join(RESULTS_DIR, filename)
    if not os.path.exists(output_path):
        return jsonify({'error': 'Không có file kết quả'}), 404
    count = _count_csv_rows(output_path)
    if source == 'check':
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        download_name = f'{source}_{count}_{timestamp}.csv'
    else:
        download_name = f'{source}_{count}.csv'
    return send_file(output_path, as_attachment=True, download_name=download_name)


@app.route('/api/clear', methods=['POST', 'DELETE', 'GET'])
def clear_results():
    source = request.args.get('source', 'vinaphone')
    if not _valid_source(source):
        return jsonify({'error': 'Nguồn không hợp lệ'}), 400
    output_path = os.path.join(RESULTS_DIR, RESULT_FILES[source])
    if os.path.exists(output_path):
        try:
            os.remove(output_path)
        except OSError as e:
            return jsonify({'error': f'Không xóa được file: {e}'}), 500
    with crawl_locks[source]:
        crawl_states[source] = _make_state(source)
    return jsonify({'success': True})


@app.route('/api/license/status')
def license_status():
    machine_id = get_machine_id()
    saved = get_saved_license()
    now = time.time()
    trial_time_left = max(0, TRIAL_DURATION - (now - APP_START_TIME))
    
    if not saved:
        return jsonify({"valid": False, "machineId": machine_id, "trialTimeLeft": trial_time_left, "error": "Chưa kích hoạt bản quyền."})
        
    key = saved.get("key")
    last_checked = saved.get("lastChecked", 0)
    
    # Cache 3 days = 3 * 24 * 3600 = 259200 seconds
    if now - last_checked < 259200:
        # Check expiry from cached data
        expiry = saved.get("expiryDate")
        if expiry:
            try:
                # ISO format parse
                exp_date = datetime.fromisoformat(expiry.replace('Z', '+00:00')).replace(tzinfo=None)
                if datetime.utcnow() > exp_date:
                    return jsonify({"valid": False, "machineId": machine_id, "trialTimeLeft": trial_time_left, "error": "Bản quyền đã hết hạn."})
            except Exception:
                pass
        return jsonify({"valid": True, "machineId": machine_id, "expiryDate": expiry, "cached": True})
        
    # Online Verification
    res = verify_license_online(key, machine_id)
    if res.get("network_error"):
        # Cho phép dùng tiếp trong 3 ngày tính từ lần check online cuối cùng thành công (vẫn là cache)
        if now - last_checked < 259200:
             return jsonify({"valid": True, "machineId": machine_id, "expiryDate": saved.get("expiryDate"), "cached": True, "warning": "Không có mạng, dùng tạm."})
        return jsonify({"valid": False, "machineId": machine_id, "trialTimeLeft": trial_time_left, "error": "Quá thời hạn kiểm tra offline. Vui lòng kết nối mạng."})
        
    if res.get("success"):
        # Update cache
        saved["lastChecked"] = now
        saved["expiryDate"] = res.get("expiryDate")
        try:
            with open(LICENSE_FILE, 'w') as f:
                json.dump(saved, f)
        except Exception:
            pass
        return jsonify({"valid": True, "machineId": machine_id, "expiryDate": saved.get("expiryDate")})
    else:
        # Invalid / Revoked
        try:
            os.remove(LICENSE_FILE)
        except OSError:
            pass
        return jsonify({"valid": False, "machineId": machine_id, "trialTimeLeft": trial_time_left, "error": res.get("error", "Key không hợp lệ.")})


@app.route('/api/license/deactivate', methods=['POST'])
def license_deactivate():
    saved = get_saved_license()
    if not saved:
        return jsonify({"success": False, "error": "Chưa có bản quyền nào được kích hoạt trên máy này."})
        
    key = saved.get("key")
    machine_id = get_machine_id()
    res = deactivate_license_online(key, machine_id)
    
    if res.get("success"):
        try:
            if os.path.exists(LICENSE_FILE):
                os.remove(LICENSE_FILE)
        except OSError:
            pass
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": res.get("error", "Không thể hủy kích hoạt lúc này. Vui lòng thử lại sau.")})



@app.route('/api/update/check')
def api_update_check():
    info = updater.check_for_update()
    info['current'] = APP_VERSION
    return jsonify(info)


def _request_app_shutdown(delay: float = 0.4):
    """Đóng webview + thoát process. Dùng cho cả /api/update/quit và
    auto-installer callback từ updater."""
    def _shutdown():
        time.sleep(delay)
        try:
            for w in (webview.windows or []):
                try:
                    w.destroy()
                except Exception:
                    pass
        except Exception:
            pass
        os._exit(0)
    threading.Thread(target=_shutdown, daemon=True).start()


# updater._spawn_auto_install_* sẽ gọi callback này sau khi spawn helper xong.
updater.set_exit_callback(_request_app_shutdown)


@app.route('/api/update/start', methods=['POST'])
def api_update_start():
    data = request.json or {}
    asset_url = (data.get('asset_url') or '').strip()
    asset_name = (data.get('asset_name') or '').strip()
    auto_install = data.get('auto_install', True)
    if not asset_url:
        # Nếu client không gửi → tự check lại
        info = updater.check_for_update()
        asset_url = info.get('asset_url') or ''
        asset_name = info.get('asset_name') or ''
    if not asset_url:
        return jsonify({'success': False, 'error': 'Không tìm thấy file cài đặt phù hợp cho hệ điều hành này.'}), 400
    res = updater.start_update(asset_url, asset_name, auto_install=bool(auto_install))
    if not res.get('started'):
        return jsonify({'success': False, 'error': 'Tiến trình tải đang chạy.'}), 409
    return jsonify({'success': True})


@app.route('/api/update/progress')
def api_update_progress():
    return jsonify(updater.get_progress())


@app.route('/api/update/launch-manual', methods=['POST'])
def api_update_launch_manual():
    """Fallback khi auto-install fail: mở installer đã tải xuống theo
    flow cũ (DMG Finder / Setup.exe wizard)."""
    res = updater.launch_manual()
    if not res.get('success'):
        return jsonify(res), 400
    return jsonify(res)


@app.route('/api/update/quit', methods=['POST'])
def api_update_quit():
    """Đóng app thủ công (giữ cho tương thích — flow auto-install đã
    tự thoát qua updater.set_exit_callback)."""
    _request_app_shutdown(0.4)
    return jsonify({'success': True})


@app.route('/api/license/activate', methods=['POST'])
def license_activate():
    data = request.json or {}
    key = data.get('key', '').strip()
    machine_id = get_machine_id()
    
    if not key:
        return jsonify({"success": False, "error": "Vui lòng nhập License Key."})
        
    res = activate_license_online(key, machine_id)
    if res.get("success"):
        saved = {
            "key": key,
            "machineId": machine_id,
            "lastChecked": time.time(),
            "expiryDate": res.get("expiryDate")
        }
        try:
            with open(LICENSE_FILE, 'w') as f:
                json.dump(saved, f)
        except Exception as e:
            return jsonify({"success": False, "error": f"Không thể lưu file license: {e}"})
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": res.get("error", "Key không hợp lệ hoặc lỗi mạng.")})


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return s.getsockname()[1]

def start_flask(port):
    app.run(debug=False, port=port, threaded=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Pywebview JS API – cho phép JavaScript gọi hàm Python (native file dialog)
# ══════════════════════════════════════════════════════════════════════════════

class Api:
    """API class exposed to pywebview JavaScript via window.pywebview.api"""

    def save_csv(self, source):
        """Mở hộp thoại lưu file và ghi CSV kết quả ra đường dẫn người dùng chọn."""
        try:
            if source not in RESULT_FILES:
                return {'success': False, 'error': f'Nguồn không hợp lệ: {source}'}

            result_filename = RESULT_FILES[source]
            result_path = os.path.join(RESULTS_DIR, result_filename)

            if not os.path.exists(result_path):
                return {'success': False, 'error': 'Không có file kết quả'}

            # Tạo tên file gợi ý cho hộp thoại Save
            count = _count_csv_rows(result_path)
            if source == 'check':
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                suggested_name = f'{source}_{count}_{timestamp}.csv'
            else:
                suggested_name = f'{source}_{count}.csv'

            # Mở hộp thoại lưu file hệ thống
            window = webview.windows[0] if webview.windows else None
            if window is None:
                return {'success': False, 'error': 'Không tìm thấy cửa sổ ứng dụng'}

            save_path = window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=suggested_name,
                file_types=('CSV Files (*.csv)',)
            )

            if not save_path:
                return {'success': False, 'error': 'Đã hủy lưu file'}

            # save_path có thể là tuple hoặc string tuỳ platform
            if isinstance(save_path, (list, tuple)):
                save_path = save_path[0]

            # Đảm bảo có đuôi .csv
            if not save_path.lower().endswith('.csv'):
                save_path += '.csv'

            shutil.copy2(result_path, save_path)
            return {'success': True, 'message': f'Đã lưu file: {os.path.basename(save_path)}', 'path': save_path}

        except Exception as e:
            return {'success': False, 'error': f'Lỗi lưu file: {str(e)}'}


if __name__ == '__main__':
    print("\n" + "="*60)
    print("📱 PHONE CRAWLER - Desktop Application")
    print("="*60)
    
    port = find_free_port()
    api = Api()
    
    # Chạy server Flask trong một luồng riêng
    server_thread = threading.Thread(target=start_flask, args=(port,), daemon=True)
    server_thread.start()
    
    # Khởi chạy cửa sổ phần mềm độc lập (Webview)
    print(f"🌐 Đang mở ứng dụng tại cổng nội bộ: {port}")
    webview.create_window(
        f'Tìm Số Điện Thoại {APP_VERSION}',
        f'http://localhost:{port}',
        width=1280,
        height=800,
        resizable=True,
        min_size=(1024, 600),
        js_api=api
    )
    webview.start()
    print("="*60 + "\n")
