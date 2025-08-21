import threading
from flask import Flask, request
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ConversationHandler, filters, ContextTypes
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# ------------------ Google Sheets ------------------
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
jobs_sheet = client.open("job listings").sheet1
experts_sheet = client.open("experts").sheet1

# ------------------ Messenger ------------------
VERIFY_TOKEN = "batorshih44"
PAGE_ACCESS_TOKEN = "EAAoV4zFU1boBPBbWEVjbZCbdAVP2OnCHvZBRjx4ZCjHOVey..."

user_states = {}  # Messenger хэрэглэгчийн state
JOB_CATEGORIES = ["IT","Менежер","Сантехникч","Цахилгаанчин","Мужаан","Жолооч","Нярав"]
SPEC_CATEGORIES = ["Цахилгаанчин","Сантехникч","Мужаан","Хүргэлтийн хоол","Авто засварчин"]

def send_messenger_message(recipient_id, text, quick_replies=None):
    payload = {"recipient": {"id": recipient_id}, "message": {"text": text}}
    if quick_replies:
        payload["message"]["quick_replies"] = quick_replies
    r = requests.post(
        f"https://graph.facebook.com/v17.0/me/messages?access_token={PAGE_ACCESS_TOKEN}",
        json=payload
    )
    print("Messenger send response:", r.json())

def create_quick_replies(options):
    return [{"content_type": "text", "title": opt, "payload": opt} for opt in options]

# ------------------ Flask Webhook ------------------
app = Flask(__name__)

@app.route('/webhook', methods=['GET'])
def verify():
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if token == VERIFY_TOKEN:
        return challenge, 200
    return "Verification failed", 403

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.get_json()
    if data.get("object") == "page":
        for entry in data.get("entry", []):
            for msg in entry.get("messaging", []):
                sender_id = msg["sender"]["id"]
                text = msg.get("message", {}).get("text")
                if text:
                    handle_messenger_message(sender_id, text)
    return "ok", 200

