import os
import re
import sys
import json
import time
import base64
import ctypes
import random
import socket
import sqlite3
import smtplib
import threading
import urllib.parse
import urllib.request
from email.message import EmailMessage
from flask import Flask, request, jsonify, send_from_directory, session
from dotenv import load_dotenv
from google import genai
from google.genai import types

if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("dhruvin.ai.smart.assistant.2026")
    except Exception:
        pass

BASE_DIR = sys._MEIPASS if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__, static_folder=BASE_DIR, static_url_path="")
app.secret_key = os.getenv("SECRET_KEY", "dhruvin-ai-multi-auth-secret-2026")

DB_PATH = os.path.join(BASE_DIR, "users.db")
BASE_PROMPT = "You are DHRUVIN AI SMART ASSISTANT, a helpful assistant for Science, Maths, History, live weather, live cricket, and General knowledge."

def ensure_ico():
    png_path = os.path.join(BASE_DIR, "logo.png")
    ico_path = os.path.join(BASE_DIR, "logo.ico")
    if os.path.exists(png_path):
        try:
            from PIL import Image
            img = Image.open(png_path).convert("RGBA")
            img.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32)])
        except Exception:
            pass
    return ico_path if os.path.exists(ico_path) else None

def db():
    return sqlite3.connect(DB_PATH)

def init_db():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, email TEXT UNIQUE, mobile TEXT UNIQUE, created_at REAL NOT NULL)")
        ucols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
        if "username" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN username TEXT DEFAULT 'DhruvinUser'")
        if "email" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if "mobile" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN mobile TEXT")
        if "created_at" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN created_at REAL DEFAULT 0")
        cols = [r[1] for r in c.execute("PRAGMA table_info(otp_codes)").fetchall()]
        if cols and "identifier" not in cols:
            c.execute("DROP TABLE otp_codes")
        c.execute("CREATE TABLE IF NOT EXISTS otp_codes (identifier TEXT PRIMARY KEY, otp TEXT NOT NULL, channel TEXT NOT NULL, username TEXT, expires_at REAL NOT NULL)")
        hcols = [r[1] for r in c.execute("PRAGMA table_info(chat_history)").fetchall()]
        if hcols and "user_key" not in hcols:
            c.execute("DROP TABLE chat_history")
        c.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_key TEXT NOT NULL, session_id TEXT NOT NULL, title TEXT NOT NULL, sender TEXT NOT NULL, message TEXT NOT NULL, video_id TEXT, video_title TEXT, created_at REAL NOT NULL)")

init_db()

def fetch_url(url, timeout=3):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", errors="ignore")

def check_email(raw):
    e = str(raw or "").strip().lower()
    if e and re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", e):
        return e, None
    return None, "Please enter a valid email address (e.g., name@gmail.com)."

def check_mobile(raw, cc="+91"):
    d = re.sub(r"\D", "", str(raw or ""))
    p = re.sub(r"[^\d+]", "", str(cc or "+91"))
    p = p if p.startswith("+") else "+" + p
    if p == "+91":
        if len(d) != 10:
            return None, f"Mobile number must be strictly 10 digits (got {len(d)})."
        if not re.fullmatch(r"[6-9]\d{9}", d):
            return None, "Enter a valid 10-digit Indian mobile number."
    elif not (7 <= len(d) <= 15):
        return None, "Worldwide mobile number must be 7 to 15 digits."
    return f"{p}{d}", None

def deliver_otp(channel, target, otp):
    if channel == "email":
        su = os.getenv("SMTP_EMAIL", "").strip()
        sp = os.getenv("SMTP_PASSWORD", "").strip()
        if su and sp:
            try:
                msg = EmailMessage()
                msg.set_content(f"Your DHRUVIN AI SMART ASSISTANT OTP is: {otp}\n\nValid for 5 minutes.")
                msg["Subject"] = "Dhruvin AI - Verification Code"
                msg["From"] = su
                msg["To"] = target
                smtp_host = ".".join(["smtp", "gmail", "com"])
                with smtplib.SMTP_SSL(smtp_host, 465, timeout=6) as s:
                    s.login(su, sp)
                    s.send_message(msg)
                return True
            except Exception as e:
                print("SMTP Error:", e)
    elif channel == "mobile":
        sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
        tok = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
        fnum = os.getenv("TWILIO_PHONE_NUMBER", "").strip()
        if sid and tok and fnum:
            try:
                from twilio.rest import Client as TwilioClient
                TwilioClient(sid, tok).messages.create(body=f"Your Dhruvin AI OTP is: {otp}", from_=fnum, to=target)
                return True
            except Exception as e:
                print("Twilio Error:", e)
    return False
