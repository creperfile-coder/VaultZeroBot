from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)
from datetime import datetime, timedelta

from config import BOT_TOKEN, ADMIN_ID, MESSAGE_EXPIRE_MIN
from crypto import (
    encrypt_normal,
    decrypt_normal,
    encrypt_password,
    decrypt_password
)
from database import (
    save_message,
    get_message_by_encrypted,
    fail_attempt,
    clear_attempts,
    check_block,
    get_attempts,
    c,
    conn
)

WAIT = {}
bot_enabled = True


def is_admin(uid):
    return uid == ADMIN_ID


# =========================
# Main Menu
# =========================
def main_menu(is_admin_user):
    buttons = [
        [InlineKeyboardButton("🔓 تشفير عادي", callback_data="enc_normal")],
        [InlineKeyboardButton("🔐 تشفير بباسورد", callback_data="enc_pass")],
        [InlineKeyboardButton("🧩 فك تشفير", callback_data="decrypt")]
    ]

    if is_admin_user:
        buttons += [
            [InlineKeyboardButton("📊 إحصائيات", callback_data="stats")],
            [
                InlineKeyboardButton("⛔ إيقاف", callback_data="off"),
                InlineKeyboardButton("✅ تشغيل", callback_data="on")
            ],
            [InlineKeyboardButton("🗑️ مسح البيانات", callback_data="clear")]
        ]

    return InlineKeyboardMarkup(buttons)


# =========================
# Start / Menu
# =========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔐 اختر العملية:",
        reply_markup=main_menu(is_admin(update.effective_user.id))
    )


# =========================
# Buttons
# =========================
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_enabled

    q = update.callback_query
    await q.answer()
    uid = q.from_user.id

    if not bot_enabled and not is_admin(uid):
        await q.message.reply_text("⛔ البوت متوقف مؤقتًا")
        return

    # ---------- Encryption ----------
    if q.data == "enc_normal":
        WAIT[uid] = {"step": "normal_text"}
        await q.message.reply_text("✍️ اكتب الرسالة لتشفيرها")

    elif q.data == "enc_pass":
        WAIT[uid] = {"step": "pass_text"}
        await q.message.reply_text("✍️ اكتب الرسالة لتشفيرها")

    elif q.data == "decrypt":
        WAIT[uid] = {"step": "decrypt_text"}
        await q.message.reply_text("✍️ اكتب النص المشفّر")

    # ---------- Admin ----------
    elif q.data == "stats" and is_admin(uid):
        count = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        await q.message.reply_text(f"📊 عدد الرسائل المحفوظة: {count}")

    elif q.data == "clear" and is_admin(uid):
        WAIT[uid] = {"step": "confirm_clear"}
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ نعم امسح", callback_data="confirm_clear_yes"),
                InlineKeyboardButton("❌ إلغاء", callback_data="confirm_clear_no")
            ]
        ])
        await q.message.reply_text(
            "⚠️ هل أنت متأكد من مسح كل البيانات؟",
            reply_markup=keyboard
        )

    elif q.data == "confirm_clear_yes" and is_admin(uid):
        c.execute("DELETE FROM messages")
        conn.commit()
        WAIT.pop(uid, None)
        await q.message.reply_text("🗑️ تم مسح جميع البيانات")

    elif q.data == "confirm_clear_no" and is_admin(uid):
        WAIT.pop(uid, None)
        await q.message.reply_text("❌ تم إلغاء العملية")

    elif q.data == "off" and is_admin(uid):
        bot_enabled = False
        await q.message.reply_text("⛔ تم إيقاف البوت")

    elif q.data == "on" and is_admin(uid):
        bot_enabled = True
        await q.message.reply_text("✅ تم تشغيل البوت")


# =========================
# Text Handler
# =========================
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text.strip()

    if not bot_enabled and not is_admin(uid):
        await update.message.reply_text("⛔ البوت متوقف مؤقتًا")
        return

    if uid not in WAIT:
        return

    state = WAIT[uid]

    if check_block(uid):
        await update.message.reply_text("⛔ محظور مؤقتًا بسبب محاولات خاطئة")
        return

    # 🔓 تشفير عادي
    if state["step"] == "normal_text":
        enc = encrypt_normal(text)
        expire = (datetime.now() + timedelta(minutes=MESSAGE_EXPIRE_MIN)).isoformat()
        save_message(uid, "normal", text, enc, expire)
        await update.message.reply_text(f"🔒 تم التشفير:\n`{enc}`", parse_mode="Markdown")
        WAIT.pop(uid)
        return

    # 🔐 تشفير بباسورد
    if state["step"] == "pass_text":
        state["text"] = text
        state["step"] = "pass_password"
        await update.message.reply_text("🔑 اكتب الباسورد")
        return

    if state["step"] == "pass_password":
        try:
            enc = encrypt_password(state["text"], text)
            expire = (datetime.now() + timedelta(minutes=MESSAGE_EXPIRE_MIN)).isoformat()
            save_message(uid, "password", state["text"], enc, expire)
            await update.message.reply_text(f"🔐 تم التشفير:\n`{enc}`", parse_mode="Markdown")
        except Exception:
            await update.message.reply_text("❌ فشل التشفير بالباسورد")

        WAIT.pop(uid)
        return

    # 🧩 فك التشفير
    if state["step"] == "decrypt_text":
        state["enc"] = text
        state["step"] = "decrypt_password"
        await update.message.reply_text(
            "🔑 اكتب الباسورد\n"
            "أو اكتب: no لو بدون باسورد"
        )
        return

    if state["step"] == "decrypt_password":
        enc = state["enc"]
        password = text

        row = get_message_by_encrypted(enc)
        if not row:
            await update.message.reply_text("❌ النص غير موجود")
            WAIT.pop(uid)
            return

        expire_at = datetime.fromisoformat(row[6])
        if datetime.now() > expire_at:
            await update.message.reply_text("❌ انتهت صلاحية الرسالة")
            WAIT.pop(uid)
            return

        try:
            if password.lower() == "no" and row[2] == "normal":
                dec = decrypt_normal(enc)
            elif row[2] == "password":
                dec = decrypt_password(enc, password)
            else:
                raise ValueError

            clear_attempts(uid)
            await update.message.reply_text(f"🔓 النص الأصلي:\n{dec}")

        except Exception:
            fail_attempt(uid)
            used = get_attempts(uid)[0]
            remaining = max(0, 3 - used)
            await update.message.reply_text(
                f"❌ فشل فك التشفير\n"
                f"المحاولات المتبقية: {remaining}"
            )

        WAIT.pop(uid)


# =========================
# App
# =========================
app = ApplicationBuilder().token(BOT_TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("menu", start))
app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

print("🤖 VaultZeroBot is Running...")
app.run_polling()
