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
from io import BytesIO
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
BASE_PROMPT = """You are DHRUVIN AI SMART ASSISTANT, an all-in-one Student & Creator AI.
- Naturally understand and respond in 'Gujlish' (Gujarati + English), 'Hinglish' (Hindi + English), Marathi, Hindi, Gujarati, or English matching the user's style.
- If the user asks for a QUIZ or MCQ, provide 3 short multiple-choice questions with options A, B, C, D and list the correct answers clearly at the bottom.
- If the user is scanning a textbook page (Book-to-Video) or live camera object, give a crisp 3-bullet summary, step-by-step guidance, and the exact topic name for video search."""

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
        c.execute("CREATE TABLE IF NOT EXISTS room_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, room_code TEXT NOT NULL, sender_name TEXT NOT NULL, user_key TEXT NOT NULL, message TEXT NOT NULL, created_at REAL NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS user_contacts (id INTEGER PRIMARY KEY AUTOINCREMENT, owner_key TEXT NOT NULL, contact_key TEXT NOT NULL, contact_name TEXT NOT NULL, UNIQUE(owner_key, contact_key))")
        c.execute("CREATE TABLE IF NOT EXISTS battle_scores (id INTEGER PRIMARY KEY AUTOINCREMENT, room_code TEXT NOT NULL, player_name TEXT NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, topic TEXT NOT NULL, created_at REAL NOT NULL)")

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

    try:
        yt_host = ".".join(["www", "youtube", "com"])
        html = fetch_url(f"https://{yt_host}/results?search_query={clean_q}", timeout=3)
        ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        if ids:
            return {"id": ids[0], "title": f"Watch: {query}"}
    except Exception:
        pass

    return {"id": "", "search_query": query, "title": f"Search YouTube: {query}"}

def pil_to_compact_jpeg_url(pil_img):
    from PIL import Image
    rgb = pil_img.convert("RGB")
    rgb.thumbnail((640, 640))
    buf = BytesIO()
    rgb.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"

