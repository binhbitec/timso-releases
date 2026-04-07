#!/usr/bin/env python3
"""
Script kiểm tra danh sách số điện thoại từ file CSV
và chỉ lưu những số còn tồn tại trên kho số simthanglong.vn
"""

import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import os
import argparse
import concurrent.futures
import random
import csv
from datetime import datetime

# Cấu hình mặc định
DEFAULT_CONCURRENCY = 5  # Số lượng request đồng thời
DEFAULT_BATCH_SIZE = 100  # Số lượng số điện thoại xử lý mỗi batch
DEFAULT_TIMEOUT = 10  # Thời gian timeout cho mỗi request
DEFAULT_RETRY_COUNT = 3  # Số lần thử lại nếu request thất bại

# Danh sách User-Agent để luân phiên
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.1.2 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:90.0) Gecko/20100101 Firefox/90.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36'
]

# Tạo session cho requests
session = requests.Session()


def get_random_user_agent():
    """Lấy User-Agent ngẫu nhiên từ danh sách"""
    return random.choice(USER_AGENTS)


def check_phone_number(phone_number: str, timeout: int = DEFAULT_TIMEOUT, 
                       retry_count: int = DEFAULT_RETRY_COUNT) -> dict:
    """
    Kiểm tra một số điện thoại có tồn tại trên simthanglong.vn không
    
    Args:
        phone_number: Số điện thoại cần kiểm tra
        timeout: Thời gian timeout cho request
        retry_count: Số lần thử lại nếu thất bại
        
    Returns:
        Dictionary chứa thông tin số điện thoại, giá, trạng thái
    """
    url = f"https://simthanglong.vn/{phone_number}"
    
    # Tạo headers với User-Agent ngẫu nhiên
    headers = {
        'User-Agent': get_random_user_agent(),
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1'
    }
    
    # Retry logic
    for attempt in range(retry_count):
        try:
            # Thêm random delay nhỏ để tránh các request đồng thời chính xác
            time.sleep(random.uniform(0.1, 0.3))
            
            # Gửi request GET đến trang web
            response = session.get(url, headers=headers, timeout=timeout)
            
            # Kiểm tra xem request có thành công không
            if response.status_code == 200:
                # Parse nội dung HTML
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Kiểm tra xem số điện thoại có tồn tại không
                exists_element = soup.select_one("#formOrder > section.sim-detail > div > div:nth-child(1) > div:nth-child(2)")
                not_exists_element = soup.select_one("#contents > div > section.sim-da-ban > div > div > div:nth-child(2)")
                
                if exists_element:
                    # Số điện thoại tồn tại
                    price_element = soup.select_one("div#price-value.lbl-content-detail.sim-price")
                    if price_element:
                        price = price_element.text.strip()
                        status = "Tồn tại"
                    else:
                        price = "Không tìm thấy giá"
                        status = "Tồn tại (không có giá)"
                elif not_exists_element:
                    # Số điện thoại đã bán
                    price_element = soup.select_one("div.lbl-content-detail.sim-price")
                    if not price_element:
                        price_element = soup.select_one("div.Ibl-content-detail.sim-price")
                    
                    if price_element:
                        price = price_element.text.strip()
                    else:
                        price = "Không tìm thấy giá"
                    status = "Đã bán"
                else:
                    # Không tìm thấy cả hai element
                    price = "Không xác định"
                    status = "Không xác định"
                
                return {"phone": phone_number, "price": price, "status": status, "success": True}
            elif response.status_code == 429:  # Too Many Requests
                # Tăng thời gian chờ nếu bị rate limiting
                wait_time = 5 * (attempt + 1)
                time.sleep(wait_time)
                continue
            else:
                # Thử lại nếu không phải lỗi 429
                continue
        except (requests.exceptions.RequestException, Exception) as e:
            # Lỗi kết nối hoặc lỗi khác, thử lại
            time.sleep(1)
            continue
    
    # Nếu tất cả các lần thử đều thất bại
    return {"phone": phone_number, "price": "Lỗi kết nối", "status": "Lỗi", "success": False}


def process_batch(phone_numbers: list, concurrency: int = DEFAULT_CONCURRENCY,
                  timeout: int = DEFAULT_TIMEOUT, retry_count: int = DEFAULT_RETRY_COUNT,
                  verbose: bool = True) -> list:
    """
    Xử lý một batch số điện thoại song song
    
    Args:
        phone_numbers: Danh sách số điện thoại cần kiểm tra
        concurrency: Số lượng request đồng thời
        timeout: Thời gian timeout cho mỗi request
        retry_count: Số lần thử lại nếu thất bại
        verbose: Có in kết quả ra console không
        
    Returns:
        Danh sách kết quả kiểm tra
    """
    results = []
    
    # Sử dụng ThreadPoolExecutor để gửi nhiều request đồng thời
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        # Tạo danh sách future cho các request
        future_to_phone = {
            executor.submit(check_phone_number, phone, timeout, retry_count): phone 
            for phone in phone_numbers
        }
        
        # Xử lý kết quả khi hoàn thành
        for future in concurrent.futures.as_completed(future_to_phone):
            phone = future_to_phone[future]
            try:
                result = future.result()
                results.append(result)
                
                # Hiển thị kết quả nếu verbose
                if verbose:
                    status_icon = "✓" if "Tồn tại" in result['status'] else "✗"
                    print(f"{status_icon} {phone}: {result['status']} - Giá: {result['price']}")
            except Exception as e:
                results.append({"phone": phone, "price": f"Lỗi: {str(e)}", "status": "Lỗi", "success": False})
                if verbose:
                    print(f"✗ {phone}: Lỗi - {str(e)}")
    
    return results