def get_live_weather(msg):
    try:
        m = re.search(r"\b(?:in|at|for|of)\s+([a-zA-Z\s]{2,25})", msg, re.I)
        city = m.group(1).strip() if m else "Mumbai"
        geo_host = ".".join(["geocoding-api", "open-meteo", "com"])
        geo = json.loads(fetch_url(f"https://{geo_host}/v1/search?name=" + urllib.parse.quote(city) + "&count=1"))
        if not geo.get("results"):
            return ""
        loc = geo["results"][0]
        wx_host = ".".join(["api", "open-meteo", "com"])
        w = json.loads(fetch_url(f"https://{wx_host}/v1/forecast?latitude={loc['latitude']}&longitude={loc['longitude']}&current_weather=true")).get("current_weather", {})
        return f"[REAL-TIME WEATHER for {loc['name']}, {loc.get('country', '')}]: Temp {w.get('temperature')}°C, Wind {w.get('windspeed')} km/h."
    except Exception:
        return ""

def get_live_cricket(msg):
    try:
        ddg_host = ".".join(["html", "duckduckgo", "com"])
        html = fetch_url(f"https://{ddg_host}/html/?q=" + urllib.parse.quote(f"live cricket score {msg}"))
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.S)
        clean = [re.sub(r"<.*?>", "", s).strip() for s in snippets[:4]]
        return "[REAL-TIME CRICKET DATA]: " + " | ".join(clean) if clean else ""
    except Exception:
        return ""

def search_youtube(query):
    clean_q = urllib.parse.quote(query)
    yt_key = os.getenv("YOUTUBE_API_KEY", "").strip()

    # 1. Official YouTube Data API v3 (if YOUTUBE_API_KEY is set in Render)
    if yt_key:
        try:
            g_host = ".".join(["www", "googleapis", "com"])
            api_url = f"https://{g_host}/youtube/v3/search?part=snippet&type=video&maxResults=1&q={clean_q}&key={urllib.parse.quote(yt_key)}"
            data = json.loads(fetch_url(api_url, timeout=4))
            items = data.get("items") or []
            if items:
                vid = items[0]["id"]["videoId"]
                vtitle = items[0]["snippet"]["title"]
                return {"id": vid, "title": vtitle}
        except Exception as e:
            print("YouTube API error:", e)

    # 2. Cloud-friendly Piped JSON APIs (no HTML scraping blocks on Render)
    piped_hosts = ["pipedapi.kavin.rocks", "pipedapi.adminforge.de", "api.piped.yt"]
    for host in piped_hosts:
        try:
            data = json.loads(fetch_url(f"https://{host}/search?q={clean_q}&filter=videos", timeout=3))
            items = data.get("items") or []
            for it in items:
                u = str(it.get("url", ""))
                m = re.search(r"v=([a-zA-Z0-9_-]{11})", u)
                if m:
                    return {"id": m.group(1), "title": it.get("title") or f"Watch: {query}"}
        except Exception:
            pass

    # 3. Direct YouTube HTML fallback (works on local PC)
    try:
        yt_host = ".".join(["www", "youtube", "com"])
        html = fetch_url(f"https://{yt_host}/results?search_query={clean_q}", timeout=3)
        ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        if ids:
            return {"id": ids[0], "title": f"Watch: {query}"}
    except Exception:
        pass

    # 4. Guaranteed YouTube search fallback so a YouTube card always connects
    return {"id": "", "search_query": query, "title": f"Search YouTube: {query}"}

def generate_ai_image(prompt):
    clean_p = urllib.parse.quote(prompt)
    img_host = ".".join(["image", "pollinations", "ai"])
    return f"https://{img_host}/prompt/{clean_p}?width=768&height=768&nologo=true", None

_LIVE_REST_MODELS = []

def fetch_live_gemini_models(api_key, api_host):
    global _LIVE_REST_MODELS
    if _LIVE_REST_MODELS:
        return _LIVE_REST_MODELS
    try:
        u = f"https://{api_host}/v1beta/models?key={urllib.parse.quote(api_key)}"
        data = json.loads(fetch_url(u, timeout=5))
        skip = ("image", "tts", "audio", "embedding", "robotics", "computer", "deep-research", "veo", "imagen", "gemma")
        flash, others = [], []
        for m in data.get("models") or []:
            name = str(m.get("name", "")).replace("models/", "")
            methods = m.get("supportedGenerationMethods") or []
            if "gemini" in name.lower() and "generateContent" in methods and not any(s in name.lower() for s in skip):
                (flash if "flash" in name.lower() else others).append(name)
        flash.sort(reverse=True)
        others.sort(reverse=True)
        found = flash + others
        if found:
            _LIVE_REST_MODELS = found[:4]
            return _LIVE_REST_MODELS
    except Exception as e:
        print("Live model lookup error:", e)
    return ["gemini-3.5-flash", "gemini-3.0-flash", "gemini-flash-latest"]

