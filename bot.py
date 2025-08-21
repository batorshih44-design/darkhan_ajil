from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, ReplyKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ConversationHandler, ContextTypes
)
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# Админы Telegram ID-г өөрийн ID-гаар солиорой
ADMINS = [123456789]

# Google Sheets тохиргоо
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)

jobs_sheet = client.open("job listings").sheet1
experts_sheet = client.open("experts").sheet1

(
    # Ажил олгогч
    CATEGORY, JOB_TITLE, JOB_LOCATION, JOB_SALARY, JOB_CONTACT,
    # Ажил хайх
    SEARCH_CATEGORY,
    # Мэргэжилтэн бүртгэх
    SPEC_CATEGORY, SPEC_NAME, SPEC_EXPERIENCE, SPEC_PHONE, SPEC_INTRO,
    # Дуудлага өгөх
    CALL_CATEGORY,
    # Админ баталгаажуулах
    WAIT_APPROVE
) = range(13)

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

ITEMS_PER_PAGE = 5

def get_category_keyboard(page=0, mode="post"):
    if mode in ["post", "search"]:
        categories = JOB_CATEGORIES
    elif mode in ["spec", "call"]:
        categories = SPEC_CATEGORIES
    else:
        categories = []

    start = page * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    categories_page = categories[start:end]

    keyboard = [
        [InlineKeyboardButton(cat, callback_data=f"{mode}_cat_{cat}")]
        for cat in categories_page
    ]

    buttons = []
    if page > 0:
        buttons.append(InlineKeyboardButton("⬅️ Өмнөх", callback_data=f"{mode}_page_{page-1}"))
    if end < len(categories):
        buttons.append(InlineKeyboardButton("Дараах ➡️", callback_data=f"{mode}_page_{page+1}"))

    if buttons:
        keyboard.append(buttons)

    

    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    keyboard = [
        ['Ажил олгогч', 'Ажил хайх'],
        ['Мэргэжилтэн бүртгүүлэх', 'Дуудлага өгөх']
    ]
    await update.message.reply_text(
        "Сайн уу! 👋 Та юу хийхийг хүсэж байна вэ?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )

# --- Ажил олгогчийн хэсэг ---
async def post_job_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📂 Ажлын ангилалаа сонгоно уу:",
        reply_markup=get_category_keyboard(mode="post")
    )
    return CATEGORY

async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("post_cat_"):
        category = query.data.replace("post_cat_", "")
        context.user_data['job_category'] = category
        await query.edit_message_text(f"✅ Та {category} ангиллыг сонголоо.")
        await query.message.reply_text("✍️ Ажлын байрны нэр:")
        return JOB_TITLE
    elif query.data.startswith("post_page_"):
        page = int(query.data.replace("post_page_", ""))
        await query.edit_message_reply_markup(reply_markup=get_category_keyboard(page, mode="post"))
        return CATEGORY

async def job_title(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['job_title'] = update.message.text.strip()
    await update.message.reply_text("📍 Ажлын байрны байршил:")
    return JOB_LOCATION

async def job_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['job_location'] = update.message.text.strip()
    await update.message.reply_text("💰 Цалин:")
    return JOB_SALARY

async def job_salary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['job_salary'] = update.message.text.strip()
    await update.message.reply_text("☎️ Холбоо барих утас:")
    return JOB_CONTACT

async def job_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    if not (phone.isdigit() and len(phone) == 8):
        await update.message.reply_text("❌ Утасны дугаар буруу байна. 8 оронтой тоо оруулна уу:")
        return JOB_CONTACT

    jobs_sheet.append_row([
        context.user_data['job_category'],
        context.user_data['job_title'],
        context.user_data['job_location'],
        context.user_data['job_salary'],
        phone
    ])

    await update.message.reply_text("✅ Ажил амжилттай нэмэгдлээ!")
    return ConversationHandler.END

# --- Ажил хайх хэсэг ---
async def search_jobs_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📂 Ажлын ангиллаа сонгоно уу:",
        reply_markup=get_category_keyboard(mode="search")
    )
    return SEARCH_CATEGORY

async def search_category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    print(f"Callback data ирлээ: {query.data}")
    await query.answer()

    if query.data.startswith("search_cat_"):
        category = query.data.replace("search_cat_", "")
        jobs = jobs_sheet.get_all_records()
        filtered_jobs = [job for job in jobs if job.get("Category") == category]

        if not filtered_jobs:
            await query.edit_message_text(f"❌ {category} ангилалд ажил олдохгүй байна.")
            return ConversationHandler.END

        msg = f"📋 {category} ангиллын ажлын зарууд:\n\n"
        for i, job in enumerate(filtered_jobs, 1):
            msg += f"{i}. {job['Title']} | {job['Location']} | {job['Salary']} | ☎️ {job['Contact']}\n"

        await query.edit_message_text(msg)
        return ConversationHandler.END

    elif query.data.startswith("search_page_"):
        page = int(query.data.replace("search_page_", ""))
        await query.edit_message_reply_markup(reply_markup=get_category_keyboard(page, mode="search"))
        return SEARCH_CATEGORY# --- Мэргэжилтэн бүртгүүлэх хэсэг ---