def check_numbers_from_csv(input_file: str, output_file: str = None,
                           only_existing: bool = True,
                           concurrency: int = DEFAULT_CONCURRENCY,
                           batch_size: int = DEFAULT_BATCH_SIZE,
                           timeout: int = DEFAULT_TIMEOUT,
                           retry_count: int = DEFAULT_RETRY_COUNT,
                           phone_column: str = None,
                           verbose: bool = True) -> pd.DataFrame:
    """
    Kiểm tra danh sách số điện thoại từ file CSV
    
    Args:
        input_file: Đường dẫn file CSV đầu vào
        output_file: Đường dẫn file CSV đầu ra (mặc định tự động tạo)
        only_existing: Chỉ lưu những số còn tồn tại (True) hoặc tất cả (False)
        concurrency: Số lượng request đồng thời
        batch_size: Số lượng số điện thoại xử lý mỗi batch
        timeout: Thời gian timeout cho mỗi request
        retry_count: Số lần thử lại nếu thất bại
        phone_column: Tên cột chứa số điện thoại (mặc định tự động xác định)
        verbose: Có in kết quả ra console không
        
    Returns:
        DataFrame chứa kết quả kiểm tra
    """
    # Đọc file CSV
    print(f"📂 Đang đọc file CSV: {input_file}")
    try:
        df = pd.read_csv(input_file, dtype=str)
        print(f"✓ Đã đọc thành công file CSV với {len(df)} dòng.")
    except Exception as e:
        print(f"✗ Lỗi khi đọc file CSV: {str(e)}")
        return None
    
    # Xác định cột chứa số điện thoại
    if phone_column and phone_column in df.columns:
        phone_col = phone_column
    elif 'Số điện thoại' in df.columns:
        phone_col = 'Số điện thoại'
    elif 'Phone' in df.columns:
        phone_col = 'Phone'
    elif 'phone' in df.columns:
        phone_col = 'phone'
    elif 'SDT' in df.columns:
        phone_col = 'SDT'
    else:
        # Sử dụng cột đầu tiên làm mặc định
        phone_col = df.columns[0]
    
    print(f"📱 Sử dụng cột '{phone_col}' để lấy số điện thoại")
    
    # Lấy danh sách số điện thoại
    phone_numbers = df[phone_col].astype(str).str.strip().tolist()
    # Loại bỏ các giá trị rỗng hoặc nan
    phone_numbers = [p for p in phone_numbers if p and p.lower() != 'nan']
    total_numbers = len(phone_numbers)
    print(f"📊 Tổng số điện thoại cần kiểm tra: {total_numbers}")
    
    # Khởi tạo danh sách kết quả
    all_results = []
    
    # Tạo file output nếu chưa được chỉ định
    if not output_file:
        base_name = os.path.splitext(os.path.basename(input_file))[0]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = "_ConTonTai" if only_existing else "_Checked"
        output_file = os.path.join(os.path.dirname(input_file), f"{base_name}{suffix}_{timestamp}.csv")
    
    # Bắt đầu đo thời gian
    start_time = time.time()
    
    # Xử lý theo batch
    batches = [phone_numbers[i:i + batch_size] for i in range(0, total_numbers, batch_size)]
    
    for batch_index, batch in enumerate(batches):
        batch_start = batch_index * batch_size
        batch_end = min(batch_start + batch_size, total_numbers)
        
        print(f"\n📦 Xử lý batch {batch_index + 1}/{len(batches)} (số {batch_start + 1} đến {batch_end} / {total_numbers})")
        progress = (batch_end / total_numbers * 100)
        print(f"📈 Tiến độ: {progress:.1f}%")
        
        # Xử lý batch hiện tại
        batch_results = process_batch(batch, concurrency, timeout, retry_count, verbose)
        all_results.extend(batch_results)
        
        # Hiển thị thời gian đã trôi qua
        elapsed_time = time.time() - start_time
        elapsed_str = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))
        print(f"⏱️  Thời gian đã trôi qua: {elapsed_str}")
        
        # Ước tính thời gian còn lại
        if batch_index > 0:
            avg_time_per_batch = elapsed_time / (batch_index + 1)
            remaining_batches = len(batches) - (batch_index + 1)
            est_remaining_time = avg_time_per_batch * remaining_batches
            est_remaining_str = time.strftime("%H:%M:%S", time.gmtime(est_remaining_time))
            print(f"⏳ Ước tính thời gian còn lại: {est_remaining_str}")
        
        # Thêm khoảng thời gian nghỉ giữa các batch để tránh bị block
        if batch_index < len(batches) - 1:
            pause_time = random.uniform(1.0, 3.0)
            print(f"💤 Tạm dừng {pause_time:.1f}s trước batch tiếp theo...")
            time.sleep(pause_time)
    
    # Tính tổng thời gian
    total_elapsed = time.time() - start_time
    total_elapsed_str = time.strftime("%H:%M:%S", time.gmtime(total_elapsed))
    
    print(f"\n✅ Đã hoàn thành! Tổng thời gian: {total_elapsed_str}")
    
    # Tạo DataFrame kết quả
    results_df = pd.DataFrame([
        {"Số điện thoại": r["phone"], "Giá bán": r["price"], "Trạng thái": r["status"]}
        for r in all_results
    ])
    
    # Đảm bảo số điện thoại được xử lý như chuỗi
    results_df["Số điện thoại"] = results_df["Số điện thoại"].astype(str)
    
    # Thống kê
    if len(results_df) > 0:
        print("\n📊 Thống kê:")
        total = len(results_df)
        existing = len(results_df[results_df["Trạng thái"].str.contains("Tồn tại", na=False)])
        sold = len(results_df[results_df["Trạng thái"] == "Đã bán"])
        errors = len(results_df[results_df["Trạng thái"] == "Lỗi"])
        
        print(f"  - Tổng số: {total}")
        print(f"  - Số tồn tại: {existing} ({existing/total*100:.1f}%)")
        print(f"  - Số đã bán: {sold} ({sold/total*100:.1f}%)")
        print(f"  - Số lỗi: {errors} ({errors/total*100:.1f}%)")
    
    # Lọc chỉ những số còn tồn tại nếu cần
    if only_existing:
        existing_df = results_df[results_df["Trạng thái"].str.contains("Tồn tại", na=False)].copy()
        print(f"\n📝 Lưu {len(existing_df)} số còn tồn tại vào file: {output_file}")
        existing_df.to_csv(output_file, index=False, quoting=csv.QUOTE_ALL)
        return existing_df
    else:
        print(f"\n📝 Lưu tất cả {len(results_df)} kết quả vào file: {output_file}")
        results_df.to_csv(output_file, index=False, quoting=csv.QUOTE_ALL)
        return results_df


