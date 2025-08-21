
from flask import Flask, request
import requests
import json
import gspread
from oauth2client.service_account import ServiceAccountCredentials

app = Flask(__name__)

VERIFY_TOKEN = "batorshih44"
PAGE_ACCESS_TOKEN = "EAAoV4zFU1boBPBbWEVjbZCbdAVP2OnCHvZBRjx4ZCjHOVey4KptgHKXyTm60B7CcS7N5wNw5tqgW9C2WqqUgL0ZBgZBBIwei6eC3FbKcO4tMYhlIb4OfGiPc0RzRAOsY9qlhuZATPWW6SFfuFjIypInuOYA8X28eFxmhKAfcvzVTKmT9MmfSJtZC8GoHN6oZBI7dNvkHSN82ORXmmxgjrmyaP6oVWQZDZD"

# Google Sheets тохиргоо
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)

jobs_sheet = client.open("job listings").sheet1
experts_sheet = client.open("experts").sheet1

# Хэрэглэгчийн явцыг хадгалах (Энгийн хувилбар, илүү сайжруулах боломжтой)
user_states = {}

# Conversation States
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

# Мессенжер руу мессеж илгээх функц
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
    return r.json()

# Quick Reply үүсгэх
def create_quick_replies(options):
    return [
        {
            "content_type": "text",
            "title": opt,
            "payload": opt
        }
        for opt in options
    ]

# Төрөл сонгох quick reply
def send_category_options(user_id, mode):
    if mode in ["post", "search"]:
        categories = JOB_CATEGORIES
    elif mode in ["spec", "call"]:
        categories = SPEC_CATEGORIES
    else:
        categories = []

    quick_replies = create_quick_replies(categories)
    send_message(user_id, "Ажлын ангилалаа сонгоно уу:", quick_replies)

# Facebook Messenger webhook шалгах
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

# Facebook Messenger webhook хүлээн авах POST
@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.get_json()
    # print(json.dumps(data, indent=2))

    if data["object"] == "page":
        for entry in data["entry"]:
            for messaging_event in entry["messaging"]:
                sender_id = messaging_event["sender"]["id"]

                if messaging_event.get("message"):
                    message_text = messaging_event["message"].get("text")
                    handle_message(sender_id, message_text)
                elif messaging_event.get("postback"):
                    payload = messaging_event["postback"].get("payload")
                    handle_postback(sender_id, payload)

    return "ok", 200

