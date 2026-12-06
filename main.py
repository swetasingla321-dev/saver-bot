import os
import re
import asyncio
import requests
from bs4 import BeautifulSoup
from flask import Flask
import threading
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from collections import deque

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

# --- NEW QUEUE SYSTEM ---
# Har source msg ke liye: {text, file, buttons, orig_links, converted_links, done_count}
source_store = {}
# EK bot ko bheje hue har link ka order: (type, msg_id, link_index)
# type = 'source' ya 'my'
pending_queue = deque()

# Buttons ke andar ke link bhi badalne ke liye
def replace_links_in_buttons(buttons, link_map):
    if not buttons:
        return buttons
    try:
        for row in buttons.rows:
            for btn in row.buttons:
                if hasattr(btn, 'url') and btn.url and btn.url in link_map:
                    btn.url = link_map[btn.url]
    except Exception as e:
        print("Button replace error:", e)
    return buttons

async def try_post_source(msg_id):
    """Agar saare link convert ho gaye to post kar do"""
    if msg_id not in source_store:
        return
    data = source_store[msg_id]
    # Kya saare convert ho gaye?
    if len(data["converted"]) != len(data["orig_links"]):
        return

    # Link Map banao: purana -> naya (apni-apni jagah)
    link_map = {}
    for old, new in zip(data["orig_links"], data["converted"]):
        # Agar EK bot ne reply nahi diya to purana hi rakho
        link_map[old] = new if new else old

    new_text = data["text"]
    # Ek-ek karke replace karo, saare ek saath nahi
    for old, new in link_map.items():
        new_text = new_text.replace(old, new)

    new_buttons = replace_links_in_buttons(data["buttons"], link_map)

    try:
        if data["file"]:
            await client.send_file(TARGET_CHANNEL, data["file"], caption=new_text, reply_markup=new_buttons)
        else:
            await client.send_message(TARGET_CHANNEL, new_text, reply_markup=new_buttons)
        print(f"Posted source msg {msg_id} with {len(link_map)} links")
    except Exception as e:
        print("Post Error:", e)
    finally:
        del source_store[msg_id]

async def timeout_check_source(msg_id):
    """60 sec baad bhi convert na ho to original se hi post kar do"""
    await asyncio.sleep(60)
    if msg_id in source_store:
        print(f"Timeout for {msg_id}, posting with original/partial links")
        data = source_store[msg_id]
        # Jo convert nahi hue unko None rakho, try_post_source original use karega
        # Baaki pending queue se is msg ke entries hata do
        global pending_queue
        pending_queue = deque([p for p in pending_queue if not (p[0] == 'source' and p[1] == msg_id)])
        # converted list ko orig ke barabar karo
        while len(data["converted"]) < len(data["orig_links"]):
            data["converted"].append(None)
        await try_post_source(msg_id)

# --- 1. TERE APNE LINKS ---
my_pending = deque() # profit links ke liye bas order

@client.on(events.NewMessage(outgoing=False))
async def my_link_handler(event):
    if event.sender_id != MY_USER_ID:
        return
    text = event.message.text or ""
    links = extract_links(text)
    if not links:
        return
    for link in links:
        my_pending.append(link)
        pending_queue.append(('my', None, None))
        await client.send_message(EK_BOT, f"/convertonly {link}")
        await asyncio.sleep(3)

# --- 2. SOURCE CHANNEL KA POST - FORMAT SAME RAKHO ---
@client.on(events.NewMessage(chats=[SOURCE_CHANNEL] if SOURCE_CHANNEL else []))
async def source_handler(event):
    try:
        text = event.message.text or event.message.message or ""
        links = extract_links(text)

        # Agar link hi nahi hai to bhi same format me forward kar do
        if not links:
            file_path = None
            if event.message.media:
                try:
                    file_path = await event.message.download_media()
                except:
                    file_path = None
            if file_path:
                await client.send_file(TARGET_CHANNEL, file_path, caption=text, reply_markup=event.message.reply_markup)
            else:
                await client.send_message(TARGET_CHANNEL, text, reply_markup=event.message.reply_markup)
            return

        file_path = None
        if event.message.media:
            try:
                file_path = await event.message.download_media()
            except:
                file_path = None

        msg_id = event.message.id
        source_store[msg_id] = {
            "text": text,
            "file": file_path,
            "buttons": event.message.reply_markup,
            "orig_links": links,
            "converted": []  # Isme order se profit link aayenge
        }

        # Har link ko alag se bhejo, par uska index yaad rakho
        for idx, link in enumerate(links):
            pending_queue.append(('source', msg_id, idx))
            await client.send_message(EK_BOT, f"/convertonly {link}")
            await asyncio.sleep(3)

        # Timeout task start karo
        asyncio.create_task(timeout_check_source(msg_id))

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

        if not pending_queue:
            return

        p_type, msg_id, idx = pending_queue.popleft()

        # SOURCE WALA HAI
        if p_type == 'source':
            if msg_id in source_store:
                data = source_store[msg_id]
                # Sahi jagah pe daalo - converted list ko idx tak bharo
                while len(data["converted"]) <= idx:
                    data["converted"].append(None)
                data["converted"][idx] = profit_link
                await try_post_source(msg_id)
            return

        # TERA WALA HAI
        if p_type == 'my':
            if my_pending:
                my_pending.popleft()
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
