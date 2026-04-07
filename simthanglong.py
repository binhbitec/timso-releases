# -*- coding: utf-8 -*-
"""
Phone Crawler Web Application - Simthanglong (simthanglong.vn)
Phiên bản tối ưu nâng cao: Driver Pool, Parallel Crawling, Smart Wait
Port: 8082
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
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import queue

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

# ============== TỐI ƯU 1: CẤU HÌNH NÂNG CAO ==============
POOL_SIZE = 3  # Số lượng browser instances trong pool
MAX_WORKERS = 3  # Số luồng chạy song song
MAX_RETRIES = 3  # Số lần thử lại khi lỗi
SMART_WAIT_TIMEOUT = 5  # Timeout cho smart wait (giây)
CONSECUTIVE_EMPTY_THRESHOLD = 3  # Số trang trống liên tiếp trước khi dừng


# ============== TỐI ƯU 2: DRIVER POOL ==============
class DriverPool:
    """Pool quản lý browser instances để tái sử dụng"""
    
    def __init__(self, pool_size=POOL_SIZE):
        self.pool_size = pool_size
        self.available_drivers = queue.Queue()
        self.all_drivers = []
        self.lock = threading.Lock()
        self._initialized = False
    
    def initialize(self):
        """Khởi tạo pool với các driver"""
        if self._initialized:
            return
        
        add_log(f"🔧 Đang khởi tạo {self.pool_size} browser instances...")
        for i in range(self.pool_size):
            try:
                driver = create_driver()
                self.available_drivers.put(driver)
                self.all_drivers.append(driver)
                add_log(f"  ✓ Browser {i+1}/{self.pool_size} sẵn sàng")
            except Exception as e:
                add_log(f"  ✗ Lỗi tạo browser {i+1}: {str(e)}")
        
        self._initialized = True
        add_log(f"✅ Driver Pool sẵn sàng ({len(self.all_drivers)} browsers)")
    
    def get_driver(self, timeout=30):
        """Lấy một driver từ pool"""
        try:
            driver = self.available_drivers.get(timeout=timeout)
            # Kiểm tra driver còn hoạt động không
            try:
                driver.current_url
                return driver
            except:
                # Driver đã chết, tạo mới
                add_log("  ⚠ Driver không hoạt động, đang tạo mới...")
                try:
                    driver.quit()
                except:
                    pass
                new_driver = create_driver()
                with self.lock:
                    self.all_drivers.remove(driver)
                    self.all_drivers.append(new_driver)
                return new_driver
        except queue.Empty:
            add_log("  ⚠ Pool đầy, đang tạo driver tạm thời...")
            return create_driver()
    
    def release_driver(self, driver):
        """Trả driver về pool"""
        if driver:
            try:
                # Clear cookies và cache để tránh xung đột session
                driver.delete_all_cookies()
                self.available_drivers.put(driver)
            except:
                # Driver bị lỗi, tạo mới
                try:
                    driver.quit()
                except:
                    pass
                try:
                    new_driver = create_driver()
                    self.available_drivers.put(new_driver)
                    with self.lock:
                        if driver in self.all_drivers:
                            self.all_drivers.remove(driver)
                        self.all_drivers.append(new_driver)
                except:
                    pass
    
    def shutdown(self):
        """Đóng tất cả drivers trong pool"""
        for driver in self.all_drivers:
            try:
                driver.quit()
            except:
                pass
        self.all_drivers.clear()
        self._initialized = False
        # Clear queue
        while not self.available_drivers.empty():
            try:
                self.available_drivers.get_nowait()
            except:
                break


# Global driver pool
driver_pool = None


def get_driver_path():
    global cached_driver_path
    if cached_driver_path is None:
        cached_driver_path = ChromeDriverManager().install()
    return cached_driver_path


def create_driver():
    """Khởi tạo Chrome browser với các tùy chọn tối ưu"""
    options = Options()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")
    options.add_argument("--blink-settings=imagesEnabled=false")
    options.add_argument("--disable-notifications")
    options.add_argument("--headless=new")
    # Thêm các tối ưu mới
    options.add_argument("--disable-logging")
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-default-apps")
    options.add_argument("--disable-sync")
    options.add_argument("--disable-translate")
    options.add_argument("--metrics-recording-only")
    options.add_argument("--mute-audio")
    options.add_argument("--no-first-run")
    options.page_load_strategy = 'eager'  # Không đợi tất cả resources
    
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
        "profile.managed_default_content_settings.plugins": 2,
        "profile.managed_default_content_settings.popups": 2,
        "profile.managed_default_content_settings.geolocation": 2,
        "profile.managed_default_content_settings.media_stream": 2,
        "disk-cache-size": 16384,  # Tăng cache lên 16MB
    }
    options.add_experimental_option("prefs", prefs)
    
    service = Service(get_driver_path())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(20)  # Giảm timeout vì dùng eager strategy
    driver.implicitly_wait(1)  # Giảm implicit wait vì dùng explicit wait
    
    return driver


def add_log(message):
    """Thêm log với timestamp - thread-safe"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    with crawl_lock:
        crawl_state['logs'].append(f"[{timestamp}] {message}")
        if len(crawl_state['logs']) > 200:  # Tăng lên 200 logs
            crawl_state['logs'] = crawl_state['logs'][-200:]