# Хэрэглэгчийн мессеж боловсруулах
def handle_message(user_id, message_text):
    state = user_states.get(user_id, {}).get("state")

    if message_text in ["Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх"]:
        # Эхлэх цэс
        user_states[user_id] = {"state": "main_menu"}
        send_main_menu(user_id)
        return

    if state == "main_menu":
        if message_text == "Ажил олгогч":
            user_states[user_id] = {"state": CATEGORY, "mode": "post"}
            send_category_options(user_id, "post")
        elif message_text == "Ажил хайх":
            user_states[user_id] = {"state": SEARCH_CATEGORY, "mode": "search"}
            send_category_options(user_id, "search")
        elif message_text == "Мэргэжилтэн бүртгүүлэх":
            user_states[user_id] = {"state": SPEC_CATEGORY, "mode": "spec"}
            send_category_options(user_id, "spec")
        elif message_text == "Дуудлага өгөх":
            user_states[user_id] = {"state": CALL_CATEGORY, "mode": "call"}
            send_category_options(user_id, "call")
        else:
            send_message(user_id, "Танихгүй командаа дахин оролдоно уу.")
        return

    # Ажил олгогчийн процесс
    if state == CATEGORY and user_states[user_id].get("mode") == "post":
        user_states[user_id]["job_category"] = message_text
        user_states[user_id]["state"] = JOB_TITLE
        send_message(user_id, f"✅ Та {message_text} ангиллыг сонголоо.\n✍️ Ажлын байрны нэр оруулна уу:")
        return

    if state == JOB_TITLE:
        user_states[user_id]["job_title"] = message_text
        user_states[user_id]["state"] = JOB_LOCATION
        send_message(user_id, "📍 Ажлын байрны байршил оруулна уу:")
        return

    if state == JOB_LOCATION:
        user_states[user_id]["job_location"] = message_text
        user_states[user_id]["state"] = JOB_SALARY
        send_message(user_id, "💰 Цалин оруулна уу:")
        return

    if state == JOB_SALARY:
        user_states[user_id]["job_salary"] = message_text
        user_states[user_id]["state"] = JOB_CONTACT
        send_message(user_id, "☎️ Холбоо барих утас (8 оронтой тоо) оруулна уу:")
        return

    if state == JOB_CONTACT:
        if not (message_text.isdigit() and len(message_text) == 8):
            send_message(user_id, "❌ Утасны дугаар буруу байна. 8 оронтой тоо оруулна уу:")
            return
        user_states[user_id]["job_contact"] = message_text

        # Google Sheet-д хадгалах
        jobs_sheet.append_row([
            user_states[user_id].get("job_category", ""),
            user_states[user_id].get("job_title", ""),
            user_states[user_id].get("job_location", ""),
            user_states[user_id].get("job_salary", ""),
            user_states[user_id].get("job_contact", ""),
        ])

        send_message(user_id, "✅ Ажил амжилттай нэмэгдлээ!")
        user_states.pop(user_id)
        return

    # Ажил хайх процесс
    if state == SEARCH_CATEGORY:
        category = message_text
        jobs = jobs_sheet.get_all_records()
        filtered_jobs = [job for job in jobs if job.get("Category") == category]

        if not filtered_jobs:
            send_message(user_id, f"❌ {category} ангилалд ажил олдохгүй байна.")
            user_states.pop(user_id, None)
            return

        msg = f"📋 {category} ангиллын ажлын зарууд:\n\n"
        for i, job in enumerate(filtered_jobs, 1):
            msg += f"{i}. {job['Title']} | {job['Location']} | {job['Salary']} | ☎️ {job['Contact']}\n"

        send_message(user_id, msg)
        user_states.pop(user_id, None)
        return

    # Мэргэжилтэн бүртгүүлэх процесс
    if state == SPEC_CATEGORY:
        user_states[user_id]["spec_category"] = message_text
        user_states[user_id]["state"] = SPEC_NAME
        send_message(user_id, f"✅ Та {message_text} ангиллыг сонголоо.\n✍️ Нэрээ бичнэ үү:")
        return

    if state == SPEC_NAME:
        if not message_text.strip():
            send_message(user_id, "❌ Нэр хоосон байна. Оруулна уу:")
            return
        user_states[user_id]["spec_name"] = message_text.strip()
        user_states[user_id]["state"] = SPEC_EXPERIENCE
        send_message(user_id, "✍️ Туршлага (жилээр) бичнэ үү:")
        return

    if state == SPEC_EXPERIENCE:
        if not message_text.isdigit():
            send_message(user_id, "❌ Туршлага зөвхөн тоо байх ёстой. Оруулна уу:")
            return
        user_states[user_id]["spec_experience"] = message_text
        user_states[user_id]["state"] = SPEC_PHONE
        send_message(user_id, "☎️ Холбоо барих утас (8 оронтой):")
        return

    if state == SPEC_PHONE:
        if not (message_text.isdigit() and len(message_text) == 8):
            send_message(user_id, "❌ Утасны дугаар буруу байна. 8 оронтой тоо оруулна уу:")
            return
        user_states[user_id]["spec_phone"] = message_text
        user_states[user_id]["state"] = SPEC_INTRO
        send_message(user_id, "✍️ Товч танилцуулга бичнэ үү:")
        return

    if state == SPEC_INTRO:
        if not message_text.strip():
            send_message(user_id, "❌ Танилцуулга хоосон байна. Оруулна уу:")
            return
        user_states[user_id]["spec_intro"] = message_text.strip()

        # Google Sheet-д хадгалах
        experts_sheet.append_row([
            user_states[user_id].get("spec_category", ""),
            user_states[user_id].get("spec_name", ""),
            user_states[user_id].get("spec_experience", ""),
            user_states[user_id].get("spec_phone", ""),
            "pending",  # Status
            user_states[user_id].get("spec_intro", ""),
            user_id  # Facebook хэрэглэгчийн ID-г хадгалах
        ])

        send_message(user_id, "✅ Бүртгэл амжилттай хийгдлээ. Админ баталгаажуулсны дараа системд орно.")
        user_states.pop(user_id)
        return

    # Дуудлага өгөх процесс
    if state == CALL_CATEGORY:
        category = message_text
        all_specs = experts_sheet.get_all_records()

        approved_specs = [
            s for s in all_specs
            if str(s.get("Status", "")).strip().lower() == "approved"
            and str(s.get("Category", "")).strip() == category
        ]

        if not approved_specs:
            send_message(user_id, f"❌ {category} ангилалд баталгаажсан мэргэжилтэн олдсонгүй.")
            user_states.pop(user_id, None)
            return

        msg = f"📋 {category} ангиллын мэргэжилтнүүд:\n\n"
        for i, spec in enumerate(approved_specs, start=1):
            msg += (
                f"{i}. {spec['Name']} | Туршлага: {spec['Experience']} жил | "
                f"☎️ {spec['Phone']}\n"
                f"ℹ️ Танилцуулга: {spec.get('Intro', 'Танилцуулга байхгүй')}\n\n"
            )

        send_message(user_id, msg)
        user_states.pop(user_id, None)
        return

    # Default catch-all
    send_message(user_id, "😊 Та эхлээд дараах сонголтуудаас нэгийг сонгоно уу:\n"Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх" гэж бичнэ үү.")

def send_main_menu(user_id):
    options = ["Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх"]
    quick_replies = create_quick_replies(options)
    send_message(user_id, "Сайн уу! 👋 Та юу хийхийг хүсэж байна вэ?", quick_replies)

if __name__ == "__main__":
    app.run(port=5000, debug=True)
