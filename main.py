import os
import re
import asyncio
import requests
from bs4 import BeautifulSoup
from flask import Flask
import threading
from telethon import TelegramClient, events
from telethon.sessions import StringSession

# --- ENV VARS ---
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
SOURCE_CHANNEL = os.environ.get("SOURCE_CHANNEL", "") # jaise @lootdeals
TARGET_CHANNEL = os.environ.get("TARGET_CHANNEL", "") # tera group/channel, jaise -100123... ya @mydeals
EK_BOT = "ekconverter9bot"
MY_USER_ID = int(os.environ.get("MY_USER_ID", "0")) # tera apna Telegram User ID

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot Live!"

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

# Kaunsa link kaha se aaya, iska hisab
pending_source_ids = {}  # EK bot ko bheja hua link -> source msg id
pending_my_ids = {}      # EK bot ko bheja hua link -> tera msg
source_store = {}        # source msg id -> original data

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

# --- 1. TERE APNE LINKS - Tu apne Bot ko bhejega ---
# Tu apne aap ko (Saved Messages) ya is Userbot wale account ko link bhejega
@client.on(events.NewMessage(outgoing=False))
async def my_link_handler(event):
    # Sirf tera msg, kisi aur ka nahi
    if event.sender_id != MY_USER_ID:
        return
    # Source channel aur EK bot ke msg yaha nahi aane chahiye
    if event.chat_id == getattr(event, 'chat_id', None):
        pass
    text = event.message.text or ""
    links = extract_links(text)
    # RULE 1: URL nahi hai to NO REPLY, chup chap return
    if not links:
        return
    # RULE 2: Har link ko alag-alag post karna hai
    for link in links:
        pending_my_ids[link] = True
        # EK bot ko /convertonly ke saath bhejo
        await client.send_message(EK_BOT, f"/convertonly {link}")
        await asyncio.sleep(3)

# --- 2. SOURCE CHANNEL KA POST ---
@client.on(events.NewMessage(chats=[SOURCE_CHANNEL] if SOURCE_CHANNEL else []))
async def source_handler(event):
    try:
        text = event.message.text or event.message.message or ""
        links = extract_links(text)
        if not links:
            return
        # Poora msg save kar lo taaki format/pic same rahe
        source_store[event.message.id] = {
            "text": text,
            "media": event.message.media,
            "buttons": event.message.reply_markup
        }
        # Har link ko /convertonly me forward karo
        for link in links:
            pending_source_ids[link] = event.message.id
            await client.send_message(EK_BOT, f"/convertonly {link}")
            await asyncio.sleep(3)
    except Exception as e:
        print("Source Error:", e)

# --- 3. EK BOT KA REPLY PAKADNA ---
@client.on(events.NewMessage(chats=[EK_BOT]))
async def ek_reply_handler(event):
    try:
        text = event.message.text or ""
        profit_links = extract_links(text)
        if not profit_links:
            return
        profit_link = profit_links[0]

        # Kya ye Source wala hai?
        is_source = False
        for orig_link in list(pending_source_ids.keys()):
            is_source = True
            source_id = pending_source_ids.pop(orig_link)
            break

        if is_source and source_id in source_store:
            # SOURCE FLOW: EK bot ne format+pic same rakha, bas link badla
            # Usi msg ko apne channel me post kar do
            orig = source_store.pop(source_id)
            new_text = orig["text"]
            # Purane links ko naye se replace karo
            for old in extract_links(orig["text"]):
                new_text = new_text.replace(old, profit_link)
            if orig["media"]:
                await client.send_file(TARGET_CHANNEL, orig["media"], caption=new_text, reply_markup=orig["buttons"])
            else:
                await client.send_message(TARGET_CHANNEL, new_text, reply_markup=orig["buttons"])
            return

        # Kya ye TERA khud ka link hai?
        if pending_my_ids:
            pending_my_ids.clear()
            # TERA FLOW: Maxx Saver Format banao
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
