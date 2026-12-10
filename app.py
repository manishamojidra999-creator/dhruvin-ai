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
    try:
        yt_host = ".".join(["www", "youtube", "com"])
        html = fetch_url(f"https://{yt_host}/results?search_query=" + urllib.parse.quote(query))
        ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        return {"id": ids[0], "title": f"Watch: {query}"} if ids else None
    except Exception:
        return None

_CACHED_MODELS = None

def get_available_models(client):
    global _CACHED_MODELS
    if _CACHED_MODELS:
        return _CACHED_MODELS
    try:
        skip = ("image", "tts", "audio", "embedding", "robotics", "computer", "deep-research", "veo", "imagen", "gemma", "exp", "2.0", "1.5")
        flash_models, pro_models = [], []
        for m in client.models.list():
            n = getattr(m, "name", "").replace("models/", "")
            actions = getattr(m, "supported_actions", []) or []
            if "gemini" in n.lower() and not any(s in n.lower() for s in skip):
                if not actions or "generateContent" in actions:
                    (flash_models if "flash" in n.lower() else pro_models).append(n)
        flash_models.sort(reverse=True)
        pro_models.sort(reverse=True)
        combined = flash_models + pro_models
        if combined:
            print("Active Gemini models found:", combined[:4])
            _CACHED_MODELS = combined
            return combined
    except Exception as e:
        print("Model list error:", e)
    return ["gemini-flash-latest", "gemini-pro-latest"]

def generate_ai_image(prompt):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "Error: GEMINI_API_KEY is missing in your .env file!"
    client = genai.Client(api_key=api_key)
    for model_name in ["imagen-3.0-generate-002", "imagen-3.0-fast-generate-001"]:
        try:
            res = client.models.generate_images(
                model=model_name,
                prompt=prompt,
                config=types.GenerateImagesConfig(number_of_images=1, output_mime_type="image/jpeg")
            )
            if res and res.generated_images:
                img_bytes = res.generated_images[0].image.image_bytes
                b64 = base64.b64encode(img_bytes).decode("utf-8")
                return f"data:image/jpeg;base64,{b64}", None
        except Exception as e:
            print(f"Imagen ({model_name}) error:", e)
    clean_p = urllib.parse.quote(prompt)
    img_host = ".".join(["image", "pollinations", "ai"])
    return f"https://{img_host}/prompt/{clean_p}?width=768&height=768&nologo=true", None

def ask_gemini(msg, lang, image_data_url=None):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "Error: GEMINI_API_KEY is missing in your .env file!"
    low = msg.lower()
    live_notes = []
    if not image_data_url:
        if any(k in low for k in ["weather", "temperature", "forecast", "rain", "climate", "hot", "cold"]):
            w = get_live_weather(msg)
            if w:
                live_notes.append(w)
        if any(k in low for k in ["cricket", "score", "ipl", "match", "ind vs", "t20", "odi", "test match", "wpl"]):
            c = get_live_cricket(msg)
            if c:
                live_notes.append(c)

    prompt_text = ("\n".join(live_notes) + "\n" if live_notes else "") + f"User Question: {msg}"
    contents = [prompt_text]

    if image_data_url and "," in image_data_url:
        try:
            header, b64 = image_data_url.split(",", 1)
            mime = header.split(";")[0].replace("data:", "") or "image/jpeg"
            img_bytes = base64.b64decode(b64)
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
        except Exception as e:
            print("Lens Image Decode Error:", e)

    sys_inst = f"{BASE_PROMPT} Respond directly and concisely in {lang}."
    client = genai.Client(api_key=api_key)
    models_to_try = get_available_models(client)[:2]

    def call_one(m_name):
        res = client.models.generate_content(
            model=m_name,
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=sys_inst)
        )
        if res and res.text:
            return res.text.strip()
        raise RuntimeError("Empty response")

    from concurrent.futures import ThreadPoolExecutor, as_completed
    last_err = ""
    with ThreadPoolExecutor(max_workers=len(models_to_try)) as ex:
        futures = {ex.submit(call_one, m): m for m in models_to_try}
        for fut in as_completed(futures):
            try:
                return fut.result()
            except Exception as e:
                last_err = str(e)
                print(f"Gemini error ({futures[fut]}):", last_err)

    if not image_data_url:
        try:
            backup_host = ".".join(["text", "pollinations", "ai"])
            q_url = f"https://{backup_host}/" + urllib.parse.quote(f"{sys_inst}\n{prompt_text}")
            ans = fetch_url(q_url, timeout=8).strip()
            if ans:
                return ans
        except Exception:
            pass

    return f"AI Error: {last_err or 'Server busy, please try again.'}"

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

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_ai = pool.submit(ask_gemini, msg, lang, image_data)
            f_yt = pool.submit(search_youtube, msg)
            try:
                reply_text = f_ai.result(timeout=28)
            except Exception:
                reply_text = "AI took too long to respond. Please try again!"
            try:
                video = f_yt.result(timeout=4)
            except Exception:
                video = None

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
