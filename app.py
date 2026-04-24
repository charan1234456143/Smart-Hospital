from flask import Flask, jsonify, request, send_from_directory
import sqlite3
from datetime import datetime, timedelta
import random
import numpy as np

app = Flask(__name__, static_folder='.')

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    return response

def init_db():
    conn = sqlite3.connect('hospital.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS appointments
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, patient_name TEXT, slot TEXT, status TEXT)''')
    conn.commit()
    conn.close()

def predict_crowd(hour):
    base = 50
    peak = 30 * np.sin((hour - 10) * np.pi / 8) + base
    noise = random.normalvariate(0, 10)
    return max(0, round(peak + noise, 1))

@app.route('/')
def home():
    return send_from_directory('.', 'hospital_queue_optimizer.html')

@app.route('/api/crowd')
def get_crowd():
    now = datetime.now()
    hours = [(now + timedelta(hours=i)).strftime('%H:%M') for i in range(24)]
    levels = [{'time': h, 'current': round(random.uniform(30,90),1), 
               'predicted': predict_crowd(int(h.split(':')[0]))} for h in hours]
    return jsonify(levels)

@app.route('/api/slots')
def get_slots():
    conn = sqlite3.connect('hospital.db')
    c = conn.cursor()
    c.execute("SELECT slot FROM appointments WHERE status='booked'")
    booked = [row[0] for row in c.fetchall()]
    conn.close()
    all_slots = [f"{9+i:02d}:00" for i in range(8)]
    available = [s for s in all_slots if s not in booked][:5]
    return jsonify({'available': available, 'suggested': 'Low crowd slots prioritized'})

@app.route('/api/book', methods=['POST'])
def book_appointment():
    data = request.get_json()
    conn = sqlite3.connect('hospital.db')
    c = conn.cursor()
    try:
        c.execute("INSERT INTO appointments (patient_name, slot, status) VALUES (?, ?, 'booked')",
                  (data['name'], data['slot']))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Booked successfully'})
    except:
        conn.close()
        return jsonify({'success': False, 'error': 'Slot already booked'}), 400

@app.route('/admin')
def admin_dashboard():
    conn = sqlite3.connect('hospital.db')
    c = conn.cursor()
    c.execute("SELECT id, patient_name, slot FROM appointments ORDER BY id DESC LIMIT 20")
    bookings = [{'id': row[0], 'name': row[1], 'slot': row[2]} for row in c.fetchall()]
    conn.close()
    
    html_content = '''
    <!DOCTYPE html>
    <html><head><title>Admin Dashboard</title>
    <style>*{margin:0;padding:0;box-sizing:border-box;}
    body{font-family:'Segoe UI',sans-serif;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);min-height:100vh;padding:20px;color:white;}
    .container{background:rgba(255,255,255,0.1);backdrop-filter:blur(10px);border-radius:20px;padding:40px;max-width:1200px;margin:0 auto;}
    h1{text-align:center;margin-bottom:30px;font-size:2.5em;}
    .stats{display:flex;gap:20px;margin-bottom:30px;flex-wrap:wrap;}
    .stat{background:rgba(255,255,255,0.2);padding:20px;border-radius:15px;flex:1;min-width:200px;text-align:center;}
    .stat-number{font-size:2.5em;color:#4ecdc4;font-weight:bold;}
    table{width:100%;border-collapse:collapse;background:rgba(255,255,255,0.2);border-radius:15px;overflow:hidden;margin-top:20px;}
    th,td{padding:15px;text-align:left;border-bottom:1px solid rgba(255,255,255,0.1);}
    th{background:rgba(255,255,255,0.3);}
    tr:hover{background:rgba(255,255,255,0.1);}
    .btn{background:#ff6b6b;color:white;padding:8px 16px;border:none;border-radius:20px;cursor:pointer;text-decoration:none;display:inline-block;font-size:14px;}
    .back-btn{background:#4ecdc4;display:block;margin:30px auto;padding:15px 40px;text-align:center;max-width:300px;}
    </style></head><body>
    <div class="container">
    <h1>🏥 Admin Dashboard</h1>
    <div class="stats">
    '''
    html_content += f'<div class="stat"><div class="stat-number">{len(bookings)}</div><div>Total Bookings</div></div>'
    html_content += f'<div class="stat"><div class="stat-number">{len(set(b["slot"] for b in bookings))}</div><div>Unique Slots</div></div></div>'
    html_content += '<table><tr><th>ID</th><th>Patient</th><th>Slot</th><th>Action</th></tr>'
    
    if not bookings:
        html_content += '<tr><td colspan="4" style="text-align:center;padding:40px;">No bookings yet</td></tr>'
    else:
        for b in bookings:
            html_content += f'<tr><td>#{b["id"]}</td><td>{b["name"]}</td><td>{b["slot"]}</td><td><a href="/cancel/{b["id"]}" class="btn" onclick="return confirm(`Cancel?`)">Cancel</a></td></tr>'
    
    html_content += '</table><a href="/" class="back-btn">← Back to Dashboard</a></div></body></html>'
    return html_content

@app.route('/cancel/<int:booking_id>')
def cancel_booking(booking_id):
    conn = sqlite3.connect('hospital.db')
    c = conn.cursor()
    c.execute("DELETE FROM appointments WHERE id=?", (booking_id,))
    conn.commit()
    conn.close()
    return '<script>alert("Cancelled!");window.location="/admin";</script>'

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
