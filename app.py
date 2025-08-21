from flask import Flask, request
import requests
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
    """
    Messenger-д зориулсан quick reply үүсгэх.
    payload нь title-тай ижил байхаар тохируулсан.
    """
    return [
        {
            "content_type": "text",
            "title": opt,
            "payload": opt  # payload-ыг title-тай ижил болгосон
        }
        for opt in options
    ]

def send_category_options(user_id, mode):
    """
    Ангиллын сонголт илгээх
    """
    if mode in ["post", "search"]:
        categories = JOB_CATEGORIES
    elif mode in ["spec", "call"]:
        categories = SPEC_CATEGORIES
    else:
        categories = []

    # Messenger зөвшөөрөх хамгийн их quick reply = 11
    max_quick = 10  # Буцах товч нэмэх гэж 1 орхиж тооцсон
    quick_replies = create_quick_replies(categories[:max_quick])

    # Буцах товч нэмэх
    quick_replies.append({
        "content_type": "text",
        "title": "Буцах",
        "payload": "BACK_TO_MENU"
    })

    send_message(user_id, "Ажлын ангилалаа сонгоно уу:", quick_replies)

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
                    message = messaging_event["message"]

                    # Quick reply payload байгаа эсэх
                    if "quick_reply" in message:
                        payload = message["quick_reply"].get("payload")
                        if payload:
                            message_text = payload
                        else:
                            message_text = message.get("text")
                    else:
                        message_text = message.get("text")

                    if message_text:
                        handle_message(sender_id, message_text)

                elif messaging_event.get("postback"):
                    payload = messaging_event["postback"].get("payload")
                    if payload:
                        handle_postback(sender_id, payload)

    return "ok", 200

def handle_message(user_id, message_text):
    if user_id not in user_states:
        user_states[user_id] = {"state": "main_menu"}
    print("DEBUG >>> user_id:", user_id, "state:", user_states.get(user_id), "msg:", message_text)
    # --- Буцах командыг шалгах ---
    if message_text in ["Буцах", "BACK_TO_MENU"]:
        user_states[user_id] = {"state": "main_menu"}
        send_main_menu(user_id)
        return

    state = user_states.get(user_id, {}).get("state", "main_menu")

    # --- Main menu дээр байх үед ---
    if state == "main_menu":
        clean_text = message_text.strip().lower()  # зай, шинэ мөрийг арилгаж, жижиг үсэг болгож байна

        if clean_text.startswith("ажил олгогч"):
            user_states[user_id] = {"state": CATEGORY, "mode": "post"}
            send_category_options(user_id, "post")
            return
        elif clean_text.startswith("ажил хайх"):
            user_states[user_id] = {"state": SEARCH_CATEGORY, "mode": "search"}
            send_category_options(user_id, "search")
            return
        elif clean_text.startswith("мэргэжилтэн бүртгүүлэх"):
            user_states[user_id] = {"state": SPEC_CATEGORY, "mode": "spec"}
            send_category_options(user_id, "spec")
            return
        elif clean_text.startswith("дуудлага өгөх"):
            user_states[user_id] = {"state": CALL_CATEGORY, "mode": "call"}
            send_category_options(user_id, "call")
            return
        else:
            send_message(user_id, "❌ Танихгүй командаа дахин оролдоно уу.")
            send_main_menu(user_id)
            return
    # --- Ажил олгогчийн flow ---
    if state == CATEGORY and user_states[user_id].get("mode") == "post":
        if message_text in JOB_CATEGORIES:
            user_states[user_id]["job_category"] = message_text
            user_states[user_id]["state"] = JOB_TITLE
            send_message(user_id, f"✅ Та {message_text} ангиллыг сонголоо.\n✍️ Ажлын байрны нэр оруулна уу:")
        else:
            send_message(user_id, "❌ Ангилал буруу байна. Дахин сонгоно уу:")
            send_category_options(user_id, "post")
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

    # --- Ажил хайх flow ---
    if state == SEARCH_CATEGORY:
        if message_text in JOB_CATEGORIES:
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
        else:
            send_message(user_id, "❌ Ангилал буруу байна. Дахин сонгоно уу:")
            send_category_options(user_id, "search")
        return

    # --- Мэргэжилтэн бүртгүүлэх flow ---
    if state == SPEC_CATEGORY:
        if message_text in SPEC_CATEGORIES:
            user_states[user_id]["spec_category"] = message_text
            user_states[user_id]["state"] = SPEC_NAME
            send_message(user_id, f"✅ Та {message_text} ангиллыг сонголоо.\n✍️ Нэрээ бичнэ үү:")
        else:
            send_message(user_id, "❌ Ангилал буруу байна. Дахин сонгоно уу:")
            send_category_options(user_id, "spec")
        return

    if state == SPEC_NAME:
        user_states[user_id]["spec_name"] = message_text.strip()
        user_states[user_id]["state"] = SPEC_EXPERIENCE
        send_message(user_id, "🧑‍💼 Туршлагаа (жилээр) оруулна уу:")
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
        experts_sheet.append_row([
            user_states[user_id].get("spec_category", ""),
            user_states[user_id].get("spec_name", ""),
            user_states[user_id].get("spec_experience", ""),
            user_states[user_id].get("spec_phone", ""),
            "pending",
            user_states[user_id].get("spec_intro", ""),
            user_id
        ])
        send_message(user_id, "✅ Бүртгэл амжилттай хийгдлээ. Админ баталгаажуулсны дараа системд орно.")
        user_states.pop(user_id)
        return

    # --- Дуудлага өгөх flow ---
    if state == CALL_CATEGORY:
        if message_text in SPEC_CATEGORIES:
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
        else:
            send_message(user_id, "❌ Ангилал буруу байна. Дахин сонгоно уу:")
            send_category_options(user_id, "call")
        return

    # --- Default catch-all ---
    send_message(user_id, "❌ Танихгүй командаа дахин оролдоно уу.")
    send_main_menu(user_id)

def notify_user_approved(sheet_row):
    user_id = sheet_row.get("Telegram ID")
    if user_id:
        send_message(user_id, "✅ Таны мэдээлэл амжилттай баталгаажиж системд бүртгэгдлээ.")



def send_main_menu(user_id):
    user_states[user_id] = {"state": "main_menu"}  # << энэ мөрийг нэм
    options = ["Ажил олгогч", "Ажил хайх", "Мэргэжилтэн бүртгүүлэх", "Дуудлага өгөх"]
    quick_replies = create_quick_replies(options)
    send_message(user_id, "Сайн уу! 👋 Та юу хийхийг хүсэж байна вэ?", quick_replies)

def handle_postback(user_id, payload):
    # Хэрвээ postback-тай ажиллах шаардлагатай бол энд бичнэ
    send_message(user_id, f"Postback авлаа: {payload}")

if __name__ == "__main__":
    app.run(port=5000, debug=True)
