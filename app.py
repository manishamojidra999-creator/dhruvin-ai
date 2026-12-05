import os
import re
import sys
import socket
import urllib.parse
import urllib.request
import threading
from flask import Flask, request, jsonify, send_from_directory
from dotenv import load_dotenv
from google import genai
from google.genai import types

def get_base_path():
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = get_base_path()
load_dotenv(os.path.join(BASE_DIR, '.env'))

app = Flask(__name__, static_folder=BASE_DIR, static_url_path='')
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS_TO_TRY = [
    'gemini-3.5-flash-lite',
    'gemini-3.5-flash',
    'gemini-4.8-flash',
    'gemini-4.8-pro'
]

try:
    import subjects
    BASE_PROMPT = getattr(
        subjects,
        'SYSTEM_PROMPT',
        "You are Dhruvin AI, a helpful assistant for Science, Maths, History, and General knowledge. Keep answers concise, clear, and under 3-4 sentences so they are fast to read and speak."
    )
except ImportError:
    BASE_PROMPT = "You are Dhruvin AI, a helpful assistant for Science, Maths, History, and General knowledge. Keep answers concise, clear, and under 3-4 sentences so they are fast to read and speak."

def search_youtube_video(query):
    try:
        encoded_query = urllib.parse.quote(query)
        yt_host = "www." + "youtube" + ".com"
        search_url = "https://" + yt_host + "/results?search_query=" + encoded_query
        req = urllib.request.Request(
            search_url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        )
        html = urllib.request.urlopen(req, timeout=5).read().decode('utf-8')
        video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        if video_ids:
            vid_id = video_ids[0]
            return {
                "id": vid_id,
                "title": f"Watch: {query}"
            }
    except Exception as e:
        print("YouTube Search Error:", e)
    return None

@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = data.get('message', '').strip()
    target_language = data.get('language', 'English').strip()

    if not user_message:
        return jsonify({"error": "No message sent"}), 400

    dynamic_system_prompt = (
        f"{BASE_PROMPT} "
        f"IMPORTANT: Always respond strictly in {target_language} using its native script. "
        f"Your app automatically embeds a relevant YouTube video below your reply, so NEVER say you cannot show or play videos."
    )

    search_query = f"{user_message} {target_language if target_language != 'English' else ''}".strip()
    youtube_data = search_youtube_video(search_query)

    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=dynamic_system_prompt,
                    max_output_tokens=250,
                    temperature=0.7
                )
            )
            return jsonify({
                "reply": response.text,
                "model": model_name,
                "video": youtube_data
            })
        except Exception as e:
            last_error = str(e)
            continue

    return jsonify({"error": f"All models failed. Last error: {last_error}"}), 500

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
    cloud_port = os.environ.get("PORT")
    if cloud_port:
        app.run(host='0.0.0.0', port=int(cloud_port))
    else:
        import ctypes
        import webview
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('dhruvin.ai.assistant.1.0')
        except Exception:
            pass

        mobile_ip = get_local_ip()
        print("\n" + "=" * 50)
        print(f"📱 OPEN ON MOBILE (Same Wi-Fi): http://{mobile_ip}:5000")
        print("=" * 50 + "\n")

        def start_flask():
            app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

        threading.Thread(target=start_flask, daemon=True).start()
        icon_path = os.path.join(BASE_DIR, 'logo.ico')
        webview.create_window(
            title='Dhruvin AI Assistant',
            url='http://127.0.0.1:5000',
            width=1150,
            height=750,
            min_size=(800, 600)
        )
        webview.start(icon=icon_path if os.path.exists(icon_path) else None)
