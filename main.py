from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import os

TOKEN = os.environ.get("TOKEN")
CHANNEL_ID = int(os.environ.get("CHANNEL_ID"))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    link = update.message.text
    if "earnkaro" not in link.lower() and "ekaro" not in link.lower():
        await update.message.reply_text("❌ Bhai ye Profit Link nahi hai! Pehle EarnKaro se convert karke bhej.")
        return
    context.user_data['link'] = link
    keyboard = [[InlineKeyboardButton("✅ YES, Post Kar De", callback_data="post"),
                 InlineKeyboardButton("❌ NO", callback_data="cancel")]]
    await update.message.reply_text(f"✅ Profit Link mil gaya!\n\n{link}\n\nChannel pe post kar du?", reply_markup=InlineKeyboardMarkup(keyboard))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "post":
        link = context.user_data.get('link')
        msg = f"🔥 LOOT DEAL 🔥\n\nAbhi saste me mil raha hai 👇\n\n{link}\n\n#ad"
        await context.bot.send_message(chat_id=CHANNEL_ID, text=msg)
        await query.edit_message_text("✅ Ho gaya! Channel pe post kar diya.")
    else:
        await query.edit_message_text("❌ Cancel kar diya.")

app = Application.builder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, start))
app.add_handler(CallbackQueryHandler(button))
app.run_polling()