def main():
    """Hàm chính để chạy script từ command line"""
    parser = argparse.ArgumentParser(
        description="Kiểm tra danh sách số điện thoại từ file CSV và lưu những số còn tồn tại",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ví dụ sử dụng:
  python check_numbers.py input.csv
  python check_numbers.py input.csv -o output.csv
  python check_numbers.py input.csv --all  # Lưu tất cả kết quả (không chỉ số tồn tại)
  python check_numbers.py input.csv -c 10 -b 50  # Tăng concurrency và giảm batch size
        """
    )
    
    parser.add_argument("input_file", help="Đường dẫn file CSV chứa danh sách số điện thoại")
    parser.add_argument("-o", "--output", help="Đường dẫn file CSV đầu ra (mặc định tự động tạo)", default=None)
    parser.add_argument("--all", action="store_true", help="Lưu tất cả kết quả thay vì chỉ số tồn tại")
    parser.add_argument("-c", "--concurrency", type=int, default=DEFAULT_CONCURRENCY,
                        help=f"Số lượng request đồng thời (mặc định: {DEFAULT_CONCURRENCY})")
    parser.add_argument("-b", "--batch-size", type=int, default=DEFAULT_BATCH_SIZE,
                        help=f"Số lượng số điện thoại xử lý mỗi batch (mặc định: {DEFAULT_BATCH_SIZE})")
    parser.add_argument("-t", "--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help=f"Thời gian timeout cho mỗi request (mặc định: {DEFAULT_TIMEOUT}s)")
    parser.add_argument("-r", "--retry", type=int, default=DEFAULT_RETRY_COUNT,
                        help=f"Số lần thử lại nếu request thất bại (mặc định: {DEFAULT_RETRY_COUNT})")
    parser.add_argument("--column", help="Tên cột chứa số điện thoại (mặc định tự động xác định)", default=None)
    parser.add_argument("-q", "--quiet", action="store_true", help="Chế độ yên lặng (không in chi tiết từng số)")
    
    args = parser.parse_args()
    
    # Kiểm tra file đầu vào tồn tại
    if not os.path.exists(args.input_file):
        print(f"✗ Lỗi: Không tìm thấy file '{args.input_file}'")
        return
    
    # Chạy kiểm tra
    check_numbers_from_csv(
        input_file=args.input_file,
        output_file=args.output,
        only_existing=not args.all,
        concurrency=args.concurrency,
        batch_size=args.batch_size,
        timeout=args.timeout,
        retry_count=args.retry,
        phone_column=args.column,
        verbose=not args.quiet
    )


if __name__ == "__main__":
    main()