def clean_phone_number(phone):
    """Hàm làm sạch số điện thoại (loại bỏ dấu chấm và khoảng trắng)"""
    return phone.replace('.', '').replace(' ', '').replace('-', '')


def extract_phone_numbers_from_current_page(driver):
    """Hàm lấy danh sách số điện thoại từ trang hiện tại
    Lấy từ main#contents tr:nth-child(1) > td.simso > a đến tr:nth-child(50)
    Số điện thoại đầy đủ nằm trong thuộc tính 'title' của thẻ <a>
    """
    try:
        phone_numbers = []
        
        # Lấy tất cả các số từ td.simso > a (tối đa 50 dòng mỗi trang)
        sim_links = driver.find_elements(By.CSS_SELECTOR, 'main#contents tr > td.simso > a')
        
        for link in sim_links:  # Lấy tất cả số trên trang (không giới hạn)
            # Ưu tiên lấy từ thuộc tính title (chứa số đầy đủ)
            number = link.get_attribute('title')
            if number:
                number = number.strip()
            else:
                # Fallback lấy từ text content
                number = link.text.strip()
            
            if number:
                phone_numbers.append(number)
        
        # Fallback: nếu không có link, thử lấy từ td.simso trực tiếp
        if not phone_numbers:
            sim_cells = driver.find_elements(By.CSS_SELECTOR, 'main#contents tr > td.simso')
            for cell in sim_cells:  # Lấy tất cả (không giới hạn)
                number = cell.text.strip()
                if number:
                    phone_numbers.append(number)
        
        return phone_numbers
    
    except Exception as e:
        return []