def handle_messenger_message(user_id, text):
    state = user_states.get(user_id, {}).get("state", "main_menu")
    
    # ---------------- Main menu ----------------
    if state == "main_menu":
        options = ["Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх"]
        if text in options:
            user_states[user_id] = {"state": text, "data": {}}
            send_messenger_message(user_id, f"✅ Та '{text}' сонголоо.")
            if text == "Ажил олгогч":
                send_messenger_message(user_id, "👤 Нэрээ бичнэ үү:")
                user_states[user_id]["state"] = "employer_name"
            elif text == "Ажил хайх":
                send_messenger_message(user_id, "🔍 Ажлын категорио сонгоно уу:", create_quick_replies(JOB_CATEGORIES))
                user_states[user_id]["state"] = "job_search_category"
            elif text == "Мэргэжилтэн бүртгүүлэх":
                send_messenger_message(user_id, "👤 Нэрээ бичнэ үү:")
                user_states[user_id]["state"] = "expert_name"
            elif text == "Дуудлага өгөх":
                send_messenger_message(user_id, "📣 Мэргэжилтэнд зориулсан мессежээ бичнэ үү:")
                user_states[user_id]["state"] = "call_message"
        else:
            send_messenger_message(user_id, "❌ Дахин сонгоно уу.", create_quick_replies(options))
    
    # ---------------- Ажил олгогч ----------------
    elif state.startswith("employer_"):
        data = user_states[user_id]["data"]
        if state == "employer_name":
            data["name"] = text
            user_states[user_id]["state"] = "employer_phone"
            send_messenger_message(user_id, "📱 Утасны дугаараа бичнэ үү:")
        elif state == "employer_phone":
            data["phone"] = text
            send_messenger_message(user_id, "💼 Ажил төрөл бичнэ үү:")
            user_states[user_id]["state"] = "employer_job"
        elif state == "employer_job":
            data["job"] = text
            send_messenger_message(user_id, "🏙 Мужийг бичнэ үү:")
            user_states[user_id]["state"] = "employer_region"
        elif state == "employer_region":
            data["region"] = text
            send_messenger_message(user_id, "📝 Нэмэлт мэдээлэл бичнэ үү:")
            user_states[user_id]["state"] = "employer_info"
        elif state == "employer_info":
            data["info"] = text
            jobs_sheet.append_row([data["name"], data["phone"], data["job"], data["region"], data["info"]])
            send_messenger_message(user_id, "✅ Мэдээлэл амжилттай хадгалагдлаа!")
            user_states[user_id]["state"] = "main_menu"
    
    # ---------------- Ажил хайх ----------------
    elif state.startswith("job_search_"):
        if state == "job_search_category":
            if text in JOB_CATEGORIES:
                all_jobs = jobs_sheet.get_all_records()
                matched = [f'{job["name"]} - {job["job"]} ({job["region"]})\n📱 {job["phone"]}' for job in all_jobs if job["job"]==text]
                if matched:
                    for m in matched:
                        send_messenger_message(user_id, m)
                else:
                    send_messenger_message(user_id, "🔍 Тухайн ангилалд ажил олдсонгүй.")
            else:
                send_messenger_message(user_id, "❌ Дахин сонгоно уу.", create_quick_replies(JOB_CATEGORIES))
            user_states[user_id]["state"] = "main_menu"
    
    # ---------------- Мэргэжилтэн бүртгүүлэх ----------------
    elif state.startswith("expert_"):
        data = user_states[user_id]["data"]
        if state == "expert_name":
            data["name"] = text
            user_states[user_id]["state"] = "expert_spec"
            send_messenger_message(user_id, "🛠 Мэргэжлээ сонгоно уу:", create_quick_replies(SPEC_CATEGORIES))
        elif state == "expert_spec":
            if text in SPEC_CATEGORIES:
                data["spec"] = text
                user_states[user_id]["state"] = "expert_phone"
                send_messenger_message(user_id, "📱 Утасны дугаараа бичнэ үү:")
            else:
                send_messenger_message(user_id, "❌ Дахин сонгоно уу.", create_quick_replies(SPEC_CATEGORIES))
        elif state == "expert_phone":
            data["phone"] = text
            user_states[user_id]["state"] = "expert_region"
            send_messenger_message(user_id, "🏙 Мужийг бичнэ үү:")
        elif state == "expert_region":
            data["region"] = text
            experts_sheet.append_row([data["name"], data["spec"], data["phone"], data["region"]])
            send_messenger_message(user_id, "✅ Мэргэжилтэн бүртгэгдлээ!")
            user_states[user_id]["state"] = "main_menu"
    
    # ---------------- Дуудлага өгөх ----------------
    elif state == "call_message":
        msg = text
        print(f"Call message to experts: {msg}")
        send_messenger_message(user_id, "✅ Дуудлага амжилттай илгээгдлээ!")
        user_states[user_id]["state"] = "main_menu"

# ------------------ Telegram Bot ------------------
BOT_TOKEN = "8306633378:AAEHeNz_SrEOehfpemozd8CEfTYtd4OY01A"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [['Ажил олгогч', 'Ажил хайх'], ['Мэргэжилтэн бүртгүүлэх', 'Дуудлага өгөх']]
    await update.message.reply_text(
        "Сайн уу! 👋 Та юу хийхийг хүсэж байна вэ?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )

async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"✅ Telegram мессеж ирлээ: {update.message.text}")

def run_telegram():
    app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
    app_telegram.add_handler(CommandHandler("start", start))
    app_telegram.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    print("🤖 Telegram bot ажиллаж байна...")
    app_telegram.run_polling()

# ------------------ Main ------------------
if __name__ == "__main__":
    threading.Thread(target=lambda: app.run(port=5000)).start()
    threading.Thread(target=run_telegram).start()