def get_spec_category_keyboard(page=0):
    categories = SPEC_CATEGORIES
    start = page * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    categories_page = categories[start:end]

    keyboard = [
        [InlineKeyboardButton(cat, callback_data=f"spec_cat_{cat}")]
        for cat in categories_page
    ]

    buttons = []
    if page > 0:
        buttons.append(InlineKeyboardButton("⬅️ Өмнөх", callback_data=f"spec_page_{page-1}"))
    if end < len(categories):
        buttons.append(InlineKeyboardButton("Дараах ➡️", callback_data=f"spec_page_{page+1}"))

    if buttons:
        keyboard.append(buttons)

    return InlineKeyboardMarkup(keyboard)

async def specialist_register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📂 Мэргэжлийн ангилалаа сонгоно уу:",
        reply_markup=get_spec_category_keyboard()
    )
    return SPEC_CATEGORY

async def specialist_category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("spec_cat_"):
        category = query.data.replace("spec_cat_", "")
        context.user_data['spec_category'] = category
        await query.edit_message_text(f"✅ Та {category} ангиллыг сонголоо.")
        await query.message.reply_text("✍️ Нэрээ бичнэ үү:")
        return SPEC_NAME
    elif query.data.startswith("spec_page_"):
        page = int(query.data.replace("spec_page_", ""))
        await query.edit_message_reply_markup(reply_markup=get_spec_category_keyboard(page))
        return SPEC_CATEGORY

async def specialist_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ Нэр хоосон байна. Оруулна уу:")
        return SPEC_NAME
    context.user_data['spec_name'] = text
    await update.message.reply_text("✍️ Туршлага (жилээр) бичнэ үү:")
    return SPEC_EXPERIENCE

async def specialist_experience(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Туршлага зөвхөн тоо байх ёстой. Оруулна уу:")
        return SPEC_EXPERIENCE
    context.user_data['spec_experience'] = text
    await update.message.reply_text("☎️ Холбоо барих утас (8 оронтой):")
    return SPEC_PHONE

async def specialist_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    if not (phone.isdigit() and len(phone) == 8):
        await update.message.reply_text("❌ Утасны дугаар буруу байна. 8 оронтой тоо оруулна уу:")
        return SPEC_PHONE
    context.user_data['spec_phone'] = phone
    await update.message.reply_text("✍️ Товч танилцуулга бичнэ үү:")
    return SPEC_INTRO

async def specialist_intro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"Telegram user id: {update.effective_user.id}")
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ Танилцуулга хоосон байна. Оруулна уу:")
        return SPEC_INTRO
    context.user_data['spec_intro'] = text

    user_id = update.effective_user.id  # Telegram хэрэглэгчийн ID-г аваад

    # Google Sheet дээр Status-г pending-ээр нэмэх
    experts_sheet.append_row([
        context.user_data.get('spec_category', ''),
        context.user_data.get('spec_name', ''),
        context.user_data.get('spec_experience', ''),
        context.user_data.get('spec_phone', ''),
        "pending",  # Status
        context.user_data.get('spec_intro', ''),
        update.effective_user.id  # Telegram user id-г энд нэмэх
    ])


    await update.message.reply_text(
        "✅ Бүртгэл амжилттай хийгдлээ. Админ баталгаажуулсны дараа системд орно."
    )
    return ConversationHandler.END


# --- Дуудлага өгөх хэсэг ---
async def call_specialist_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔎 Мэргэжилтний ангилалаа сонгоно уу:",
        reply_markup=get_category_keyboard(mode="call")
    )
    return CALL_CATEGORY

async def call_category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("call_cat_"):
        category = query.data.replace("call_cat_", "")
        all_specs = experts_sheet.get_all_records()

        approved_specs = [
            s for s in all_specs
            if str(s.get("Status", "")).strip().lower() == "approved"
            and str(s.get("Category", "")).strip() == category
        ]

        if not approved_specs:
            await query.edit_message_text(
                f"❌ {category} ангилалд баталгаажсан мэргэжилтэн олдсонгүй."
            )
            return ConversationHandler.END

        msg = f"📋 {category} ангиллын мэргэжилтнүүд:\n\n"
        for i, spec in enumerate(approved_specs, start=1):
            msg += (
                f"{i}. {spec['Name']} | Туршлага: {spec['Experience']} жил | "
                f"☎️ {spec['Phone']}\n"
                f"ℹ️ Танилцуулга: {spec.get('Intro', 'Танилцуулга байхгүй')}\n\n"
            )

        await query.edit_message_text(msg)
        return ConversationHandler.END

    elif query.data.startswith("call_page_"):
        page = int(query.data.replace("call_page_", ""))
        await query.edit_message_reply_markup(
            reply_markup=get_category_keyboard(page, mode="call")
        )
        return CALL_CATEGORY