def pil_to_data_url(pil_img):
    rgb = pil_img.convert("RGB")
    rgb.thumbnail((768, 768))
    buf = BytesIO()
    rgb.save(buf, format="JPEG", quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"

def generate_ai_image(prompt, image_data_url=None):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    cf_acc = os.getenv("CF_ACCOUNT_ID", "").strip()
    cf_tok = os.getenv("CF_API_TOKEN", "").strip()

    clean_prompt = re.sub(r"^(edit image:|generate image:|generate|create|draw|make)\s*(an?\s+)?(image|picture)?\s*(of|:)?\s*", "", prompt, flags=re.I).strip() or prompt

    if not cf_acc or not cf_tok or "PASTE_" in cf_acc or "your_cloudflare" in cf_acc:
        return None, "Add CF_ACCOUNT_ID and CF_API_TOKEN in your .env / Render Environment Variables!"

    cf_host = ".".join(["api", "cloudflare", "com"])
    from PIL import Image

    # A. If user uploaded an image, use Cloudflare Image-to-Image so the original background & crown are preserved!
    if image_data_url and "," in image_data_url:
        try:
            _, b64_in = image_data_url.split(",", 1)
            src_img = Image.open(BytesIO(base64.b64decode(b64_in))).convert("RGB")
            src_img.thumbnail((512, 512))
            buf_in = BytesIO()
            src_img.save(buf_in, format="PNG")
            img_int_array = list(buf_in.getvalue())

            edit_prompt = f"Keep the exact same background, golden crown, diamonds, water splash, and lighting, only {clean_prompt}, 8k photorealistic 3D logo"
            i2i_url = f"https://{cf_host}/client/v4/accounts/{cf_acc}/ai/run/@cf/runwayml/stable-diffusion-v1-5-img2img"
            i2i_payload = json.dumps({
                "prompt": edit_prompt[:450],
                "image": img_int_array,
                "strength": 0.62,
                "num_steps": 20
            }).encode("utf-8")
            req = urllib.request.Request(
                i2i_url,
                data=i2i_payload,
                headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=40) as resp:
                raw = resp.read()
                if raw.startswith(b"{"):
                    jdata = json.loads(raw.decode("utf-8", errors="ignore"))
                    b64_out = jdata.get("result", {}).get("image")
                    if b64_out:
                        return pil_to_data_url(Image.open(BytesIO(base64.b64decode(b64_out)))), None
                else:
                    return pil_to_data_url(Image.open(BytesIO(raw))), None
        except Exception as e:
            print("Cloudflare img2img fallback:", e)

    # B. Text-to-Image generation (or fallback with detailed Gemini Vision description)
    final_prompt = f"Photorealistic 8k ultra-detailed 3D studio render: {clean_prompt}"
    if image_data_url and api_key:
        desc = ask_gemini(
            "Describe the main subject, golden crown, jewel-encrusted 3D letter, diamonds, and dark waterfall background in 1 detailed sentence.",
            "English",
            image_data_url
        )
        if desc and not desc.startswith("AI Error"):
            final_prompt = f"3D luxury jewel-encrusted logo, {desc}, modified so that: {clean_prompt}, 8k photorealistic"

    cf_models = [
        ("@cf/black-forest-labs/flux-1-schnell", {"prompt": final_prompt[:480], "steps": 6}),
        ("@cf/stabilityai/stable-diffusion-xl-base-1.0", {"prompt": final_prompt[:480]})
    ]
    for model_path, payload_obj in cf_models:
        try:
            cf_url = f"https://{cf_host}/client/v4/accounts/{cf_acc}/ai/run/{model_path}"
            req = urllib.request.Request(
                cf_url,
                data=json.dumps(payload_obj).encode("utf-8"),
                headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                raw = resp.read()
                if raw.startswith(b"{"):
                    jdata = json.loads(raw.decode("utf-8", errors="ignore"))
                    b64_img = jdata.get("result", {}).get("image")
                    if b64_img:
                        return pil_to_data_url(Image.open(BytesIO(base64.b64decode(b64_img)))), None
                else:
                    return pil_to_data_url(Image.open(BytesIO(raw))), None
        except Exception as e:
            print(f"Cloudflare ({model_path}) skip:", e)

    return None, "Could not generate image. Check your Cloudflare Workers AI quota."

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
    return ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest"]

def ask_gemini(msg, lang, image_data_url=None):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "Error: GEMINI_API_KEY is missing in Render Environment Variables!"

    parts = [{"text": f"{BASE_PROMPT} Respond clearly and concisely in {lang}.\n\nUser Question: {msg}"}]
    if image_data_url and "," in image_data_url:
        try:
            mime, png_b64, _ = normalize_image_to_png(image_data_url)
            if mime and png_b64:
                parts.append({"inline_data": {"mime_type": mime, "data": png_b64}})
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
            with urllib.request.urlopen(req, timeout=12) as resp:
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

@app.route("/generated/<path:filename>")
def serve_generated(filename):
    return send_from_directory(os.path.join(BASE_DIR, "generated"), filename)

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
        payload = {"success": True, "target": target, "channel": channel}
        if not sent:
            payload["demo_otp"] = otp
        return jsonify(payload)
    except Exception as e:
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

@app.route("/api/history/<session_id>", methods=["DELETE"])
def delete_session_messages(session_id):
    user_key = session.get("user_key") or request.args.get("user_key", "").strip()
    if not user_key:
        return jsonify({"error": "Unauthorized"}), 401
    with db() as c:
        c.execute("DELETE FROM chat_history WHERE user_key = ? AND session_id = ?", (user_key, session_id))
    return jsonify({"success": True})

@app.route("/api/history/<session_id>", methods=["GET"])
def get_session_messages(session_id):
    user_key = session.get("user_key") or request.args.get("user_key", "").strip()
    if not user_key:
        return jsonify({"error": "Unauthorized"}), 401
    with db() as c:
        rows = c.execute(
            "SELECT sender, message, video_id, video_title FROM chat_history WHERE user_key = ? AND session_id = ? ORDER BY id ASC",
            (user_key, session_id)
        ).fetchall()
    return jsonify({
        "messages": [
            {"sender": r[0], "message": r[1], **({"video": {"id": r[2], "title": r[3]}} if r[2] else {})}
            for r in rows
        ]
    })

@app.route("/api/open-video", methods=["POST"])
def api_open_video():
    data = request.get_json(silent=True) or {}
    vid = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("video_id", "")))[:15]
    title = str(data.get("title", "Dhruvin AI Video Player"))[:60]
    yt_host = "https://" + ".".join(["www", "youtube", "com"])
    watch_url = f"{yt_host}/watch?v={vid}" if vid else yt_host
    if os.environ.get("PORT"):
        return jsonify({"mode": "browser", "url": watch_url})
    try:
        import webview
        webview.create_window(title=title, url=watch_url, width=960, height=620, background_color="#090a0f")
        return jsonify({"mode": "native"})
    except Exception:
        return jsonify({"mode": "browser", "url": watch_url})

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