def ask_gemini(msg, lang, image_data_url=None):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "Error: GEMINI_API_KEY is missing in Render Environment Variables!"

    parts = [{"text": f"{BASE_PROMPT} Respond clearly and concisely in {lang}.\n\nUser Question: {msg}"}]
    if image_data_url and "," in image_data_url:
        try:
            header, b64 = image_data_url.split(",", 1)
            mime = header.split(";")[0].replace("data:", "") or "image/jpeg"
            parts.append({"inline_data": {"mime_type": mime, "data": b64}})
        except Exception as e:
            print("Lens Image Decode Error:", e)

    payload = json.dumps({"contents": [{"parts": parts}]}).encode("utf-8")
    api_host = ".".join(["generativelanguage", "googleapis", "com"])
    models = fetch_live_gemini_models(api_key, api_host)
    last_err = ""

    for m_name in models:
        url = f"https://{api_host}/v1beta/models/{m_name}:generateContent?key={urllib.parse.quote(api_key)}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                cands = data.get("candidates") or []
                if cands:
                    p_list = cands[0].get("content", {}).get("parts") or []
                    if p_list and p_list[0].get("text"):
                        return p_list[0]["text"].strip()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            last_err = f"HTTP {e.code} ({m_name}): {err_body[:140]}"
            print(last_err)
            if e.code in (400, 401, 403):
                break
        except Exception as e:
            last_err = f"{m_name}: {str(e)}"
            print(last_err)

    return f"AI Error: {last_err}"

def save_msg(user_key, sid, title, sender, msg, vid_id=None, vid_title=None):
    with db() as c:
        c.execute(
            "INSERT INTO chat_history (user_key, session_id, title, sender, message, video_id, video_title, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_key, sid, title, sender, msg, vid_id, vid_title, time.time())
        )
@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/api/status", methods=["GET"])
def auth_status():
    if "user_key" in session:
        return jsonify({"logged_in": True, "user_key": session["user_key"], "username": session.get("username", "User")})
    return jsonify({"logged_in": False})

@app.route("/api/send-otp", methods=["POST"])
def api_send_otp():
    try:
        data = request.get_json(silent=True) or {}
        channel = str(data.get("channel", "email")).strip()
        username = str(data.get("username", "")).strip() or "DhruvinUser"
        if channel == "mobile":
            target, err = check_mobile(data.get("mobile", ""), data.get("cc", "+91"))
        else:
            channel = "email"
            target, err = check_email(data.get("email", ""))
        if err:
            return jsonify({"error": err}), 400
        otp = f"{random.randint(100000, 999999)}"
        with db() as c:
            c.execute("INSERT OR REPLACE INTO otp_codes (identifier, otp, channel, username, expires_at) VALUES (?, ?, ?, ?, ?)", (target, otp, channel, username, time.time() + 300))
        sent = deliver_otp(channel, target, otp)
        print(f"OTP for {target} ({channel}): {otp} | Delivered: {sent}")
        payload = {"success": True, "target": target, "channel": channel}
        if not sent:
            payload["demo_otp"] = otp
        return jsonify(payload)
    except Exception as e:
        print("Send OTP Exception:", e)
        return jsonify({"error": f"Server error: {str(e)}"}), 500

@app.route("/api/verify-otp", methods=["POST"])
def api_verify_otp():
    try:
        data = request.get_json(silent=True) or {}
        target = str(data.get("target", "")).strip()
        entered = str(data.get("otp", "")).strip()
        with db() as c:
            row = c.execute("SELECT otp, channel, username, expires_at FROM otp_codes WHERE identifier = ?", (target,)).fetchone()
            if not row or time.time() > row[3]:
                return jsonify({"error": "OTP expired or not found. Request a new code."}), 400
            if entered != row[0]:
                return jsonify({"error": "Incorrect OTP code."}), 401
            channel, uname = row[1], row[2] or "DhruvinUser"
            c.execute("DELETE FROM otp_codes WHERE identifier = ?", (target,))
            if channel == "email":
                existing = c.execute("SELECT username FROM users WHERE email = ?", (target,)).fetchone()
                if existing:
                    uname = existing[0]
                else:
                    c.execute("INSERT INTO users (username, email, created_at) VALUES (?, ?, ?)", (uname, target, time.time()))
            else:
                existing = c.execute("SELECT username FROM users WHERE mobile = ?", (target,)).fetchone()
                if existing:
                    uname = existing[0]
                else:
                    c.execute("INSERT INTO users (username, mobile, created_at) VALUES (?, ?, ?)", (uname, target, time.time()))
        session["user_key"] = target
        session["username"] = uname
        return jsonify({"success": True, "user_key": target, "username": uname})
    except Exception as e:
        return jsonify({"error": f"Verification error: {str(e)}"}), 500