def search_and_extract_phone_numbers(driver, search_pattern):
    """
    Hàm thực hiện tìm kiếm và lấy danh sách số điện thoại từ tất cả các trang
    search_pattern: chuỗi tìm kiếm đã ghép prefix với pattern (ví dụ: "096*31")
    Sử dụng URL trực tiếp để tìm kiếm: https://simthanglong.vn/tim-sim/{pattern}.html
    ĐÃ TỐI ƯU: Smart Wait thay vì time.sleep + consecutive_empty=3
    """
    # Tạo URL tìm kiếm trực tiếp
    search_url = f"https://simthanglong.vn/tim-sim/{search_pattern}.html"
    
    # Truy cập URL tìm kiếm trực tiếp với Smart Wait
    try:
        add_log(f"  Đang truy cập: {search_url}")
        driver.get(search_url)
        
        # TỐI ƯU: Smart Wait - đợi element xuất hiện thay vì sleep cứng
        try:
            WebDriverWait(driver, SMART_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents'))
            )
        except TimeoutException:
            # Fallback: đợi ngắn nếu không tìm thấy element
            time.sleep(1)
            
    except Exception as e:
        add_log(f"  Lỗi truy cập URL: {str(e)}")
        try:
            driver.refresh()
            time.sleep(1)
        except:
            return [], 0, 0
    
    try:
        # Kiểm tra có kết quả không
        total_count = 0
        try:
            result_element = WebDriverWait(driver, SMART_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents div.page-title-block > span'))
            )
            result_text = result_element.text.strip()
            
            if result_text:
                add_log(f"◉ {search_pattern}: {result_text}")
                numbers = re.findall(r'\d+', result_text)
                if numbers:
                    total_count = int(numbers[0])
            else:
                add_log(f"◉ {search_pattern}: Đang tìm kiếm số...")
                
        except TimeoutException:
            add_log(f"  Không tìm thấy thông tin kết quả, thử lấy số trực tiếp...")
        except Exception as e:
            add_log(f"  Lỗi kiểm tra kết quả: {str(e)}")
        
        # Lấy số điện thoại từ trang đầu tiên
        all_phone_numbers = []
        current_page = 1
        
        current_page_numbers = extract_phone_numbers_from_current_page(driver)
        all_phone_numbers.extend(current_page_numbers)
        add_log(f"  Trang {current_page}: Tìm thấy {len(current_page_numbers)} số")
        
        # Phân trang với Smart Wait
        max_pages = 100
        consecutive_empty = 0  # TỐI ƯU: Tăng threshold lên 3
        
        while current_page < max_pages:
            current_page += 1
            next_page_url = f"{search_url}?p={current_page}"
            
            try:
                driver.get(next_page_url)
                
                # Smart Wait cho trang mới
                try:
                    WebDriverWait(driver, SMART_WAIT_TIMEOUT).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'main#contents'))
                    )
                except TimeoutException:
                    time.sleep(0.5)
                
                current_page_numbers = extract_phone_numbers_from_current_page(driver)
                
                if len(current_page_numbers) > 0:
                    all_phone_numbers.extend(current_page_numbers)
                    add_log(f"  Trang {current_page}: Tìm thấy {len(current_page_numbers)} số")
                    consecutive_empty = 0
                else:
                    consecutive_empty += 1
                    add_log(f"  Trang {current_page}: Không có số")
                    
                    # TỐI ƯU: Tăng threshold lên 3 để tránh dừng sớm
                    if consecutive_empty >= CONSECUTIVE_EMPTY_THRESHOLD:
                        add_log(f"  Đã hết kết quả sau trang {current_page - CONSECUTIVE_EMPTY_THRESHOLD + 1}")
                        break
                        
            except Exception as e:
                add_log(f"  Lỗi trang {current_page}: {str(e)}")
                consecutive_empty += 1
                if consecutive_empty >= CONSECUTIVE_EMPTY_THRESHOLD:
                    break
        
        return all_phone_numbers, total_count, current_page
    
    except Exception as e:
        add_log(f"✗ Lỗi: {str(e)}")
        return [], 0, 0


# ============== TỐI ƯU 4: RETRY MECHANISM ==============
def search_with_retry(driver, search_pattern, max_retries=MAX_RETRIES):
    """Tìm kiếm với retry mechanism"""
    for attempt in range(max_retries):
        try:
            result = search_and_extract_phone_numbers(driver, search_pattern)
            if result[0]:  # Có kết quả
                return result
            elif attempt < max_retries - 1:
                add_log(f"  ⚠ Không tìm thấy kết quả, thử lại lần {attempt + 2}...")
                time.sleep(0.5)
                driver.refresh()
        except Exception as e:
            if attempt < max_retries - 1:
                add_log(f"  ⚠ Lỗi lần {attempt + 1}: {str(e)}, thử lại...")
                time.sleep(1)
            else:
                add_log(f"  ✗ Thất bại sau {max_retries} lần thử: {str(e)}")
    return [], 0, 0


