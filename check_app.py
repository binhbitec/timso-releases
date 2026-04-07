# -*- coding: utf-8 -*-
"""
Phone Checker Web Application - Check số trên simthanglong.vn
Port: 8083
"""

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import os
import threading
import random
import csv
from io import StringIO, BytesIO
from datetime import datetime
import concurrent.futures

app = Flask(__name__)
CORS(app)

# Trạng thái check
check_state = {
    'is_running': False,
    'progress': 0,
    'total': 0,
    'current_phone': '',
    'exists_count': 0,
    'sold_count': 0,
    'error_count': 0,
    'logs': [],
    'results': [],
    'only_existing': True,
    'error': None
}
check_lock = threading.Lock()

# Cấu hình - TỐI ƯU TỐC ĐỘ
DEFAULT_CONCURRENCY = 20  # Tăng từ 5 lên 20
DEFAULT_BATCH_SIZE = 50   # Giảm batch size để response nhanh hơn
DEFAULT_TIMEOUT = 3       # Giảm timeout xuống 3 giây
DEFAULT_RETRY_COUNT = 1   # Chỉ retry 1 lần

# User agents
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0'
]

# Session với connection pooling tối ưu
session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=30,
    pool_maxsize=30,
    max_retries=0  # Tự handle retry
)
session.mount('http://', adapter)
session.mount('https://', adapter)


def get_random_user_agent():
    return random.choice(USER_AGENTS)