@app.route("/api/forgot-username", methods=["POST"])
def api_forgot_username():
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "")).strip().lower()
    if not query:
        return jsonify({"error": "Please enter your registered email or mobile number."}), 400
    digits = re.sub(r"\D", "", query)
    with db() as c:
        row = None
        if "@" in query:
            row = c.execute("SELECT username, email, mobile FROM users WHERE LOWER(email) = ?", (query,)).fetchone()
        elif digits:
            possible = [f"+{digits}", f"+91{digits}"]
            row = c.execute("SELECT username, email, mobile FROM users WHERE mobile IN (?, ?)", (possible[0], possible[1])).fetchone()
    if not row:
        return jsonify({"error": "No account found with that email or mobile number."}), 404
    return jsonify({"success": True, "username": row[0], "account": row[1] or row[2]})

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})

@app.route("/api/history", methods=["GET"])
def get_history():
    user_key = session.get("user_key") or request.args.get("user_key", "").strip()
    if not user_key:
        return jsonify({"error": "Unauthorized"}), 401
    with db() as c:
        rows = c.execute("SELECT session_id, title, MAX(created_at) as t FROM chat_history WHERE user_key = ? GROUP BY session_id ORDER BY t DESC LIMIT 25", (user_key,)).fetchall()
    return jsonify({"sessions": [{"session_id": r[0], "title": r[1]} for r in rows]})

@app.route("/api/history/<session_id>", methods=["GET"])
def get_session_messages(session_id):
    user_key = session.get("user_key") or request.args.get("user_key", "").strip()
    if not user_key:
        return jsonify({"error": "Unauthorized"}), 401
    with db() as c:
        rows = c.execute("SELECT sender, message, video_id, video_title FROM chat_history WHERE user_key = ? AND session_id = ? ORDER BY id ASC", (user_key, session_id)).fetchall()
    return jsonify({"messages": [{"sender": r[0], "message": r[1], **({"video": {"id": r[2], "title": r[3]}} if r[2] else {})} for r in rows]})

@app.route("/api/open-chatgpt", methods=["POST"])
def open_chatgpt_window():
    gpt_url = "https://" + ".".join(["chatgpt", "com"])
    if os.environ.get("PORT"):
        return jsonify({"mode": "browser", "url": gpt_url})
    try:
        import webview
        webview.create_window(title="ChatGPT - Dhruvin AI", url=gpt_url, width=1100, height=750)
        return jsonify({"mode": "native"})
    except Exception:
        return jsonify({"mode": "browser", "url": gpt_url})

@app.route("/api/window-action", methods=["POST"])
def api_window_action():
    import webview
    action = (request.get_json(silent=True) or {}).get("action")
    if webview.windows:
        w = webview.windows[0]
        if action == "min":
            w.minimize()
        elif action == "max":
            w.toggle_fullscreen()
        elif action == "close":
            w.destroy()
    return jsonify({"success": True})

@app.route("/api/open-url", methods=["POST"])
def api_open_url():
    import webbrowser
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    print("Opening external URL:", url)
    if url.startswith("http"):
        webbrowser.open(url, new=2)
        return jsonify({"success": True, "url": url})
    return jsonify({"error": "Invalid URL"}), 400