def crawl_pattern(pattern, prefixes=None):
    """
    Crawl một pattern từ simthanglong.vn
    ĐÃ TỐI ƯU: Sử dụng Driver Pool thay vì tạo mới driver mỗi lần
    """
    global driver_pool
    driver = None
    found_numbers = set()  # TỐI ƯU: Dùng set thay vì list
    
    try:
        # TỐI ƯU: Lấy driver từ pool thay vì tạo mới
        driver = driver_pool.get_driver() if driver_pool else create_driver()
        
        if prefixes and len(prefixes) > 0:
            for prefix in prefixes:
                if '*' not in prefix and '*' not in pattern:
                    search_pattern = f"{prefix}*{pattern}"
                else:
                    search_pattern = f"{prefix}{pattern}"
                add_log(f"🔍 Tìm kiếm: {search_pattern}")
                
                # TỐI ƯU: Sử dụng retry mechanism
                phone_numbers, total_count, page_count = search_with_retry(driver, search_pattern)
                
                for phone in phone_numbers:
                    clean_phone = clean_phone_number(phone)
                    if clean_phone:
                        found_numbers.add(clean_phone)  # O(1) thay vì O(n)
                
                if phone_numbers:
                    add_log(f"✓ {search_pattern}: Thu thập {len(phone_numbers)} số từ {page_count} trang")
        else:
            # TỐI ƯU: Sử dụng retry mechanism
            phone_numbers, total_count, page_count = search_with_retry(driver, pattern)
            
            for phone in phone_numbers:
                clean_phone = clean_phone_number(phone)
                if clean_phone:
                    found_numbers.add(clean_phone)
            
            if phone_numbers:
                add_log(f"✓ {pattern}: Thu thập {len(phone_numbers)} số từ {page_count} trang")
        
        if not found_numbers:
            add_log(f"✗ {pattern}: Không tìm thấy số điện thoại phù hợp")
        
    except Exception as e:
        add_log(f"✗ Lỗi xử lý {pattern}: {str(e)}")
    finally:
        # TỐI ƯU: Trả driver về pool thay vì đóng
        if driver and driver_pool:
            driver_pool.release_driver(driver)
        elif driver:
            try:
                driver.quit()
            except:
                pass
    
    return list(found_numbers)


# ============== TỐI ƯU 5: PARALLEL CRAWLING WORKER ==============
def crawl_pattern_worker(args):
    """Worker function cho parallel crawling"""
    pattern, prefixes, index, total = args
    add_log(f"▶ [{index}/{total}] Đang xử lý: {pattern}")
    
    with crawl_lock:
        crawl_state['current_pattern'] = pattern
    
    try:
        found = crawl_pattern(pattern, prefixes)
        return found
    except Exception as e:
        add_log(f"✗ Lỗi worker {pattern}: {str(e)}")
        return []


