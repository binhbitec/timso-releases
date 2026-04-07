# -*- coding: utf-8 -*-
"""
Mobifone Phone Crawler Web Application - Backend Server
Crawl số điện thoại từ chonso.mobifone.vn/so-dep
"""

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import time
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, StaleElementReferenceException
from webdriver_manager.chrome import ChromeDriverManager
import os
import subprocess
import threading


app = Flask(__name__)
CORS(app)

# Directory for uploads and results
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), 'uploads')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# Global state for crawl progress
crawl_state = {
    'is_running': False,
    'progress': 0,
    'total': 0,
    'current_pattern': '',
    'found_count': 0,
    'logs': [],
    'results': [],
    'error': None
}
crawl_lock = threading.Lock()

# Cache ChromeDriver
cached_driver_path = None


def get_driver_path():
    """Tải ChromeDriver, tự động fix quyền thực thi trên macOS."""
    global cached_driver_path
    if cached_driver_path is None:
        cached_driver_path = ChromeDriverManager().install()
        # Fix quyền thực thi - cần thiết trên macOS (Gatekeeper / WDM quirk)
        try:
            subprocess.run(["chmod", "+x", cached_driver_path], check=True)
            subprocess.run(["xattr", "-d", "com.apple.quarantine", cached_driver_path],
                          capture_output=True)  # bỏ qua lỗi nếu không có attribute
        except Exception:
            pass
    return cached_driver_path


def create_driver():
    """Tạo Chrome WebDriver với cấu hình headless - giống notebook"""
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")  # Sử dụng headless mode mới
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36")
    
    service = Service(get_driver_path())
    return webdriver.Chrome(service=service, options=chrome_options)


def add_log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    with crawl_lock:
        crawl_state['logs'].append(f"[{timestamp}] {message}")
        # Keep only last 100 logs
        if len(crawl_state['logs']) > 100:
            crawl_state['logs'] = crawl_state['logs'][-100:]


# ─── Selectors Mobifone ───────────────────────────────────────────────────────
# Tab active (Bước 2)
MOBI_TAB_ACTIVE     = "div > div.ant-tabs-tab.ng-star-inserted.ant-tabs-tab-active"
# 5 Đầu số cần chọn (Bước 3) - click vào button, span chỉ để định vị
MOBI_PREFIX_BTNS    = [
    "button:nth-child(3)",
    "button:nth-child(4)",
    "button:nth-child(5)",
    "button:nth-child(7)",
    "button:nth-child(8)",
]
# Ô tìm kiếm (Bước 4)
MOBI_INPUT          = "div#nz-tabs-0-tab-0 input"
# Số điện thoại trong bảng kết quả (Bước 6)
MOBI_PHONE_ROW_TPL  = "tr:nth-child({row}) > td:nth-child(1)"
# Nút chuyển trang tiếp theo (Bước 7)
MOBI_NEXT_PAGE      = "app-pagination > div > button:nth-child(7)"
# Fallback selector đầy đủ nếu selector ngắn không tìm thấy
MOBI_NEXT_PAGE_FULL = (
    "body > app-root > app-layouts > main > div > app-manage-select-number > "
    "app-select-number > div.filter-table-fm > div:nth-child(2) > "
    "app-table-common > app-pagination > div > button:nth-child(7)"
)