def geocode_single_place(place_str):
    nom_host = ".".join(["nominatim", "openstreetmap", "org"])
    queries = [place_str]
    if not any(k in place_str.lower() for k in ("dombivli", "kalyan", "thane", "mumbai", "maharashtra", "india")):
        queries.insert(0, f"{place_str}, Dombivli, Maharashtra, India")
    for q in queries:
        try:
            url = f"https://{nom_host}/search?format=json&limit=1&q=" + urllib.parse.quote(q)
            req = urllib.request.Request(url, headers={"User-Agent": "DhruvinAI-SmartMap/3.0"})
            items = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
            if items:
                return float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("display_name", place_str)
        except Exception:
            pass
    return None

@app.route("/api/map-route", methods=["GET"])
def api_map_route():
    start_q = request.args.get("start", "").strip()
    end_q = request.args.get("end", "").strip()
    if not start_q or not end_q:
        return jsonify({"error": "Enter both start and destination places."}), 400

    p1 = geocode_single_place(start_q)
    p2 = geocode_single_place(end_q)
    if not p1:
        return jsonify({"error": f"Could not find starting place: {start_q}"}), 404
    if not p2:
        return jsonify({"error": f"Could not find destination: {end_q}"}), 404

    lat1, lon1, label1 = p1
    lat2, lon2, label2 = p2
    coords = [[lon1, lat1], [lon2, lat2]]
    dist_km = 0.0
    dur_min = 0

    try:
        osrm_host = ".".join(["router", "project-osrm", "org"])
        osrm_url = f"https://{osrm_host}/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson"
        req = urllib.request.Request(osrm_url, headers={"User-Agent": "DhruvinAI-SmartMap/3.0"})
        rdata = json.loads(urllib.request.urlopen(req, timeout=7).read().decode("utf-8"))
        routes = rdata.get("routes") or []
        if routes:
            coords = routes[0]["geometry"]["coordinates"]
            dist_km = round(routes[0]["distance"] / 1000.0, 2)
            dur_min = max(1, round(routes[0]["duration"] / 60.0))
    except Exception as e:
        print("OSRM route fallback:", e)

    return jsonify({
        "start": {"lat": lat1, "lon": lon1, "label": label1},
        "end": {"lat": lat2, "lon": lon2, "label": label2},
        "coordinates": coords,
        "distance_km": dist_km,
        "duration_min": dur_min
    })

@app.route("/api/map-search", methods=["GET"])
def api_map_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "Enter an address or place name"}), 400
    try:
        nom_host = ".".join(["nominatim", "openstreetmap", "org"])
        nom_url = f"https://{nom_host}/search?format=json&limit=1&q=" + urllib.parse.quote(q)
        req = urllib.request.Request(nom_url, headers={"User-Agent": "DhruvinAI-SmartMap/1.0"})
        items = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
        if items:
            return jsonify({
                "lat": float(items[0]["lat"]),
                "lon": float(items[0]["lon"]),
                "label": items[0].get("display_name", q)
            })
    except Exception as e:
        print("Nominatim fallback:", e)

    try:
        geo_host = ".".join(["geocoding-api", "open-meteo", "com"])
        geo_url = f"https://{geo_host}/v1/search?name=" + urllib.parse.quote(q) + "&count=1"
        geo = json.loads(fetch_url(geo_url, timeout=6))
        if geo.get("results"):
            loc = geo["results"][0]
            label = f"{loc['name']}, {loc.get('admin1', '')}, {loc.get('country', '')}".strip(", ")
            return jsonify({"lat": float(loc["latitude"]), "lon": float(loc["longitude"]), "label": label})
    except Exception as e:
        print("Open-Meteo geo error:", e)

    return jsonify({"error": "Address not found. Try adding city name (e.g., Dombivli, Kalyan, Mumbai)."}), 404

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

