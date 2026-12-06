import os
import re
import asyncio
import requests
from bs4 import BeautifulSoup
from flask import Flask
import threading
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
SOURCE_CHANNEL = os.environ.get("SOURCE_CHANNEL", "")
TARGET_CHANNEL = os.environ.get("TARGET_CHANNEL", "")
EK_BOT = "ekconverter9bot"
MY_USER_ID = int(os.environ.get("MY_USER_ID", "0"))

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot Live!"

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

# Queue system - jo pehle gaya, uska hi reply pehle aayega
from collections import deque
source_queue = deque()  # source msg ids ki line
my_queue = deque()      # tere msg ki line
source_store = {}

def extract_links(text):
    if not text:
        return []
    return re.findall(r'https?://\S+', text)

def get_product_info(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        soup = BeautifulSoup(r.text, 'html.parser')
        def get_og(prop):
            tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            return tag.get("content") if tag else None
        title = get_og("og:title") or (soup.title.string if soup.title else "Amazing Deal")
        image = get_og("og:image")
        desc = get_og("og:description") or ""
        m = re.search(r'₹\s?[\d,]+', r.text)
        price = m.group(0) if m else ""
        return title.strip()[:100], image, desc, price
    except:
        return "Amazing Deal You Can't Miss", None, "", ""

def make_maxx_format(title, price, link, desc):
    caption = f"🔥 *{title}*\n\n"
    if price:
        caption += f"💰 *Price: {price}* - LOOT LO!\n\n"
    if desc:
        caption += f"{desc[:120]}...\n\n"
    caption += f"⭐ Limited Stock - Jaldi Karo, Khatam Hone Wala Hai!\n✅ Best Quality | Trusted Store\n\n"
    caption += f"🛒 *GRAB NOW* 👇\n{link}\n\n#Deal #Loot #Offer #Shopping"
    return caption

# --- 1. TERE APNE LINKS ---
@client.on(events.NewMessage(outgoing=False))
async def my_link_handler(event):
    if event.sender_id != MY_USER_ID:
        return
    # EK Bot ka msg yaha mat pakadna
    if event.chat_id and str(event.chat_id).endswith("ekconverter9bot"):
        return
    text = event.message.text or ""
    links = extract_links(text)
    if not links:
        return
    for link in links:
        my_queue.append(link)
        await client.send_message(EK_BOT, f"/convertonly {link}")
        await asyncio.sleep(3)

# --- 2. SOURCE CHANNEL KA POST - FORMAT SAVE KARO ---
@client.on(events.NewMessage(chats=[SOURCE_CHANNEL] if SOURCE_CHANNEL else []))
async def source_handler(event):
    try:
        text = event.message.text or event.message.message or ""
        links = extract_links(text)
        if not links:
            return
        # Pic ko download karke rakh lo, taaki same pic bhej sake
        file_path = None
        if event.message.media:
            try:
                file_path = await event.message.download_media()
            except:
                file_path = None

        source_store[event.message.id] = {
            "text": text,
            "file": file_path,
            "buttons": event.message.reply_markup,
            "entities": event.message.entities
        }
        for link in links:
            source_queue.append(event.message.id)
            await client.send_message(EK_BOT, f"/convertonly {link}")
            await asyncio.sleep(3)
    except Exception as e:
        print("Source Error:", e)

# --- 3. EK BOT KA REPLY ---
@client.on(events.NewMessage(chats=[EK_BOT]))
async def ek_reply_handler(event):
    try:
        text = event.message.text or ""
        profit_links = extract_links(text)
        if not profit_links:
            return
        profit_link = profit_links[0]

        # Pehle check karo - kya ye SOURCE wala hai? Queue me hai?
        if source_queue:
            source_id = source_queue.popleft()
            if source_id in source_store:
                orig = source_store.pop(source_id)
                new_text = orig["text"]
                for old in extract_links(orig["text"]):
                    new_text = new_text.replace(old, profit_link)
                
                # SOURCE FLOW: Same pic + Same text + Same buttons, bas link naya
                if orig["file"]:
                    await client.send_file(TARGET_CHANNEL, orig["file"], caption=new_text, reply_markup=orig["buttons"])
                else:
                    await client.send_message(TARGET_CHANNEL, new_text, reply_markup=orig["buttons"])
                return

        # Nahi to TERA wala hai
        if my_queue:
            my_queue.popleft()
            title, image, desc, price = get_product_info(profit_link)
            caption = make_maxx_format(title, price, profit_link, desc)
            if image:
                try:
                    await client.send_file(TARGET_CHANNEL, image, caption=caption)
                except:
                    await client.send_message(TARGET_CHANNEL, caption)
            else:
                await client.send_message(TARGET_CHANNEL, caption)
    except Exception as e:
        print("EK Reply Error:", e)

async def main():
    await client.start()
    print("Userbot Started...")
    await client.run_until_disconnected()

def run_bot():
    asyncio.run(main())

threading.Thread(target=run_bot, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