def _mobi_setup_page(driver, wait):
    """
    Bước 2 & 3: Click tab active rồi lần lượt chọn 5 đầu số.
    Sau mỗi lần click đầu số, đợi trang ghi nhận trước khi chuyển sang đầu tiếp theo.
    """
    # --- Bước 2: Click tab active ---
    try:
        tab = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, MOBI_TAB_ACTIVE)))
        driver.execute_script("arguments[0].click();", tab)
        time.sleep(1.5)  # Chờ tab activate
        add_log("[Bước 2] Đã click tab active")
    except Exception as e:
        add_log(f"[Bước 2] Không click được tab (bỏ qua): {str(e)[:80]}")

    # --- Bước 3: Click từng đầu số ---
    for idx, btn_sel in enumerate(MOBI_PREFIX_BTNS, start=1):
        try:
            btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, btn_sel)))
            label = btn.text.strip() or btn_sel
            driver.execute_script("arguments[0].click();", btn)
            # Chờ trang ghi nhận lựa chọn trước khi click đầu số tiếp theo
            time.sleep(2)
            add_log(f"[Bước 3] Đã chọn đầu số {idx}/5: {label}")
        except Exception as e:
            add_log(f"[Bước 3] Lỗi chọn đầu số {idx} ({btn_sel}): {str(e)[:80]}")

    add_log("[Bước 3] Hoàn tất chọn 5 đầu số")


def _mobi_find_next_btn(driver):
    """Tìm nút chuyển trang - thử selector ngắn trước, fallback selector đầy đủ."""
    for sel in (MOBI_NEXT_PAGE, MOBI_NEXT_PAGE_FULL):
        try:
            return driver.find_element(By.CSS_SELECTOR, sel)
        except NoSuchElementException:
            continue
    return None