def run_crawl(patterns, prefixes=None):
    """
    Main crawl function running in background thread
    ĐÃ TỐI ƯU: Driver Pool + Parallel Crawling + Set-based deduplication
    """
    global crawl_state, driver_pool
    
    with crawl_lock:
        crawl_state['is_running'] = True
        crawl_state['progress'] = 0
        crawl_state['total'] = len(patterns)
        crawl_state['found_count'] = 0
        crawl_state['logs'] = []
        crawl_state['results'] = []
        crawl_state['error'] = None
    
    add_log(f"🚀 Bắt đầu crawl {len(patterns)} patterns từ Simthanglong.vn")
    add_log(f"⚡ Chế độ: Parallel Crawling ({MAX_WORKERS} workers)")
    if prefixes and len(prefixes) > 0:
        add_log(f"🔢 Lọc theo đầu số: {', '.join(prefixes)}")
    add_log("⏳ Đang kiểm tra ChromeDriver...")
    
    try:
        get_driver_path()
        add_log("✅ ChromeDriver sẵn sàng!")
        
        # TỐI ƯU: Khởi tạo Driver Pool
        driver_pool = DriverPool(pool_size=POOL_SIZE)
        driver_pool.initialize()
        
        # TỐI ƯU: Sử dụng set để dedup nhanh hơn
        all_results = set()
        completed = 0
        
        # Chuẩn bị args cho workers
        worker_args = [
            (pattern, prefixes, i + 1, len(patterns)) 
            for i, pattern in enumerate(patterns)
        ]
        
        # TỐI ƯU: Parallel Crawling với ThreadPoolExecutor
        add_log(f"🔄 Bắt đầu crawl song song {len(patterns)} patterns...")
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_pattern = {
                executor.submit(crawl_pattern_worker, args): args[0] 
                for args in worker_args
            }
            
            for future in as_completed(future_to_pattern):
                pattern = future_to_pattern[future]
                completed += 1
                
                try:
                    found = future.result()
                    
                    for phone in found:
                        all_results.add(phone)
                    
                    with crawl_lock:
                        crawl_state['progress'] = completed
                        crawl_state['found_count'] = len(all_results)
                        crawl_state['results'] = list(all_results)
                        
                except Exception as e:
                    add_log(f"✗ Lỗi khi xử lý pattern {pattern}: {str(e)}")
        
        # Convert set to list for saving
        final_results = list(all_results)
        
        # Save results
        if final_results:
            output_path = os.path.join(RESULTS_DIR, 'simthanglong_results.csv')
            df = pd.DataFrame({'Số điện thoại': final_results})
            df.to_csv(output_path, index=False)
            add_log(f"💾 Đã lưu {len(final_results)} số vào file!")
        
        add_log(f"🎉 HOÀN THÀNH! Tổng số: {len(final_results)}")
        
    except Exception as e:
        with crawl_lock:
            crawl_state['error'] = str(e)
        add_log(f"❌ LỖI: {str(e)}")
    finally:
        # TỐI ƯU: Đóng Driver Pool
        if driver_pool:
            add_log("🔧 Đang đóng Driver Pool...")
            driver_pool.shutdown()
            driver_pool = None
        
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
    
    filepath = os.path.join(UPLOAD_DIR, 'simthanglong_input.csv')
    file.save(filepath)
    
    try:
        df = pd.read_csv(filepath)
        patterns = df.iloc[:, 0].astype(str).tolist()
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
    prefixes = data.get('prefixes', [])  # Không cần prefix cho simthanglong
    
    if not patterns:
        return jsonify({'error': 'Không có patterns để crawl'}), 400
    
    # Start crawl in background thread
    thread = threading.Thread(target=run_crawl, args=(patterns, prefixes))
    thread.daemon = True
    thread.start()
    
    return jsonify({'success': True, 'message': 'Đã bắt đầu crawl từ Simthanglong'})


@app.route('/api/status')
def get_status():
    with crawl_lock:
        return jsonify(crawl_state.copy())


@app.route('/api/download')
def download_results():
    output_path = os.path.join(RESULTS_DIR, 'simthanglong_results.csv')
    if os.path.exists(output_path):
        return send_file(output_path, as_attachment=True, download_name='simthanglong_numbers.csv')
    return jsonify({'error': 'Không có file kết quả'}), 404


@app.route('/api/clear')
def clear_results():
    global crawl_state
    output_path = os.path.join(RESULTS_DIR, 'simthanglong_results.csv')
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
    print("📱 SIMTHANGLONG CRAWLER - Web Interface")
    print("="*60)
    print("🌐 Truy cập: http://localhost:8082")
    print("🔗 Nguồn: simthanglong.vn")
    print("💡 Nhấn Ctrl+C để dừng server")
    print("="*60 + "\n")
    app.run(debug=False, port=8082, threaded=True)
