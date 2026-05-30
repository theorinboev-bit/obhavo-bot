import json
import urllib.request
import urllib.parse
import sqlite3
import time
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# Maxfiy kalitlar
BOT_TOKEN = "8664880006:AAE48RrT4gh86YrGFhT6UqH96pO84c9eXo8"
WEATHER_API_KEY = "03e5ea2ae1262111a9c0aa0a2919c582"
BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

# --- 1. MA'LUMOTLAR BAZASI (SQLite) ---
def init_db():
    conn = sqlite3.connect("pure_bot.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT
        )
    """)
    conn.commit()
    conn.close()

def add_user(user_id, username):
    conn = sqlite3.connect("pure_bot.db")
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
    conn.commit()
    conn.close()

def get_total_users():
    conn = sqlite3.connect("pure_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    conn.close()
    return count

# --- 2. TELEGRAM API BILAN ISHLASH ---
def send_request(method, data=None):
    url = f"{BASE_URL}/{method}"
    headers = {"Content-Type": "application/json"}
    try:
        req = urllib.request.Request(
            url, 
            data=json.dumps(data).encode('utf-8') if data else None, 
            headers=headers
        )
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        print(f"Xatolik: {e}")
        return None

def send_message(chat_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        data["reply_markup"] = reply_markup
    send_request("sendMessage", data)

# --- 3. OB-HAVO API BILAN ISHLASH ---
def get_weather(city_name):
    city_encoded = urllib.parse.quote(city_name)
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city_encoded}&appid={WEATHER_API_KEY}&units=metric&lang=uz"
    try:
        with urllib.request.urlopen(url) as response:
            data = json.loads(response.read().decode())
            temp = data['main']['temp']
            humidity = data['main']['humidity']
            desc = data['weather'][0]['description']
            wind = data['wind']['speed']
            return (
                f"🏙 <b>{city_name.capitalize()}</b> shahridagi ob-havo:\n\n"
                f"🌡 Harorat: {temp}°C\n"
                f"☁️ Holat: {desc}\n"
                f"💧 Namlik: {humidity}%\n"
                f"💨 Shamol tezligi: {wind} m/s"
            )
    except:
        return "❌ Shahar nomi topilmadi. Iltimos, inglizcha nomini to'g'ri kiriting (Masalan: Tashkent)."

def get_main_menu():
    return {
        "keyboard": [
            [{"text": "🌤 Ob-havo"}, {"text": "📊 Statistika"}],
            [{"text": "ℹ️ Bot haqida"}]
        ],
        "resize_keyboard": True
    }

# --- 4. HOSTING UCHUN KICHIK VEB SERVER ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

def run_health_server():
    # Render avtomat ravishda 10000-portni beradi, bo'lmasa 8080
    server_address = ('', 10000)
    httpd = HTTPServer(server_address, HealthCheckHandler)
    print("Health check server ishlamoqda...")
    httpd.serve_forever()

# --- 5. BOTNING ASOSIY MANTIQI (POLLING) ---
def handle_updates():
    init_db()
    offset = 0
    print("Bot doimiy rejimda ishga tushdi...")
    while True:
        updates = send_request("getUpdates", {"offset": offset, "timeout": 20})
        if updates and updates.get("result"):
            for update in updates["result"]:
                offset = update["update_id"] + 1
                if "message" not in update:
                    continue
                message = update["message"]
                chat_id = message["chat"]["id"]
                text = message.get("text", "")
                username = message["from"].get("username", "No Username")
                first_name = message["from"].get("first_name", "Foydalanuvchi")
                
                add_user(chat_id, username)
                
                if text == "/start":
                    welcome_text = f"Salom, <b>{first_name}</b>!\n24/7 rejimda ishlovchi ob-havo botiga xush kelibsiz!"
                    send_message(chat_id, welcome_text, get_main_menu())
                elif text == "📊 Statistika":
                    total = get_total_users()
                    send_message(chat_id, f"📊 <b>Bot statistikasi:</b>\n\nJami foydalanuvchilar: {total} ta")
                elif text == "ℹ️ Bot haqida":
                    send_message(chat_id, "🤖 Bu bot 24/7 rejimida bulutli serverda ishlamoqda!")
                elif text == "🌤 Ob-havo":
                    send_message(chat_id, "✍️ Shahar nomini inglizcha kiriting (Masalan: <code>Tashkent</code>):")
                else:
                    send_message(chat_id, "🔄 Ma'lumot qidirilmoqda...")
                    report = get_weather(text)
                    send_message(chat_id, report, get_main_menu())
        time.sleep(1)

if __name__ == "__main__":
    # Veb serverni alohida oqimda (thread) ishga tushiramiz
    threading.Thread(target=run_health_server, daemon=True).start()
    # Botni asosiy oqimda ishga tushiramiz
    handle_updates()