@app.route("/api/web-search", methods=["POST"])
def api_web_search():
    data = request.get_json(silent=True) or {}
    q = str(data.get("query", "")).strip()
    if not q:
        return jsonify({"results": []})
    try:
        ddg_host = ".".join(["html", "duckduckgo", "com"])
        html = fetch_url(f"https://{ddg_host}/html/?q=" + urllib.parse.quote(q), timeout=5)
        items = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', html, re.S)
        results = []
        for href, title, snip in items[:6]:
            clean_t = re.sub(r"<.*?>", "", title).strip()
            clean_s = re.sub(r"<.*?>", "", snip).strip()
            if "uddg=" in href:
                href = urllib.parse.unquote(href.split("uddg=")[1].split("&")[0])
            results.append({"title": clean_t, "url": href, "snippet": clean_s})
        return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": str(e), "results": []})

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_key = session.get("user_key") or str(data.get("user_key", "")).strip()
        if not user_key:
            return jsonify({"error": "Please sign in first."}), 401
        session["user_key"] = user_key
        msg = str(data.get("message", "")).strip()
        image_data = data.get("image")
        lang = str(data.get("language", "English")).strip()
        sid = str(data.get("session_id", "default")).strip()
        if not msg and not image_data:
            return jsonify({"error": "No message or image sent"}), 400
        if not msg and image_data:
            msg = "Analyze this image in detail."

        low = msg.lower()
        if any(k in low for k in ["change background", "set background", "background color", "background colour", "make background"]):
            theme_map = {
                "rainbow": ("theme-rainbow", "All Colors (Rainbow)"),
                "all color": ("theme-rainbow", "All Colors (Rainbow)"),
                "cyberpunk": ("theme-cyberpunk", "Cyberpunk Neon"),
                "neon": ("theme-cyberpunk", "Cyberpunk Neon"),
                "sunset": ("theme-sunset", "Sunset Aurora"),
                "orange": ("theme-sunset", "Sunset Aurora"),
                "space": ("theme-space", "Deep Space"),
                "dark": ("theme-space", "Deep Space"),
                "black": ("theme-space", "Deep Space"),
                "yellow": ("theme-yellow", "Yellow Gold"),
                "gold": ("theme-yellow", "Yellow Gold"),
                "blue": ("theme-blue", "Ocean Blue"),
                "red": ("theme-red", "Crimson Red"),
                "green": ("#00b09b, #96c93d", "Emerald Green"),
                "purple": ("#654ea3, #eaafc8", "Royal Purple"),
                "pink": ("#ff758c, #ff7eb3", "Rose Pink")
            }
            chosen_theme, chosen_label = "theme-rainbow", "All Colors (Rainbow)"
            for key, val in theme_map.items():
                if key in low:
                    chosen_theme, chosen_label = val
                    break
            reply_text = f"Done! I changed the background to {chosen_label}."
            title = msg[:36] + ("..." if len(msg) > 36 else "")
            save_msg(user_key, sid, title, "user", msg)
            save_msg(user_key, sid, title, "bot", reply_text)
            return jsonify({"reply": reply_text, "theme": chosen_theme})

        img_triggers = ("generate image", "generate an image", "create image", "create an image", "draw ", "generate picture", "make an image")
        edit_triggers = ("change letter", "replace letter", "change to", "turn into", "edit image", "make it ", "change the ")
        if (not image_data and any(t in low for t in img_triggers)) or (image_data and any(t in low for t in edit_triggers)):
            title = ("Art: " + msg)[:36]
            save_msg(user_key, sid, title, "user", msg)
            art_prompt = msg
            if image_data:
                desc = ask_gemini("Describe the visual style, colors, and objects of this image in 1 short sentence.", "English", image_data)
                if desc and not desc.startswith("AI"):
                    art_prompt = f"{desc}. Apply this change: {msg}"
            gen_url, err = generate_ai_image(art_prompt)
            reply_text = f"Here is your generated image for: {msg}" if gen_url else f"Could not generate image: {err}"
            save_msg(user_key, sid, title, "bot", reply_text)
            return jsonify({"reply": reply_text, "generated_image": gen_url})

        display_user_msg = ("Lens: " + msg) if image_data else msg
        title = display_user_msg[:36] + ("..." if len(display_user_msg) > 36 else "")
        save_msg(user_key, sid, title, "user", display_user_msg)

        reply_text = ask_gemini(msg, lang, image_data)
        video = search_youtube(msg)

        vid_id = video.get("id") if video else None
        vid_title = video.get("title") if video else None
        save_msg(user_key, sid, title, "bot", reply_text, vid_id, vid_title)
        return jsonify({"reply": reply_text, "video": video})
    except Exception as e:
        print("Chat Route Exception:", e)
        return jsonify({"error": f"Chat error: {str(e)}"}), 500

def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def wait_for_server(port, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False

def run_server(port):
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

if __name__ == "__main__":
    if os.environ.get("PORT"):
        app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
    else:
        try:
            import webview
            port = find_free_port()
            threading.Thread(target=run_server, args=(port,), daemon=True).start()
            wait_for_server(port)
            ico = ensure_ico()
            webview.create_window(title="DHRUVIN AI SMART ASSISTANT", url=f"http://127.0.0.1:{port}", width=1200, height=800)
            webview.start(icon=ico if ico and os.path.exists(ico) else None)
        except ImportError:
            app.run(host="0.0.0.0", port=5000, debug=True)