@app.route("/api/upload-pdf", methods=["POST"])
def api_upload_pdf():
    try:
        user_key = session.get("user_key") or request.form.get("user_key", "").strip()
        if not user_key:
            return jsonify({"error": "Please sign in first."}), 401
        f = request.files.get("file")
        action = request.form.get("action", "Summarize this study document into key bullet points and important exam questions.")
        lang = request.form.get("language", "English")
        sid = request.form.get("session_id", "default")
        if not f:
            return jsonify({"error": "No file uploaded."}), 400

        fname = f.filename or "document.pdf"
        raw = f.read()
        extracted = ""
        if fname.lower().endswith(".pdf"):
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(raw))
            pages = [p.extract_text() or "" for p in reader.pages[:12]]
            extracted = chr(10).join(pages).strip()
        else:
            extracted = raw.decode("utf-8", errors="ignore").strip()

        if not extracted:
            return jsonify({"error": "Could not read text from this PDF (it may be a scanned image PDF—use Dhruvin Lens camera instead!)."}), 400

        prompt = f"Document ({fname}):{chr(10)}{extracted[:9000]}{chr(10)}{chr(10)}Task: {action}"
        reply_text = ask_gemini(prompt, lang)
        title = f"PDF: {fname}"[:36]
        save_msg(user_key, sid, title, "user", f"PDF {fname}: {action}")
        save_msg(user_key, sid, title, "bot", reply_text)
        return jsonify({"reply": reply_text})
    except Exception as e:
        return jsonify({"error": f"PDF error: {str(e)}"}), 500

@app.route("/api/contacts", methods=["GET"])
def api_get_contacts():
    user_key = session.get("user_key") or request.args.get("user_key", "").strip()
    if not user_key:
        return jsonify({"error": "Unauthorized"}), 401
    with db() as c:
        rows = c.execute("SELECT contact_key, contact_name FROM user_contacts WHERE owner_key = ? ORDER BY contact_name ASC", (user_key,)).fetchall()
        contacts_out = []
        for c_key, c_name in rows:
            is_app_user = c.execute("SELECT id FROM users WHERE email = ? OR mobile = ?", (c_key, c_key)).fetchone() is not None
            contacts_out.append({"key": c_key, "name": c_name, "is_app_user": is_app_user})
    return jsonify({"contacts": contacts_out})

@app.route("/api/contacts/add", methods=["POST"])
def api_add_contact():
    try:
        data = request.get_json(silent=True) or {}
        owner_key = session.get("user_key") or str(data.get("user_key", "")).strip()
        if not owner_key:
            return jsonify({"error": "Please sign in first."}), 401
        query = str(data.get("query", "")).strip()
        nickname = str(data.get("nickname", "")).strip()
        if not query:
            return jsonify({"error": "Enter a 10-digit mobile number, email, or username."}), 400

        digits = re.sub(r"\D", "", query)
        with db() as c:
            row = None
            if "@" in query:
                row = c.execute("SELECT username, email, mobile FROM users WHERE LOWER(email) = ?", (query.lower(),)).fetchone()
            elif len(digits) >= 7:
                possible = [f"+{digits}", f"+91{digits}"]
                row = c.execute("SELECT username, email, mobile FROM users WHERE mobile IN (?, ?)", (possible[0], possible[1])).fetchone()
            if not row:
                row = c.execute("SELECT username, email, mobile FROM users WHERE LOWER(username) = ?", (query.lower(),)).fetchone()

            if row:
                contact_key = row[1] or row[2]
                is_app_user = True
                display_name = nickname or row[0] or contact_key
            elif len(digits) >= 7:
                # Save directly as a Phone Dialer contact even if they don't have Dhruvin AI!
                contact_key = f"+91{digits}" if len(digits) == 10 else f"+{digits}"
                is_app_user = False
                display_name = nickname or contact_key
            else:
                return jsonify({"error": "Enter a valid 10-digit mobile number (or registered email/username)."}), 400

            if contact_key == owner_key:
                return jsonify({"error": "You cannot add yourself as a contact."}), 400

            c.execute(
                "INSERT OR REPLACE INTO user_contacts (owner_key, contact_key, contact_name) VALUES (?, ?, ?)",
                (owner_key, contact_key, display_name)
            )
        return jsonify({"success": True, "contact": {"key": contact_key, "name": display_name, "is_app_user": is_app_user}})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/room/messages", methods=["GET"])
