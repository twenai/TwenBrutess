#!/usr/bin/env python3
"""
TwenBrutes Web Server
Serves the defaced webpage and provides access to penetration test results
"""
from flask import Flask, render_template, jsonify, send_file, send_from_directory
from flask_cors import CORS
import os
import json
import glob
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Configuration
PORT = 5000
HOST = '0.0.0.0'

@app.route('/')
def index():
    """Serve the main TwenBrutes deface page"""
    return send_file('index.html')

@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory('static', filename)

@app.route('/api/reports')
def get_reports():
    """Get list of all penetration test reports"""
    reports = []
    
    # Find all report files
    for report_file in glob.glob('nona_aggressive_report_*.txt'):
        try:
            with open(report_file, 'r') as f:
                content = f.read()
                reports.append({
                    'filename': report_file,
                    'created': os.path.getctime(report_file),
                    'size': os.path.getsize(report_file),
                    'url': f'/api/report/{report_file}'
                })
        except:
            pass
    
    # Also check for other results files
    for result_file in glob.glob('*_results.txt'):
        try:
            with open(result_file, 'r') as f:
                content = f.read()
                reports.append({
                    'filename': result_file,
                    'created': os.path.getctime(result_file),
                    'size': os.path.getsize(result_file),
                    'url': f'/api/report/{result_file}'
                })
        except:
            pass
    
    # Sort by creation time (newest first)
    reports.sort(key=lambda x: x['created'], reverse=True)
    
    return jsonify({
        'success': True,
        'count': len(reports),
        'reports': reports
    })

@app.route('/api/report/<filename>')
def get_report(filename):
    """Get specific report content"""
    try:
        # Validate filename to prevent directory traversal
        if '..' in filename or '/' in filename:
            return jsonify({'error': 'Invalid filename'}), 400
        
        with open(filename, 'r') as f:
            content = f.read()
        
        return jsonify({
            'success': True,
            'filename': filename,
            'content': content
        })
    except FileNotFoundError:
        return jsonify({'error': 'Report not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats')
def get_stats():
    """Get overall statistics"""
    stats = {
        'total_reports': len(glob.glob('nona_aggressive_report_*.txt')),
        'total_result_files': len(glob.glob('env_exploit_results.txt')),
        'git_dump_files': len(glob.glob('git_dump/*')),
        'timestamp': datetime.now().isoformat()
    }
    
    return jsonify({
        'success': True,
        'stats': stats
    })

@app.route('/api/git-dump')
def get_git_dump():
    """Get list of git dump files"""
    git_files = []
    for git_file in glob.glob('git_dump/*'):
        try:
            git_files.append({
                'filename': os.path.basename(git_file),
                'size': os.path.getsize(git_file),
                'url': f'/api/git-file/{os.path.basename(git_file)}'
            })
        except:
            pass
    
    return jsonify({
        'success': True,
        'files': git_files
    })

@app.route('/api/git-file/<filename>')
def get_git_file(filename):
    """Get specific git dump file"""
    try:
        filepath = os.path.join('git_dump', filename)
        
        # Validate filename
        if not os.path.exists(filepath) or '..' in filename:
            return jsonify({'error': 'File not found'}), 404
        
        with open(filepath, 'r', errors='ignore') as f:
            content = f.read()
        
        return jsonify({
            'success': True,
            'filename': filename,
            'content': content[:5000]  # Limit to 5000 chars
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/dashboard')
def dashboard():
    """Serve the results dashboard"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>TwenBrutes - Results Dashboard</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { background: #0f1419; color: #00ff00; font-family: monospace; padding: 20px; }
            .container { max-width: 1200px; margin: 0 auto; }
            h1 { text-shadow: 0 0 20px #00ff00; margin-bottom: 30px; }
            .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px; }
            .stat-box { border: 2px solid #00ff00; padding: 20px; border-radius: 5px; }
            .stat-value { font-size: 2em; color: #00ffff; }
            .reports { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
            .report-item { border: 1px solid #00ff00; padding: 15px; border-radius: 5px; cursor: pointer; transition: all 0.3s; }
            .report-item:hover { background: rgba(0, 255, 0, 0.1); box-shadow: 0 0 10px #00ff00; }
            .report-item-time { font-size: 0.8em; color: #00ffff; }
            button { background: #00ff00; color: #000; border: none; padding: 10px 20px; border-radius: 5px; cursor: pointer; font-family: monospace; }
            button:hover { background: #00ffff; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔥 TwenBrutes Results Dashboard 🔥</h1>
            <div class="stats" id="stats"></div>
            <h2 style="margin: 30px 0 20px 0;">📊 Reports</h2>
            <div class="reports" id="reports"></div>
        </div>
        <script>
            async function loadStats() {
                const res = await fetch('/api/stats');
                const data = await res.json();
                const statsDiv = document.getElementById('stats');
                Object.entries(data.stats).forEach(([key, value]) => {
                    if (key !== 'timestamp') {
                        const box = document.createElement('div');
                        box.className = 'stat-box';
                        box.innerHTML = `<div>${key.replace(/_/g, ' ').toUpperCase()}</div><div class="stat-value">${value}</div>`;
                        statsDiv.appendChild(box);
                    }
                });
            }
            
            async function loadReports() {
                const res = await fetch('/api/reports');
                const data = await res.json();
                const reportsDiv = document.getElementById('reports');
                data.reports.forEach(report => {
                    const item = document.createElement('div');
                    item.className = 'report-item';
                    const date = new Date(report.created * 1000).toLocaleString();
                    item.innerHTML = `
                        <strong>${report.filename}</strong>
                        <div class="report-item-time">${date}</div>
                        <div style="margin-top: 10px; font-size: 0.9em;">Size: ${(report.size / 1024).toFixed(2)} KB</div>
                        <button style="width: 100%; margin-top: 10px;" onclick="viewReport('${report.filename}')">View</button>
                    `;
                    reportsDiv.appendChild(item);
                });
            }
            
            function viewReport(filename) {
                fetch(`/api/report/${filename}`)
                    .then(r => r.json())
                    .then(data => {
                        alert(data.content.substring(0, 500) + '...');
                    });
            }
            
            loadStats();
            loadReports();
        </script>
    </body>
    </html>
    '''

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'service': 'TwenBrutes Server'})

if __name__ == '__main__':
    print("""
╔════════════════════════════════════════════════════╗
║         🔥 TwenBrutes Web Server 🔥              ║
║                                                    ║
║  Main Page:   http://localhost:5000/              ║
║  Dashboard:   http://localhost:5000/dashboard     ║
║  API Reports: http://localhost:5000/api/reports   ║
║  API Stats:   http://localhost:5000/api/stats     ║
╚════════════════════════════════════════════════════╝
    """)
    print(f"\n✅ Server starting on http://0.0.0.0:{PORT}")
    app.run(host=HOST, port=PORT, debug=False)
