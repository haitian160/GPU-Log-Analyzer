from flask import Flask, request, jsonify, render_template
import os
import tempfile
import zipfile
import sys
import threading
import time
import webbrowser

from modules.log_parser import LogParser
from modules.gpu_extractor import GPUExtractor
from modules.xid_analyzer import XIDAnalyzer
from modules.health_checker import HealthChecker

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def open_browser():
    """Open browser after server starts"""
    time.sleep(2)
    webbrowser.open('http://127.0.0.1:5000')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, file.filename)
            file.save(filepath)
            
            parser = LogParser()
            content = parser.parse_file(filepath)
            
            gpu_extractor = GPUExtractor(content)
            gpu_info = gpu_extractor.extract_all()
            
            xid_analyzer = XIDAnalyzer(content)
            xid_analysis = xid_analyzer.analyze()
            
            health_checker = HealthChecker(content)
            health = health_checker.check_health()
            
            return jsonify({
                'gpu_info': gpu_info,
                'xid_analysis': xid_analysis,
                'health': health,
                'raw_log': content[:500000]
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/demo', methods=['GET'])
def demo():
    demo_log_path = '/home/julian/nvidia-bug-report-20260124052559.zip'
    
    if os.path.exists(demo_log_path):
        try:
            parser = LogParser()
            content = parser.parse_file(demo_log_path)
            
            gpu_extractor = GPUExtractor(content)
            gpu_info = gpu_extractor.extract_all()
            
            xid_analyzer = XIDAnalyzer(content)
            xid_analysis = xid_analyzer.analyze()
            
            health_checker = HealthChecker(content)
            health = health_checker.check_health()
            
            return jsonify({
                'gpu_info': gpu_info,
                'xid_analysis': xid_analysis,
                'health': health,
                'raw_log': content[:500000]
            })
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    else:
        return jsonify({'error': 'Demo log not found'}), 404

if __name__ == '__main__':
    is_exe = getattr(sys, 'frozen', False)
    
    if not is_exe:
        threading.Thread(target=open_browser, daemon=True).start()
    
    app.run(debug=False, host='0.0.0.0', port=5000, use_reloader=False)