def run_crawl(patterns):
    """
    Main crawl function theo workflow:
    1. Truy cập https://chonso.mobifone.vn/so-dep
    2. Click tab active
    3. Chọn 5 đầu số (đợi page ghi nhận sau mỗi lần click)
    4. Nhập pattern vào input & Enter
    5. Lưu số từ tr:nth-child(2) đến tr:nth-child(11) > td:nth-child(1)
    6. Kiểm tra nút chuyển trang → chuyển & lặp (có delay để trang load)
    """
    global crawl_state

    from selenium.webdriver.common.keys import Keys

    with crawl_lock:
        crawl_state['is_running'] = True
        crawl_state['progress'] = 0
        crawl_state['total'] = len(patterns)
        crawl_state['found_count'] = 0
        crawl_state['logs'] = []
        crawl_state['results'] = []
        crawl_state['error'] = None

    add_log(f"Bắt đầu crawl {len(patterns)} patterns từ Mobifone")
    add_log("Đang kiểm tra ChromeDriver...")

    try:
        get_driver_path()
        add_log("ChromeDriver sẵn sàng!")

        all_results = []
        restart_counter = 0
        driver = None
        wait = None

        for i, pattern in enumerate(patterns):
            with crawl_lock:
                crawl_state['progress'] = i + 1
                crawl_state['current_pattern'] = pattern

            add_log(f"[{i+1}/{len(patterns)}] Xử lý pattern: {pattern}")

            # === Khởi động lại browser sau mỗi 50 pattern ===
            if restart_counter % 50 == 0 or driver is None:
                if driver is not None:
                    try:
                        driver.quit()
                    except:
                        pass
                    add_log(f"Khởi động lại trình duyệt sau {restart_counter} pattern")

                # Tạo driver mới
                driver = create_driver()
                wait = WebDriverWait(driver, 15)

                # === Bước 1: Truy cập website ===
                driver.get("https://chonso.mobifone.vn/so-dep")
                time.sleep(4)  # Chờ Angular/Ant-Design load
                add_log("[Bước 1] Đã truy cập trang Mobifone")

                # === Bước 2 & 3: Click tab + chọn 5 đầu số ===
                _mobi_setup_page(driver, wait)

            restart_counter += 1

            # === Bước 4: Nhập pattern vào input ===
            try:
                search_box = wait.until(EC.presence_of_element_located(
                    (By.CSS_SELECTOR, MOBI_INPUT)
                ))
                search_box.clear()
                search_box.send_keys(str(pattern))
                time.sleep(0.5)

                # === Bước 5: Ấn Enter để bắt đầu tìm kiếm ===
                search_box.send_keys(Keys.RETURN)
                time.sleep(3)  # Chờ kết quả load

                add_log(f"[Bước 4-5] Đã tìm kiếm: {pattern}")

            except Exception as e:
                add_log(f"Lỗi khi tìm kiếm: {str(e)[:100]}")
                continue

            # === Bước 6 & 7: Trích xuất và chuyển trang ===
            numbers_found_current = 0
            phone_numbers_seen = set()
            MAX_PAGES = 100

            try:
                # Kiểm tra xem có kết quả không
                has_results = False
                try:
                    driver.find_element(
                        By.CSS_SELECTOR,
                        MOBI_PHONE_ROW_TPL.format(row=2)
                    )
                    has_results = True
                except NoSuchElementException:
                    add_log(f"Không tìm thấy kết quả cho pattern {pattern}")

                if has_results:
                    page_number = 1
                    previous_first_number = None
                    consecutive_same_page = 0

                    while page_number <= MAX_PAGES:
                        # Chờ table load hoàn tất
                        time.sleep(1.5)

                        # === Bước 6: Lưu số điện thoại từ tr:nth-child(2) → tr:nth-child(11) ===
                        page_numbers = []
                        first_number_this_page = None

                        for row in range(2, 12):  # tr:nth-child(2) đến tr:nth-child(11)
                            try:
                                phone_selector = MOBI_PHONE_ROW_TPL.format(row=row)
                                phone_cell = driver.find_element(By.CSS_SELECTOR, phone_selector)
                                extracted_phone = phone_cell.text.strip()

                                # Thử lấy text từ span con nếu cell text rỗng
                                if not extracted_phone:
                                    try:
                                        span = phone_cell.find_element(By.TAG_NAME, "span")
                                        extracted_phone = span.text.strip()
                                    except NoSuchElementException:
                                        pass

                                if not extracted_phone:
                                    continue

                                if first_number_this_page is None:
                                    first_number_this_page = extracted_phone

                                if extracted_phone not in phone_numbers_seen:
                                    phone_numbers_seen.add(extracted_phone)
                                    page_numbers.append(extracted_phone)
                                    if extracted_phone not in all_results:
                                        all_results.append(extracted_phone)

                            except NoSuchElementException:
                                break

                        numbers_found_current += len(page_numbers)
                        add_log(f"Trang {page_number}: lấy được {len(page_numbers)} số mới")

                        # Kiểm tra trang có thay đổi không
                        if first_number_this_page == previous_first_number:
                            consecutive_same_page += 1
                            add_log(f"Cảnh báo: Trang không đổi (lần {consecutive_same_page})")
                            if consecutive_same_page >= 3:
                                add_log("Dừng do trang không thay đổi sau 3 lần thử")
                                break
                        else:
                            consecutive_same_page = 0

                        previous_first_number = first_number_this_page

                        # === Bước 7: Kiểm tra & nhấn nút chuyển trang ===
                        try:
                            next_page_btn = _mobi_find_next_btn(driver)

                            if next_page_btn is None:
                                add_log(f"Không tìm thấy nút tiếp, dừng ở trang {page_number}")
                                break

                            # Kiểm tra disabled
                            is_disabled = (
                                next_page_btn.get_attribute("disabled")
                                or "disabled" in (next_page_btn.get_attribute("class") or "")
                                or not next_page_btn.is_enabled()
                            )
                            if is_disabled:
                                add_log(f"Đã hết trang! Tổng: {page_number} trang, {numbers_found_current} số")
                                break

                            # Scroll và click nút chuyển trang
                            driver.execute_script("arguments[0].scrollIntoView(true);", next_page_btn)
                            time.sleep(0.5)
                            driver.execute_script("arguments[0].click();", next_page_btn)

                            # Delay để trang load hết trước khi đọc dữ liệu
                            time.sleep(3)
                            page_number += 1

                        except NoSuchElementException:
                            add_log(f"Không tìm thấy nút tiếp, dừng ở trang {page_number}")
                            break
                        except StaleElementReferenceException:
                            add_log(f"Lỗi StaleElement ở trang {page_number}, chờ và thử lại...")
                            time.sleep(2)
                            continue
                        except Exception as e:
                            add_log(f"Lỗi click nút trang: {str(e)[:50]}")
                            break

                    if numbers_found_current > 0:
                        add_log(f"Pattern {pattern}: {numbers_found_current} số ({page_number} trang)")

            except Exception as e:
                add_log(f"Lỗi khi xử lý kết quả: {str(e)[:100]}")

            # Cập nhật state
            with crawl_lock:
                crawl_state['found_count'] = len(all_results)
                crawl_state['results'] = all_results.copy()

        # Đóng driver sau khi hoàn thành
        if driver is not None:
            try:
                driver.quit()
            except:
                pass

        # Lưu kết quả
        if all_results:
            output_path = os.path.join(RESULTS_DIR, 'mobifone_numbers.csv')
            df = pd.DataFrame({'Số điện thoại': all_results})
            df.to_csv(output_path, index=False)
            add_log(f"Đã lưu {len(all_results)} số vào file!")

        add_log(f"HOÀN THÀNH! Tổng số điện thoại: {len(all_results)}")

    except Exception as e:
        with crawl_lock:
            crawl_state['error'] = str(e)
        add_log(f"LỖI: {str(e)}")
        if 'driver' in locals() and driver is not None:
            try:
                driver.quit()
            except:
                pass
    finally:
        with crawl_lock:
            crawl_state['is_running'] = False


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Không có file được gửi lên'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Không có file được chọn'}), 400
    
    if not file.filename.endswith('.csv'):
        return jsonify({'error': 'Chỉ hỗ trợ file CSV'}), 400
    
    filepath = os.path.join(UPLOAD_DIR, 'mobifone_input.csv')
    file.save(filepath)
    
    try:
        df = pd.read_csv(filepath, dtype=str)  # Đọc dưới dạng string
        patterns = df.iloc[:, 0].tolist()
        return jsonify({
            'success': True,
            'patterns': patterns,
            'count': len(patterns)
        })
    except Exception as e:
        return jsonify({'error': f'Lỗi đọc file: {str(e)}'}), 400