# --- Админ баталгаажуулах команд ---
async def admin_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMINS:
        await update.message.reply_text("❌ Та админ биш байна.")
        return ConversationHandler.END

    records = experts_sheet.get_all_records()
    pending = [(i + 2, r) for i, r in enumerate(records) if r.get("Status", "").lower() == "pending"]

    if not pending:
        await update.message.reply_text("✅ Баталгаажуулах pending мэргэжилтэн олдсонгүй.")
        return ConversationHandler.END

    msg = "✅ Баталгаажуулах шаардлагатай мэргэжилтнүүд:\n\n"
    for idx, (row_num, rec) in enumerate(pending, 1):
        msg += f"{idx}. {rec['Name']} | {rec['Category']} | Туршлага: {rec['Experience']} жил | ☎️ {rec['Phone']}\n"

    msg += "\nБаталгаажуулахыг хүсвэл доорх дугаарыг бичнэ үү:"

    await update.message.reply_text(msg)

    context.user_data['approve_list'] = pending
    return WAIT_APPROVE

async def approve_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMINS:
        await update.message.reply_text("❌ Та админ биш байна.")
        return ConversationHandler.END

    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Зөв дугаар оруулна уу.")
        return WAIT_APPROVE

    index = int(text) - 1
    pending = context.user_data.get('approve_list', [])
    if index < 0 or index >= len(pending):
        await update.message.reply_text("❌ Буруу дугаар байна.")
        return WAIT_APPROVE

    row_num, record = pending[index]

    # Status-г 5-р багана (Status) дээр шинэчлэх
    experts_sheet.update_cell(row_num, 5, "approved")

    # Telegram ID-г 7-р баганаас унших
    user_telegram_id = experts_sheet.cell(row_num, 7).value

    await update.message.reply_text(f"✅ {record['Name']} мэргэжилтнийг баталгаажууллаа.")

    if user_telegram_id and user_telegram_id.isdigit():
        try:
            await context.bot.send_message(
                chat_id=int(user_telegram_id),
                text="🎉 Таны бүртгэл баталгаажлаа. Одоо та системийг ашиглаж болно."
            )
        except Exception as e:
            await update.message.reply_text(f"⚠️ Мэдэгдэл илгээхэд алдаа гарлаа: {e}")
    else:
        await update.message.reply_text("⚠️ Мэргэжилтний Telegram ID олдсонгүй.")

    context.user_data.pop('approve_list', None)
    return ConversationHandler.END


# --- Цуцлах ---
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Үйлдэл цуцлагдлаа.")
    context.user_data.clear()
    return ConversationHandler.END

# --- ConversationHandler-ууд ---
post_job_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex('^(Ажил олгогч)$'), post_job_start)],
    states={
        CATEGORY: [CallbackQueryHandler(category_callback, pattern="^(post_cat_|post_page_).*")],
        JOB_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, job_title)],
        JOB_LOCATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, job_location)],
        JOB_SALARY: [MessageHandler(filters.TEXT & ~filters.COMMAND, job_salary)],
        JOB_CONTACT: [MessageHandler(filters.TEXT & ~filters.COMMAND, job_contact)],
    },
    fallbacks=[CommandHandler('cancel', cancel)],
)

search_jobs_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex('^(Ажил хайх)$'), search_jobs_start)],
    states={
        SEARCH_CATEGORY: [CallbackQueryHandler(search_category_callback, pattern="^(search_cat_|search_page_|search_all).*")],
    },
    fallbacks=[CommandHandler('cancel', cancel)],
)

specialist_register_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex('^(Мэргэжилтэн бүртгүүлэх)$'), specialist_register_start)],
    states={
        SPEC_CATEGORY: [CallbackQueryHandler(specialist_category_callback, pattern="^(spec_cat_|spec_page_).*")],
        SPEC_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, specialist_name)],
        SPEC_EXPERIENCE: [MessageHandler(filters.TEXT & ~filters.COMMAND, specialist_experience)],
        SPEC_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, specialist_phone)],
        SPEC_INTRO: [MessageHandler(filters.TEXT & ~filters.COMMAND, specialist_intro)],
    },
    fallbacks=[CommandHandler('cancel', cancel)],
)

call_specialist_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex('^(Дуудлага өгөх)$'), call_specialist_start)],
    states={
        CALL_CATEGORY: [CallbackQueryHandler(call_category_callback, pattern="^(call_cat_|call_page_).*")],
    },
    fallbacks=[CommandHandler('cancel', cancel)],
)

admin_approve_conv = ConversationHandler(
    entry_points=[CommandHandler("admin_approve", admin_approve)],
    states={
        WAIT_APPROVE: [MessageHandler(filters.TEXT & ~filters.COMMAND, approve_confirm)],
    },
    fallbacks=[CommandHandler('cancel', cancel)],
)

app = ApplicationBuilder().token("8306633378:AAEHeNz_SrEOehfpemozd8CEfTYtd4OY01A").build()

app.add_handler(CommandHandler("start", start))

app.add_handler(post_job_conv)
app.add_handler(search_jobs_conv)
app.add_handler(specialist_register_conv)
app.add_handler(call_specialist_conv)
app.add_handler(admin_approve_conv)

print("🤖 Bot ажиллаж байна...")
app.run_polling()

