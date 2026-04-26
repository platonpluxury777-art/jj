import os
import sys
import json
import time
import sqlite3
import requests
import telebot
from telebot import types
from datetime import datetime

# ==================== УСТАНОВКА ЗАВИСИМОСТЕЙ ====================
try:
    import cv2
    import numpy as np
except ImportError:
    os.system(f'{sys.executable} -m pip install opencv-python-headless numpy')
    import cv2
    import numpy as np

# ==================== КОНФИГУРАЦИЯ ====================
BOT_TOKEN = os.getenv('BOT_TOKEN', "8694611233:AAHRGjExW3BdzRXLEpMg9-AGfsBZjz0Bbls")
ADMIN_IDS = [int(id) for id in os.getenv('ADMIN_IDS', "105635005").split(',')]
DATA_DIR = os.getenv('DATA_DIR', '/app/data')

os.makedirs(DATA_DIR, exist_ok=True)
bot = telebot.TeleBot(BOT_TOKEN)

# ==================== БАЗА ДАННЫХ ====================
DB_PATH = os.path.join(DATA_DIR, 'max_sessions.db')

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT NOT NULL,
            phone TEXT,
            name TEXT,
            status TEXT DEFAULT 'active',
            last_login TEXT,
            created_date TEXT,
            notes TEXT
        );
        
        CREATE TABLE IF NOT EXISTS qr_logins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            qr_data TEXT,
            status TEXT,
            created_time TEXT
        );
        
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            phone TEXT,
            username TEXT,
            avatar TEXT,
            added_date TEXT
        );
    ''')
    conn.commit()
    conn.close()

# ==================== ФУНКЦИИ РАБОТЫ С СЕССИЯМИ ====================
def add_session(token, phone="", name=""):
    """Добавление новой сессии"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO sessions (token, phone, name, status, created_date) VALUES (?, ?, ?, 'active', datetime('now'))",
        (token, phone, name)
    )
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return session_id

def get_all_sessions():
    """Получить все активные сессии"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sessions WHERE status = 'active' ORDER BY id DESC")
    sessions = cursor.fetchall()
    conn.close()
    return sessions

def delete_session(session_id):
    """Удалить сессию"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE sessions SET status = 'deleted' WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()

def decode_qr(image_path):
    """Декодирование QR кода"""
    try:
        img = cv2.imread(image_path)
        detector = cv2.QRCodeDetector()
        data, bbox, _ = detector.detectAndDecode(img)
        
        if data:
            # Парсим данные QR
            result = {
                "success": True,
                "qr_data": data,
                "type": "unknown"
            }
            
            # Определяем тип QR кода
            if "login" in data.lower() or "auth" in data.lower():
                result["type"] = "login"
            elif "+" in data and len(data) > 10:
                result["type"] = "phone"
                result["phone"] = data
            elif "token" in data.lower():
                result["type"] = "token"
            
            return result
        return {"success": False, "message": "QR код не найден"}
    except Exception as e:
        return {"success": False, "message": str(e)}

# ==================== КЛАВИАТУРЫ ====================
def main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    if user_id in ADMIN_IDS:
        markup.add("➕ Добавить сессию", "📱 Мои сессии")
        markup.add("🔍 Сканировать QR", "📊 Статистика")
        markup.add("🗑 Удалить сессию", "ℹ️ Помощь")
    return markup

# ==================== ОБРАБОТЧИКИ КОМАНД ====================
@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "🤖 *Бот-хранитель сессий Max*\n\n"
        "📱 Храню токены и сессии\n"
        "🔐 Вход по QR коду\n"
        "📦 Быстрая выдача аккаунтов\n\n"
        "Команды:\n"
        "/add - добавить токен\n"
        "/list - список сессий\n"
        "/delete - удалить сессию",
        parse_mode="Markdown",
        reply_markup=main_menu(message.from_user.id)
    )

@bot.message_handler(commands=['add'])
def add_command(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    msg = bot.send_message(
        message.chat.id,
        "📝 *Добавление сессии*\n\n"
        "Отправьте токен сессии Max:\n"
        "(или отправьте QR код для сканирования)",
        parse_mode="Markdown"
    )
    bot.register_next_step_handler(msg, process_token)

def process_token(message):
    token = message.text.strip()
    
    msg = bot.send_message(
        message.chat.id,
        "📱 Введите номер телефона (или '-' если нет):"
    )
    bot.register_next_step_handler(msg, process_phone, token)

def process_phone(message, token):
    phone = message.text.strip()
    if phone == '-':
        phone = ""
    
    msg = bot.send_message(
        message.chat.id,
        "👤 Введите имя аккаунта (или '-' если нет):"
    )
    bot.register_next_step_handler(msg, process_name, token, phone)

def process_name(message, token, phone):
    name = message.text.strip()
    if name == '-':
        name = ""
    
    session_id = add_session(token, phone, name)
    
    bot.send_message(
        message.chat.id,
        f"✅ *Сессия добавлена!*\n\n"
        f"🆔 ID: {session_id}\n"
        f"📱 Телефон: {phone or 'не указан'}\n"
        f"👤 Имя: {name or 'не указано'}\n"
        f"🔑 Токен: `{token[:20]}...`\n\n"
        f"Сессия сохранена и готова к использованию!",
        parse_mode="Markdown",
        reply_markup=main_menu(message.from_user.id)
    )

@bot.message_handler(commands=['list'])
def list_command(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    sessions = get_all_sessions()
    
    if not sessions:
        bot.send_message(message.chat.id, "📱 Нет активных сессий")
        return
    
    text = "📱 *Активные сессии:*\n\n"
    for s in sessions[:10]:  # Показываем первые 10
        text += f"🆔 #{s['id']}\n"
        text += f"📱 {s['phone'] or 'без номера'}\n"
        text += f"👤 {s['name'] or 'без имени'}\n"
        text += f"📅 {s['created_date']}\n"
        text += f"🔑 `{s['token'][:30]}...`\n\n"
    
    if len(sessions) > 10:
        text += f"И еще {len(sessions) - 10} сессий..."
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['delete'])
def delete_command(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    msg = bot.send_message(message.chat.id, "🗑 Отправьте ID сессии для удаления:")
    bot.register_next_step_handler(msg, process_delete)

def process_delete(message):
    try:
        session_id = int(message.text)
        delete_session(session_id)
        bot.send_message(message.chat.id, f"✅ Сессия #{session_id} удалена!")
    except:
        bot.send_message(message.chat.id, "❌ Неверный ID")

# ==================== ОБРАБОТЧИК QR КОДОВ ====================
@bot.message_handler(content_types=['photo'])
def handle_qr(message):
    if message.from_user.id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Доступ запрещен")
        return
    
    # Скачиваем фото
    file_info = bot.get_file(message.photo[-1].file_id)
    downloaded = bot.download_file(file_info.file_path)
    
    temp_path = os.path.join(DATA_DIR, f"qr_{message.from_user.id}_{int(time.time())}.jpg")
    with open(temp_path, 'wb') as f:
        f.write(downloaded)
    
    # Обрабатываем QR
    bot.send_message(message.chat.id, "🔍 Сканирую QR код...")
    result = decode_qr(temp_path)
    
    if result["success"]:
        qr_data = result["qr_data"]
        
        # Проверяем что это токен
        if len(qr_data) > 20:  # Похоже на токен
            session_id = add_session(qr_data, "", "QR Вход")
            
            bot.reply_to(
                message,
                f"✅ *QR код просканирован!*\n\n"
                f"🆔 Сессия #{session_id} создана\n"
                f"🔑 Токен: `{qr_data[:30]}...`\n\n"
                f"Сессия сохранена! Можете использовать её для входа.",
                parse_mode="Markdown"
            )
        else:
            # Это QR входа - пробуем авторизоваться
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO qr_logins (qr_data, status, created_time) VALUES (?, 'scanned', datetime('now'))", (qr_data,))
            conn.commit()
            conn.close()
            
            bot.reply_to(
                message,
                f"📱 *QR код входа просканирован!*\n\n"
                f"📊 Данные: `{qr_data}`\n\n"
                f"⚠️ Используйте этот QR для входа в Max.",
                parse_mode="Markdown"
            )
    else:
        bot.reply_to(message, f"❌ Ошибка: {result['message']}")
    
    if os.path.exists(temp_path):
        os.remove(temp_path)

# ==================== ОБРАБОТЧИКИ ТЕКСТА ====================
@bot.message_handler(func=lambda message: True)
def handle_text(message):
    user_id = message.from_user.id
    
    if message.text == "➕ Добавить сессию":
        add_command(message)
    
    elif message.text == "📱 Мои сессии":
        list_command(message)
    
    elif message.text == "🔍 Сканировать QR":
        bot.send_message(
            message.chat.id,
            "📱 Отправьте мне QR код:\n\n"
            "• QR для входа в Max\n"
            "• QR с токеном сессии\n\n"
            "Я автоматически определю тип и сохраню!"
        )
    
    elif message.text == "📊 Статистика":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as cnt FROM sessions WHERE status = 'active'")
        active = cursor.fetchone()['cnt']
        cursor.execute("SELECT COUNT(*) as cnt FROM qr_logins")
        logins = cursor.fetchone()['cnt']
        conn.close()
        
        bot.send_message(
            message.chat.id,
            f"📊 *Статистика*\n\n"
            f"📱 Активных сессий: {active}\n"
            f"🔍 QR входов: {logins}",
            parse_mode="Markdown"
        )
    
    elif message.text == "🗑 Удалить сессию":
        delete_command(message)
    
    elif message.text == "ℹ️ Помощь":
        bot.send_message(
            message.chat.id,
            "ℹ️ *Помощь*\n\n"
            "1️⃣ Добавьте токен через /add\n"
            "2️⃣ Отправьте QR код для входа\n"
            "3️⃣ Сессии хранятся в базе\n\n"
            "Команды:\n"
            "/add - добавить сессию\n"
            "/list - список\n"
            "/delete - удалить",
            parse_mode="Markdown"
        )

# ==================== ФУНКЦИЯ АВТОРИЗАЦИИ MAX ====================
def login_to_max(token):
    """
    Попытка входа в Max аккаунт по токену
    Это заглушка - нужен API Max
    """
    try:
        # Здесь должен быть реальный API запрос к Max
        # Например:
        # response = requests.post('https://api.max.ru/auth', json={'token': token})
        
        # Заглушка успешного входа
        return {
            "success": True,
            "message": "Вход выполнен успешно",
            "user_id": "max_user_123",
            "phone": "+79141624117"
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

# ==================== ЗАПУСК ====================
if __name__ == "__main__":
    init_db()
    print("🤖 Бот-хранитель сессий Max запущен!")
    print("📱 Готов принимать токены и QR коды")
    bot.infinity_polling()