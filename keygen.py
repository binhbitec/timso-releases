import random
import string
import argparse

def generate_key():
    parts = ['TS']
    for _ in range(3):
        parts.append(''.join(random.choices(string.ascii_uppercase + string.digits, k=4)))
    return '-'.join(parts)

def main():
    parser = argparse.ArgumentParser(description="Tạo License Key ngẫu nhiên cho phần mềm Tìm Số")
    parser.add_argument('-n', '--num', type=int, default=1, help="Số lượng key cần tạo (mặc định: 1)")
    args = parser.parse_args()

    print(f"\n🔑 ĐANG TẠO {args.num} LICENSE KEY 🔑\n" + "-"*30)
    for i in range(args.num):
        key = generate_key()
        print(f"{i+1:02d}. {key}")
    print("-"*30 + "\nHãy copy các Key này và dán vào Google Sheets.\n")

if __name__ == "__main__":
    main()