def add_log_internal(message):
    """Thêm log với timestamp (không cần lock - gọi từ trong lock)"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    check_state['logs'].append(log_entry)
    # Giữ tối đa 200 logs để xem nhiều hơn
    if len(check_state['logs']) > 200:
        check_state['logs'] = check_state['logs'][-200:]
    print(log_entry)


def add_log(message):
    """Thêm log với timestamp (có lock)"""
    with check_lock:
        add_log_internal(message)


def check_phone_number(phone_number, timeout=DEFAULT_TIMEOUT, retry_count=DEFAULT_RETRY_COUNT):
    """
    Kiểm tra số điện thoại trên simthanglong.vn
    
    Logic kiểm tra (QUAN TRỌNG: thứ tự ưu tiên):
    1. Có form#formOrder -> Số còn tồn tại (ưu tiên cao nhất)
    2. Có section.sim-da-ban hoặc class sim-da-ban -> Số đã bán
    3. Không có form và không có số trong title -> Không tồn tại
    """
    url = f"https://simthanglong.vn/{phone_number}"
    
    headers = {
        'User-Agent': get_random_user_agent(),
        'Accept': 'text/html,application/xhtml+xml',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive'
    }
    
    for attempt in range(retry_count):
        try:
            response = session.get(url, headers=headers, timeout=timeout)
            
            if response.status_code == 200:
                html_text = response.text
                soup = BeautifulSoup(html_text, 'html.parser')
                
                # Kiểm tra xem trang có phải trang chi tiết sim không (có số điện thoại trong title)
                title = soup.find('title')
                title_text = title.text if title else ""
                
                # Nếu title không chứa số điện thoại -> số không tồn tại trên simthanglong
                if phone_number not in title_text and phone_number.lstrip('0') not in title_text:
                    return {"phone": phone_number, "price": "Không có", "status": "Không tồn tại", "success": True}
                
                # ƯU TIÊN 1: Kiểm tra có form đặt hàng -> số còn tồn tại
                # (Đây là cách chính xác nhất để biết số còn bán hay không)
                order_form = soup.select_one("form#formOrder")
                if order_form:
                    # Lấy giá
                    price = "N/A"
                    price_element = soup.select_one("div#price-value")
                    if price_element:
                        price = price_element.text.strip()
                    else:
                        # Tìm pattern giá tiền trong trang
                        import re
                        price_pattern = re.search(r'[\d,.]+\s*₫', html_text)
                        if price_pattern:
                            price = price_pattern.group(0)
                    
                    return {"phone": phone_number, "price": price, "status": "Tồn tại", "success": True}
                
                # ƯU TIÊN 2: Kiểm tra section.sim-da-ban hoặc class sim-da-ban
                if soup.select_one("section.sim-da-ban") or soup.select_one(".sim-da-ban"):
                    return {"phone": phone_number, "price": "Đã bán", "status": "Đã bán", "success": True}
                
                # ƯU TIÊN 3: Kiểm tra có element chứa text "Số đã bán" hoặc "SIM ĐÃ BÁN" trong main content
                main_content = soup.select_one("main#contents")
                if main_content:
                    main_text = main_content.get_text()
                    if "đã bán" in main_text.lower() or "sim đã bán" in main_text.lower():
                        return {"phone": phone_number, "price": "Đã bán", "status": "Đã bán", "success": True}
                
                # Nếu không có form nhưng có giá -> có thể vẫn tồn tại
                if "₫" in html_text:
                    return {"phone": phone_number, "price": "Có giá", "status": "Tồn tại", "success": True}
                
                return {"phone": phone_number, "price": "N/A", "status": "Không xác định", "success": True}
                    
            elif response.status_code == 404:
                return {"phone": phone_number, "price": "Không có", "status": "Không tồn tại", "success": True}
            elif response.status_code == 429:
                time.sleep(1)
                continue
            else:
                continue
        except Exception:
            continue
    
    return {"phone": phone_number, "price": "Lỗi", "status": "Lỗi", "success": False}


def process_batch(phone_numbers, concurrency=DEFAULT_CONCURRENCY):
    """Xử lý một batch số điện thoại"""
    batch_results = []
    batch_logs = []
    batch_exists = 0
    batch_sold = 0
    batch_errors = 0
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        future_to_phone = {executor.submit(check_phone_number, phone): phone for phone in phone_numbers}
        
        # Sử dụng timeout để tránh treo
        done, not_done = concurrent.futures.wait(
            future_to_phone.keys(), 
            timeout=60,  # Timeout 60 giây cho cả batch
            return_when=concurrent.futures.ALL_COMPLETED
        )
        
        # Xử lý các futures đã hoàn thành - KHÔNG dùng lock trong loop
        for future in done:
            phone = future_to_phone[future]
            try:
                result = future.result(timeout=1)
                batch_results.append(result)
                
                # Thu thập log, không write ngay
                if "Tồn tại" in result['status']:
                    batch_exists += 1
                    batch_logs.append(f"✅ {phone} - {result['status']} ({result['price']})")
                elif result['status'] == "Đã bán":
                    batch_sold += 1
                    batch_logs.append(f"❌ {phone} - {result['status']}")
                elif result['status'] == "Lỗi":
                    batch_errors += 1
                    batch_logs.append(f"⚠️ {phone} - {result['status']}")
                else:
                    batch_logs.append(f"❓ {phone} - {result['status']}")
                    
            except Exception as e:
                batch_results.append({"phone": phone, "price": f"Lỗi: {str(e)}", "status": "Lỗi", "success": False})
                batch_errors += 1
                batch_logs.append(f"⚠️ {phone} - Lỗi: {str(e)}")
        
        # Xử lý các futures chưa hoàn thành (bị timeout)
        for future in not_done:
            phone = future_to_phone[future]
            future.cancel()
            batch_results.append({"phone": phone, "price": "Timeout", "status": "Lỗi", "success": False})
            batch_errors += 1
            batch_logs.append(f"⏰ {phone} - Timeout")
    
    # CẬP NHẬT STATE MỘT LẦN sau khi xử lý xong batch - giữ lock ngắn
    with check_lock:
        check_state['current_phone'] = phone_numbers[-1] if phone_numbers else ''
        check_state['progress'] += len(batch_results)
        check_state['exists_count'] += batch_exists
        check_state['sold_count'] += batch_sold
        check_state['error_count'] += batch_errors
        
        # Add logs với timestamp
        timestamp = datetime.now().strftime("%H:%M:%S")
        for log_msg in batch_logs:
            log_entry = f"[{timestamp}] {log_msg}"
            check_state['logs'].append(log_entry)
            print(log_entry)
        
        # Giữ tối đa 200 logs
        if len(check_state['logs']) > 200:
            check_state['logs'] = check_state['logs'][-200:]
    
    return batch_results


def run_check(phones, only_existing=True, concurrency=DEFAULT_CONCURRENCY, batch_size=DEFAULT_BATCH_SIZE):
    """Main check function running in background thread"""
    global check_state
    
    try:
        add_log(f"🔍 Bắt đầu kiểm tra {len(phones)} số điện thoại...")
        
        all_results = []
        total = len(phones)
        batches = [phones[i:i + batch_size] for i in range(0, total, batch_size)]
        
        for batch_index, batch in enumerate(batches):
            batch_start = batch_index * batch_size
            batch_end = min(batch_start + batch_size, total)
            
            add_log(f"📦 Batch {batch_index + 1}/{len(batches)} (số {batch_start + 1} đến {batch_end})")
            
            batch_results = process_batch(batch, concurrency)
            all_results.extend(batch_results)
            
            # Bỏ pause giữa các batch để tăng tốc
        
        # Lọc và lưu kết quả
        with check_lock:
            if only_existing:
                check_state['results'] = [r for r in all_results if "Tồn tại" in r.get('status', '')]
                add_log_internal(f"✅ Hoàn thành! {check_state['exists_count']} số còn tồn tại")
            else:
                check_state['results'] = all_results
                add_log_internal(f"✅ Hoàn thành! Tổng: {len(all_results)}, Tồn tại: {check_state['exists_count']}, Đã bán: {check_state['sold_count']}")
            
            check_state['is_running'] = False
            
    except Exception as e:
        with check_lock:
            add_log_internal(f"❌ Lỗi: {str(e)}")
            check_state['is_running'] = False
            check_state['error'] = str(e)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Upload CSV file containing phone numbers"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'Không có file được tải lên'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'Không có file được chọn'})
    
    try:
        # Thử nhiều encoding khác nhau
        file_content = file.read()
        content = None
        for encoding in ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252']:
            try:
                content = file_content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        
        if content is None:
            return jsonify({'success': False, 'error': 'Không thể đọc file - encoding không hỗ trợ'})
        
        # Đọc CSV
        df = pd.read_csv(StringIO(content), dtype=str)
        
        if df.empty:
            return jsonify({'success': False, 'error': 'File CSV rỗng'})
        
        # Tìm cột số điện thoại
        phone_col = None
        for col in ['Số điện thoại', 'Phone', 'phone', 'SDT', 'sdt', 'so_dien_thoai', 'mobile']:
            if col in df.columns:
                phone_col = col
                break
        if phone_col is None:
            phone_col = df.columns[0]
        
        phones = df[phone_col].astype(str).str.strip().tolist()
        phones = [p for p in phones if p and p.lower() != 'nan' and len(p) >= 9]
        
        add_log(f"📱 Đã tải {len(phones)} số điện thoại từ file")
        
        return jsonify({
            'success': True,
            'phones': phones,
            'count': len(phones)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/start', methods=['POST'])
def start_check():
    """Start checking phone numbers"""
    global check_state
    
    with check_lock:
        if check_state['is_running']:
            return jsonify({'success': False, 'error': 'Đang có quá trình kiểm tra đang chạy'})
    
    data = request.json
    phones = data.get('phones', [])
    only_existing = data.get('only_existing', True)
    concurrency = data.get('concurrency', DEFAULT_CONCURRENCY)
    batch_size = data.get('batch_size', DEFAULT_BATCH_SIZE)
    
    if not phones:
        return jsonify({'success': False, 'error': 'Không có số điện thoại để kiểm tra'})
    
    # Reset state
    with check_lock:
        check_state['is_running'] = True
        check_state['progress'] = 0
        check_state['total'] = len(phones)
        check_state['current_phone'] = ''
        check_state['exists_count'] = 0
        check_state['sold_count'] = 0
        check_state['error_count'] = 0
        check_state['logs'] = []
        check_state['results'] = []
        check_state['only_existing'] = only_existing
        check_state['error'] = None
    
    # Start background thread
    thread = threading.Thread(target=run_check, args=(phones, only_existing, concurrency, batch_size))
    thread.daemon = True
    thread.start()
    
    return jsonify({'success': True, 'message': 'Đã bắt đầu kiểm tra'})


@app.route('/api/status')
def get_status():
    """Get current check status"""
    with check_lock:
        return jsonify({
            'is_running': check_state['is_running'],
            'progress': check_state['progress'],
            'total': check_state['total'],
            'current_phone': check_state['current_phone'],
            'exists_count': check_state['exists_count'],
            'sold_count': check_state['sold_count'],
            'error_count': check_state['error_count'],
            'logs': check_state['logs'][-20:]
        })


@app.route('/api/download')
def download_results():
    """Download check results as CSV"""
    with check_lock:
        results = check_state['results']
    
    if not results:
        return jsonify({'success': False, 'error': 'Không có kết quả để tải'})
    
    # Create CSV
    df = pd.DataFrame([
        {"Số điện thoại": r["phone"], "Giá bán": r["price"], "Trạng thái": r["status"]}
        for r in results
    ])
    
    output = BytesIO()
    df.to_csv(output, index=False, encoding='utf-8-sig', quoting=csv.QUOTE_ALL)
    output.seek(0)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"checked_phones_{timestamp}.csv"
    
    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


@app.route('/api/clear')
def clear_results():
    """Clear all results"""
    global check_state
    
    with check_lock:
        check_state = {
            'is_running': False,
            'progress': 0,
            'total': 0,
            'current_phone': '',
            'exists_count': 0,
            'sold_count': 0,
            'error_count': 0,
            'logs': [],
            'results': [],
            'only_existing': True,
            'error': None
        }
    
    add_log("🗑️ Đã xóa tất cả kết quả")
    return jsonify({'success': True})


if __name__ == '__main__':
    print("\n" + "="*60)
    print("✅ PHONE CHECKER - Web Interface")
    print("="*60)
    print("🌐 Truy cập: http://localhost:8083")
    print("🔗 Nguồn kiểm tra: simthanglong.vn")
    print("💡 Nhấn Ctrl+C để dừng server")
    print("="*60 + "\n")
    app.run(debug=False, port=8083, threaded=True)
