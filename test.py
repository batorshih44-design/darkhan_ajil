from flask import Flask, request
import requests
import gspread
from oauth2client.service_account import ServiceAccountCredentials

app = Flask(__name__)

VERIFY_TOKEN = "batorshih44"
PAGE_ACCESS_TOKEN = "YOUR_PAGE_ACCESS_TOKEN_HERE"

# Google Sheets тохиргоо
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)

jobs_sheet = client.open("job listings").sheet1
experts_sheet = client.open("experts").sheet1

user_states = {}

(
    CATEGORY, JOB_TITLE, JOB_LOCATION, JOB_SALARY, JOB_CONTACT,
    SEARCH_CATEGORY,
    SPEC_CATEGORY, SPEC_NAME, SPEC_EXPERIENCE, SPEC_PHONE, SPEC_INTRO,
    CALL_CATEGORY,
) = range(12)

JOB_CATEGORIES = [
    "IT", "Менежер", "Сантехникч", "Цахилгаанчин",
    "Мужаан", "Жолооч", "Нярав", "Хүний нөөц", "Санхүү",
    "Эрүүл мэнд", "Багш", "Барилга", "Инженер", "ХАА",
    "Үсчин Гоо сайхан", "Авто засвар", "Борлуулалт",
    "Ресторан паб", "Тээвэр", "Цагийн ажилтан",
    "Харуул хамгаалалт", "Хууль эрх зүй", "Үйлдвэрлэл"
]

SPEC_CATEGORIES = [
    "Цахилгаанчин", "Сантехникч", "Мужаан",
    "Хүргэлтийн хоол", "Авто засварчин"
]

def send_message(recipient_id, message_text, quick_replies=None):
    payload = {
        "recipient": {"id": recipient_id},
        "message": {"text": message_text},
    }
    if quick_replies:
        payload["message"]["quick_replies"] = quick_replies

    r = requests.post(
        f"https://graph.facebook.com/v17.0/me/messages?access_token={PAGE_ACCESS_TOKEN}",
        json=payload
    )
    print("send_message response:", r.json())
    return r.json()

def create_quick_replies(options):
    return [
        {
            "content_type": "text",
            "title": opt,
            "payload": opt
        }
        for opt in options
    ]

def send_category_options(user_id, mode):
    if mode in ["post", "search"]:
        categories = JOB_CATEGORIES[:10]  # 10-с их quick reply битгий илгээгээрэй
    elif mode in ["spec", "call"]:
        categories = SPEC_CATEGORIES[:10]
    else:
        categories = []

    quick_replies = create_quick_replies(categories)
    quick_replies.append({"content_type": "text", "title": "Буцах", "payload": "BACK_TO_MENU"})

    send_message(user_id, "Ажлын ангилалаа сонгоно уу:", quick_replies)

def send_main_menu(user_id):
    options = ["Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх"]
    quick_replies = create_quick_replies(options)
    send_message(user_id, "Сайн уу! 👋 Та юу хийхийг хүсэж байна вэ?", quick_replies)

@app.route('/webhook', methods=['GET'])
def verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("Webhook verified!")
        return challenge, 200
    else:
        return "Verification token mismatch", 403

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.get_json()
    if data.get("object") == "page":
        for entry in data.get("entry", []):
            for messaging_event in entry.get("messaging", []):
                sender_id = messaging_event["sender"]["id"]

                if messaging_event.get("message"):
                    message_text = messaging_event["message"].get("text")
                    if message_text:
                        handle_message(sender_id, message_text)
                elif messaging_event.get("postback"):
                    payload = messaging_event["postback"].get("payload")
                    if payload:
                        handle_postback(sender_id, payload)

    return "ok", 200

def handle_message(user_id, message_text):
    # Буцах командыг ямар ч үед ажиллуулна
    if message_text in ["Буцах", "BACK_TO_MENU"]:
        user_states[user_id] = {"state": "main_menu"}
        send_main_menu(user_id)
        return

    state = user_states.get(user_id, {}).get("state")

    # --- Main menu дээр байх үед ---
    if state == "main_menu" or state is None:
        if message_text == "Ажил олгогч":
            user_states[user_id] = {"state": CATEGORY, "mode": "post"}
            send_category_options(user_id, "post")
            return
        elif message_text == "Ажил хайх":
            user_states[user_id] = {"state": SEARCH_CATEGORY, "mode": "search"}
            send_category_options(user_id, "search")
            return
        elif message_text == "Мэргэжилтэн бүртгүүлэх":
            user_states[user_id] = {"state": SPEC_CATEGORY, "mode": "spec"}
            send_category_options(user_id, "spec")
            return
        elif message_text == "Дуудлага өгөх":
            user_states[user_id] = {"state": CALL_CATEGORY, "mode": "call"}
            send_category_options(user_id, "call")
            return
        else:
            send_message(user_id, "❌ Танихгүй командаа дахин оролдоно уу.")
            send_main_menu(user_id)
            return

def handle_postback(user_id, payload):
    send_message(user_id, f"Postback авлаа: {payload}")

if __name__ == "__main__":
    app.run(port=5000, debug=True)