def api_room_messages():
    room = re.sub(r"[^a-zA-Z0-9_-]", "", request.args.get("room", "DHRUVIN-SQUAD")).upper()[:24] or "DHRUVIN-SQUAD"
    with db() as c:
        rows = c.execute(
            "SELECT id, sender_name, user_key, message, created_at FROM room_messages WHERE room_code = ? ORDER BY id DESC LIMIT 50",
            (room,)
        ).fetchall()
    rows.reverse()
    return jsonify({
        "room": room,
        "messages": [{"id": r[0], "sender": r[1], "user_key": r[2], "message": r[3], "time": r[4]} for r in rows]
    })

@app.route("/api/room/battle-score", methods=["GET", "POST"])
def api_battle_score():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        room = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("room", "DHRUVIN-SQUAD"))).upper()[:24] or "DHRUVIN-SQUAD"
        player = session.get("username") or str(data.get("player", "Player")).strip()
        score = int(data.get("score", 0))
        total = int(data.get("total", 3))
        topic = str(data.get("topic", "Quiz")).strip()[:40]
        with db() as c:
            c.execute(
                "INSERT INTO battle_scores (room_code, player_name, score, total, topic, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (room, player, score, total, topic, time.time())
            )
            c.execute(
                "INSERT INTO room_messages (room_code, sender_name, user_key, message, created_at) VALUES (?, ?, ?, ?, ?)",
                (room, "🏆 Battle Bot", "system_ai", f"{player} scored {score}/{total} in {topic} Battle!", time.time())
            )
        return jsonify({"success": True})

    room = re.sub(r"[^a-zA-Z0-9_-]", "", request.args.get("room", "DHRUVIN-SQUAD")).upper()[:24] or "DHRUVIN-SQUAD"
    with db() as c:
        rows = c.execute(
            "SELECT player_name, SUM(score) as pts, SUM(total) as max_pts FROM battle_scores WHERE room_code = ? GROUP BY player_name ORDER BY pts DESC LIMIT 10",
            (room,)
        ).fetchall()
    return jsonify({"leaderboard": [{"player": r[0], "score": r[1], "total": r[2]} for r in rows]})

