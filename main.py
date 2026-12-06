import os
import re
import threading
import urllib.request
import urllib.error
import telebot
from flask import Flask

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHANNEL_ID = os.environ.get("CHANNEL_ID")

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Live!"

def get_product_info(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as res:
            html = res.read().decode('utf-8', errors='ignore')
        def get_og(prop):
            m = re.search(r'property=["\']' + prop + r'["\']\s+content=["\'](.*?)["\']', html)
            if not m:
                m = re.search(r'content=["\'](.*?)["\']\s+property=["\']' + prop + r'["\']', html)
            return m.group(1) if m else None
        title = get_og("og:title")
        if not title:
            m2 = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
            title = m2.group(1).strip() if m2 else "Amazing Deal Alert"
        image = get_og("og:image")
        desc = get_og("og:description") or ""
        price_match = re.search(r'₹\s?[\d,]+', html)
        price = price_match.group(0) if price_match else ""
        return title.strip()[:110], image, desc, price
    except Exception:
        return "Amazing Deal You Can't Miss", None, "", ""

def make_post(title, price, link, desc):
    caption = f"🔥 {title}\n\n"
    if price:
        caption += f"💰 Price: {price} - LOOT PRICE!\n\n"
    if desc:
        caption += f"{desc.strip()[:130]}...\n\n"
    caption += "⭐ Limited Stock - Hurry Up!\n"
    caption += "✅ Best Quality | Trusted Store | Fast Delivery\n\n"
    caption += f"🛒 GRAB NOW 👇\n{link}\n\n"
    caption += "#Deal #Loot #Offer #Shopping #Trending"
    return caption

@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(message, "Hi! Mujhe koi bhi link bhejo, main uski photo ke saath catchy post bana ke channel me daal dunga 🔥")

@bot.message_handler(func=lambda m: m.text and 'http' in m.text)
def handle_link(message):
    url = re.search(r'https?://\S+', message.text).group(0)
    bot.reply_to(message, "⏳ Wait... Making your killer post...")
    title, image, desc, price = get_product_info(url)
    caption = make_post(title, price, url, desc)
    try:
        if image:
            bot.send_photo(CHANNEL_ID, image, caption=caption)
        else:
            bot.send_message(CHANNEL_ID, caption, disable_web_page_preview=False)
        bot.reply_to(message, "✅ Done! Channel me post kar diya 🔥")
    except Exception as e:
        bot.reply_to(message, f"Photo me issue aaya, text bhej raha hu. Error: {e}")
        try:
            bot.send_message(CHANNEL_ID, caption)
        except:
            pass

def run_bot():
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60)
        except Exception:
            continue

threading.Thread(target=run_bot, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
