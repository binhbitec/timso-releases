# -*- coding: utf-8 -*-
"""
Phone Crawler - macOS Launcher
Unified launcher for all crawlers with auto browser opening
"""

import os
import sys
import time
import webbrowser
import threading
import signal

# Ensure we can find templates folder when running as bundled app
if getattr(sys, 'frozen', False):
    # Running in a bundle
    bundle_dir = os.path.dirname(sys.executable)
    os.chdir(bundle_dir)
else:
    # Running in normal Python environment
    bundle_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(bundle_dir)

# Import Flask apps
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS

# Create main app
app = Flask(__name__)
CORS(app)

# Set port
PORT = 8080

# Import crawl modules
import importlib.util

def load_module(name, path):
    """Dynamically load a Python module"""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# Load available crawlers
crawlers = {}
crawler_files = {
    'simthanglong': 'simthanglong.py',
    'vinaphone': 'vinaphone_app.py', 
    'mobifone': 'mobifone_app.py',
    'check': 'check_app.py'
}

for name, filename in crawler_files.items():
    filepath = os.path.join(bundle_dir, filename)
    if os.path.exists(filepath):
        try:
            crawlers[name] = load_module(name, filepath)
            print(f"✅ Loaded: {name}")
        except Exception as e:
            print(f"⚠️ Could not load {name}: {e}")

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/sources')
def get_sources():
    """Get available data sources"""
    return jsonify({
        'sources': list(crawlers.keys())
    })

# Proxy routes to individual crawlers based on source parameter
@app.route('/api/upload', methods=['POST'])
def upload_file():
    source = request.args.get('source', 'simthanglong')
    if source in crawlers:
        mod = crawlers[source]
        if hasattr(mod, 'upload_file'):
            return mod.upload_file()
    return jsonify({'error': 'Invalid source'}), 400

@app.route('/api/start', methods=['POST'])
def start_crawl():
    data = request.json or {}
    source = data.get('source', request.args.get('source', 'simthanglong'))
    if source in crawlers:
        mod = crawlers[source]
        if hasattr(mod, 'start_crawl'):
            return mod.start_crawl()
        elif hasattr(mod, 'start_check'):
            return mod.start_check()
    return jsonify({'error': 'Invalid source'}), 400

@app.route('/api/status')
def get_status():
    source = request.args.get('source', 'simthanglong')
    if source in crawlers:
        mod = crawlers[source]
        if hasattr(mod, 'get_status'):
            return mod.get_status()
    return jsonify({'error': 'Invalid source'}), 400

@app.route('/api/download')
def download_results():
    source = request.args.get('source', 'simthanglong')
    if source in crawlers:
        mod = crawlers[source]
        if hasattr(mod, 'download_results'):
            return mod.download_results()
    return jsonify({'error': 'Invalid source'}), 400

@app.route('/api/clear')
def clear_results():
    source = request.args.get('source', 'simthanglong')
    if source in crawlers:
        mod = crawlers[source]
        if hasattr(mod, 'clear_results'):
            return mod.clear_results()
    return jsonify({'error': 'Invalid source'}), 400


def open_browser():
    """Open browser after short delay to let server start"""
    time.sleep(1.5)
    webbrowser.open(f'http://localhost:{PORT}')


def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    print("\n\n👋 Đang tắt ứng dụng...")
    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("\n" + "="*60)
    print("📱 PHONE CRAWLER - Desktop Application")
    print("="*60)
    print(f"🌐 Truy cập: http://localhost:{PORT}")
    print("📦 Các nguồn: " + ", ".join(crawlers.keys()))
    print("💡 Nhấn Ctrl+C để tắt ứng dụng")
    print("="*60 + "\n")
    
    # Start browser in separate thread
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Run Flask app
    app.run(host='127.0.0.1', port=PORT, debug=False, threaded=True)


if __name__ == '__main__':
    main()