@app.route('/api/start', methods=['POST'])
def start_crawl():
    global crawl_state
    
    if crawl_state['is_running']:
        return jsonify({'error': 'Đang có tiến trình crawl đang chạy'}), 400
    
    data = request.json
    patterns = data.get('patterns', [])
    
    if not patterns:
        return jsonify({'error': 'Không có patterns để crawl'}), 400
    
    # Start crawl in background thread
    thread = threading.Thread(target=run_crawl, args=(patterns,))
    thread.daemon = True
    thread.start()
    
    return jsonify({'success': True, 'message': 'Đã bắt đầu crawl từ Mobifone'})


@app.route('/api/status')
def get_status():
    with crawl_lock:
        return jsonify(crawl_state.copy())


@app.route('/api/download')
def download_results():
    output_path = os.path.join(RESULTS_DIR, 'mobifone_numbers.csv')
    if os.path.exists(output_path):
        return send_file(output_path, as_attachment=True, download_name='mobifone_numbers.csv')
    return jsonify({'error': 'Không có file kết quả'}), 404


@app.route('/api/clear')
def clear_results():
    global crawl_state
    output_path = os.path.join(RESULTS_DIR, 'mobifone_numbers.csv')
    if os.path.exists(output_path):
        os.remove(output_path)
    
    with crawl_lock:
        crawl_state = {
            'is_running': False,
            'progress': 0,
            'total': 0,
            'current_pattern': '',
            'found_count': 0,
            'logs': [],
            'results': [],
            'error': None
        }
    
    return jsonify({'success': True})


if __name__ == '__main__':
    print("\n" + "="*60)
    print("📱 MOBIFONE PHONE CRAWLER - Web Interface")
    print("="*60)
    print("🌐 Nguồn Crawl: chonso.mobifone.vn/so-dep")
    print("🔗 Truy cập: http://localhost:8081")
    print("💡 Nhấn Ctrl+C để dừng server")
    print("="*60 + "\n")
    app.run(debug=False, port=8081, threaded=True)