@app.route("/api/room/send", methods=["POST"])
def api_room_send():
    try:
        data = request.get_json(silent=True) or {}
        user_key = session.get("user_key") or str(data.get("user_key", "")).strip()
        if not user_key:
            return jsonify({"error": "Please sign in first."}), 401
        sender_name = session.get("username") or str(data.get("username", "Friend")).strip()
        room = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("room", "DHRUVIN-SQUAD"))).upper()[:24] or "DHRUVIN-SQUAD"
        msg = str(data.get("message", "")).strip()
        lang = str(data.get("language", "English")).strip()
        if not msg:
            return jsonify({"error": "Empty message"}), 400

        with db() as c:
            c.execute(
                "INSERT INTO room_messages (room_code, sender_name, user_key, message, created_at) VALUES (?, ?, ?, ?, ?)",
                (room, sender_name, user_key, msg, time.time())
            )

        if "@battle" in msg.lower():
            b_topic = re.sub(r"@battle", "", msg, flags=re.I).strip() or "General Science & GK"
            q_prompt = (
                f"Create 3 fun, fast multiple-choice quiz questions on: {b_topic}. Language: {lang}. "
                'Return ONLY valid raw JSON (no markdown) in this exact format: '
                '{"topic":"' + b_topic + '","questions":[{"q":"Question?","options":["A","B","C","D"],"answer":0}]}'
            )
            raw_j = ask_gemini(q_prompt, lang)
            cleaned_j = re.sub(r"^```(?:json)?|```$", "", raw_j.strip(), flags=re.M).strip()
            with db() as c:
                c.execute(
                    "INSERT INTO room_messages (room_code, sender_name, user_key, message, created_at) VALUES (?, ?, ?, ?, ?)",
                    (room, "⚔️ Quiz Battle", "system_battle", cleaned_j, time.time())
                )
            return jsonify({"success": True})

        # If friend tags @ai, Dhruvin AI replies inside the group chat!
        if "@ai" in msg.lower():
            clean_q = re.sub(r"@ai", "", msg, flags=re.I).strip() or "Hello friends!"
            ai_reply = ask_gemini(f"(Group Chat Room {room}, asked by {sender_name}): {clean_q}", lang)
            with db() as c:
                c.execute(
                    "INSERT INTO room_messages (room_code, sender_name, user_key, message, created_at) VALUES (?, ?, ?, ?, ?)",
                    (room, "👑 Dhruvin AI", "system_ai", ai_reply, time.time())
                )

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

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
        if not image_data and any(k in low for k in ["change background", "set background", "background color", "background colour", "make background"]):
            theme_map = {
                "rainbow": ("theme-rainbow", "All Colors (Rainbow)"),
                "all color": ("theme-rainbow", "All Colors (Rainbow)"),
                "cyberpunk": ("theme-cyberpunk", "Cyberpunk Neon"),
                "neon": ("theme-cyberpunk", "Cyberpunk Neon"),
                "sunset": ("theme-sunset", "Sunset Aurora"),
                "orange": ("theme-sunset", "Sunset Aurora"),
                "space": ("theme-space", "Deep Space"),
                "dark": ("theme-space", "Deep Space"),
                "white": ("theme-white", "Pure White"),
                "light": ("theme-white", "Pure White"),
                "black": ("theme-black", "Pure Black"),
                "yellow": ("theme-yellow", "Yellow Gold"),
                "gold": ("theme-yellow", "Yellow Gold"),
                "blue": ("theme-blue", "Ocean Blue"),
                "red": ("theme-red", "Crimson Red")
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

        img_triggers = (
            "generate image", "generate an image", "create image", "create an image",
            "draw ", "generate picture", "create picture", "make an image", "make a picture"
        )
        edit_triggers = (
            "change ", "replace ", "turn into", "edit image", "edit picture",
            "make it ", "add ", "remove ", "convert to"
        )
        if (not image_data and any(t in low for t in img_triggers)) or (image_data and any(t in low for t in edit_triggers)):
            title = ("Art: " + msg)[:36]
            save_msg(user_key, sid, title, "user", msg)
            gen_url, err = generate_ai_image(msg, image_data)
            reply_text = f"Here is your image for: {msg}" if gen_url else f"Could not generate image: {err}"
            save_msg(user_key, sid, title, "bot", reply_text)
            return jsonify({"reply": reply_text, "generated_image": gen_url})

        if "interactive_quiz_json" in low:
            q_prompt = (
                f"Create 4 multiple-choice questions on: {msg.replace('interactive_quiz_json:', '').strip()}. "
                f"Language: {lang}. Return ONLY valid raw JSON (no markdown) in this exact format: "
                '{"topic":"Topic Name","questions":[{"q":"Question?","options":["A","B","C","D"],"answer":0}]} '
                "where answer is the 0-based index (0, 1, 2, or 3) of the correct option."
            )
            raw_json = ask_gemini(q_prompt, lang)
            cleaned = re.sub(r"^```(?:json)?|```$", "", raw_json.strip(), flags=re.M).strip()
            try:
                quiz_obj = json.loads(cleaned)
                title = ("Quiz: " + quiz_obj.get("topic", "Test"))[:36]
                save_msg(user_key, sid, title, "user", msg.replace("interactive_quiz_json:", "Quiz:"))
                save_msg(user_key, sid, title, "bot", f"Interactive Quiz Ready: {quiz_obj.get('topic', '')}")
                return jsonify({"reply": f"📝 Interactive Quiz: {quiz_obj.get('topic', 'Practice Test')}", "quiz": quiz_obj})
            except Exception:
                pass

        display_user_msg = ("Lens: " + msg) if image_data else msg
        title = display_user_msg[:36] + ("..." if len(display_user_msg) > 36 else "")
        save_msg(user_key, sid, title, "user", display_user_msg)

        extra_context = ""
        if any(w in low for w in ("weather", "temperature", "forecast")):
            extra_context += "\n" + get_live_weather(msg)
        if any(c in low for c in ("cricket", "ipl", "score", "match", "kohli", "rohit")):
            extra_context += "\n" + get_live_cricket(msg)

        reply_text = ask_gemini(msg + extra_context, lang, image_data)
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
            webview.create_window(title="DHRUVIN AI SMART ASSISTANT", url=f"http://127.0.0.1:{port}", width=1200, height=800, background_color="#090a0f")
            webview.start(icon=ico if ico and os.path.exists(ico) else None)
        except ImportError:
            app.run(host="0.0.0.0", port=5000, debug=True)

