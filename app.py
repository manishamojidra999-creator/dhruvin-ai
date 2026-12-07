import os, re, sys, time, random, sqlite3, socket, urllib.parse, urllib.request, threading
from flask import Flask, request, jsonify, send_from_directory, session
from dotenv import load_dotenv
from google import genai
from google.genai import types

BASE_DIR = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))

app = Flask(__name__, static_folder=BASE_DIR, static_url_path='')
app.secret_key = os.getenv("SECRET_KEY", "dhruvin-ai-otp-secret-key-2026")
gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

GEMINI_MODELS = ['gemini-3.5-flash-lite', 'gemini-3.5-flash', 'gemini-4.8-flash', 'gemini-4.8-pro']
DB_PATH = os.path.join(BASE_DIR, 'users.db')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('CREATE TABLE IF NOT EXISTS mobile_users (id INTEGER PRIMARY KEY AUTOINCREMENT, mobile TEXT UNIQUE NOT NULL, created_at REAL NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS otp_codes (mobile TEXT PRIMARY KEY, otp TEXT NOT NULL, expires_at REAL NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, mobile TEXT NOT NULL, session_id TEXT NOT NULL, title TEXT NOT NULL, sender TEXT NOT NULL, message TEXT NOT NULL, video_id TEXT, video_title TEXT, created_at REAL NOT NULL)')
    conn.commit()
    conn.close()

init_db()

def search_youtube_video(query):
    try:
        search_url = "https://www." + "youtube" + ".com/results?search_query=" + urllib.parse.quote(query)
        req = urllib.request.Request(search_url, headers={'User-Agent': 'Mozilla/5.0'})
        html = urllib.request.urlopen(req, timeout=5).read().decode('utf-8')
        ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        if ids:
            return {"id": ids[0], "title": f"Watch: {query}"}
    except Exception:
        pass
    return None

def save_msg(mobile, sid, title, sender, msg, vid_id=None, vid_title=None):
    conn = sqlite3.connect(DB_PATH)
    conn.execute('INSERT INTO chat_history (mobile, session_id, title, sender, message, video_id, video_title, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (mobile, sid, title, sender, msg, vid_id, vid_title, time.time()))
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/api/status', methods=['GET'])
def auth_status():
    return jsonify({"logged_in": True, "mobile": session['mobile']}) if 'mobile' in session else jsonify({"logged_in": False})

@app.route('/api/send-otp', methods=['POST'])
def send_otp():
    data = request.get_json(silent=True) or {}
    digits = re.sub(r'\D', '', data.get('mobile', '').strip())
    if len(digits) < 10 or len(digits) > 15:
        return jsonify({"error": "Please enter a valid 10-digit mobile number."}), 400
    mobile = f"+91{digits}" if len(digits) == 10 else f"+{digits}"
    otp = f"{random.randint(100000, 999999)}"
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR REPLACE INTO otp_codes (mobile, otp, expires_at) VALUES (?, ?, ?)", (mobile, otp, time.time() + 300))
    conn.commit()
    conn.close()
    print(f"OTP for {mobile}: {otp}")
    return jsonify({"success": True, "mobile": mobile, "demo_otp": otp})

@app.route('/api/verify-otp', methods=['POST'])
def verify_otp():
    data = request.get_json(silent=True) or {}
    mobile, entered = data.get('mobile', '').strip(), data.get('otp', '').strip()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT otp, expires_at FROM otp_codes WHERE mobile = ?", (mobile,))
    row = c.fetchone()
    if not row or time.time() > row[1]:
        conn.close()
        return jsonify({"error": "OTP expired or not found."}), 400
    if entered != row[0]:
        conn.close()
        return jsonify({"error": "Incorrect OTP."}), 401
    c.execute("DELETE FROM otp_codes WHERE mobile = ?", (mobile,))
    c.execute("INSERT OR IGNORE INTO mobile_users (mobile, created_at) VALUES (?, ?)", (mobile, time.time()))
    conn.commit()
    conn.close()
    session['mobile'] = mobile
    return jsonify({"success": True, "mobile": mobile})

@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('mobile', None)
    return jsonify({"success": True})

@app.route('/api/history', methods=['GET'])
def get_history():
    if 'mobile' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('SELECT session_id, title, MAX(created_at) as t FROM chat_history WHERE mobile = ? GROUP BY session_id ORDER BY t DESC LIMIT 25', (session['mobile'],)).fetchall()
    conn.close()
    return jsonify({"sessions": [{"session_id": r[0], "title": r[1]} for r in rows]})

@app.route('/api/history/<session_id>', methods=['GET'])
def get_session_messages(session_id):
    if 'mobile' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('SELECT sender, message, video_id, video_title FROM chat_history WHERE mobile = ? AND session_id = ? ORDER BY id ASC', (session['mobile'], session_id)).fetchall()
    conn.close()
    return jsonify({"messages": [{"sender": r[0], "message": r[1], **({"video": {"id": r[2], "title": r[3]}} if r[2] else {})} for r in rows]})

@app.route('/api/open-chatgpt', methods=['POST'])
def open_chatgpt_window():
    gpt_url = "https://" + "chatgpt" + ".com"
    if os.environ.get("PORT"):
        return jsonify({"mode": "browser", "url": gpt_url})
    try:
        import webview
        webview.create_window(title='ChatGPT - Dhruvin AI', url=gpt_url, width=1100, height=750)
        return jsonify({"mode": "native"})
    except Exception:
        return jsonify({"mode": "browser", "url": gpt_url})

@app.route('/api/chat', methods=['POST'])
def chat():
    if 'mobile' not in session:
        return jsonify({"error": "Please sign in first."}), 401
    mobile = session['mobile']
    data = request.get_json(silent=True) or {}
    msg = data.get('message', '').strip()
    lang = data.get('language', 'English').strip()
    sid = data.get('session_id', 'default').strip()
    if not msg:
        return jsonify({"error": "No message sent"}), 400

    title = msg[:36]
    save_msg(mobile, sid, title, 'user', msg)

    sys_prompt = f"You are Dhruvin AI, a smart personal tutor for Science, Maths, History, and General knowledge. Keep answers concise and under 4 sentences. IMPORTANT: Respond strictly in {lang} using its native script. Never say you cannot show videos."
    yt = search_youtube_video(f"{msg} {lang if lang != 'English' else ''}".strip())
    vid_id, vid_title = (yt["id"], yt["title"]) if yt else (None, None)

    last_err = None
    for m in GEMINI_MODELS:
        try:
            res = gemini_client.models.generate_content(model=m, contents=msg, config=types.GenerateContentConfig(system_instruction=sys_prompt, max_output_tokens=300, temperature=0.7))
            save_msg(mobile, sid, title, 'bot', res.text, vid_id, vid_title)
            return jsonify({"reply": res.text, "model": m, "video": yt})
        except Exception as e:
            last_err = str(e)
    return jsonify({"error": f"Failed: {last_err}"}), 500

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

if __name__ == '__main__':
    port = os.environ.get("PORT")
    if port:
        app.run(host='0.0.0.0', port=int(port))
    else:
        import ctypes, webview
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('dhruvin.ai.assistant.1.0')
        except Exception:
            pass
        print(f"\nOPEN ON MOBILE (Same Wi-Fi): http://{get_local_ip()}:5000\n")
        threading.Thread(target=lambda: app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False), daemon=True).start()
        ico = os.path.join(BASE_DIR, 'logo.ico')
        webview.create_window(title='Dhruvin AI Assistant', url='http://127.0.0.1:5000', width=1150, height=750, min_size=(800, 600))
        webview.start(icon=ico if os.path.exists(ico) else None)
