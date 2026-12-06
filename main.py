import os, re, threading, requests
from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
SESSION = os.getenv("SESSION_STRING", "")
SOURCE = os.getenv("SOURCE_CHANNEL", "")
TARGET = int(os.getenv("TARGET_CHANNEL", "0"))
MY_ID = int(os.getenv("MY_USER_ID", "0"))

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is Live!"

client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)

def convert_link(text):
    # Yaha teri link convert wali logic aayegi
    # Example: Amazon link me tag add karna
    return text

@client.on(events.NewMessage(chats=SOURCE))
async def handler(event):
    if event.sender_id != MY_ID:
        return
    text = event.raw_text or ""
    if "/convertonly" not in text.lower() and "http" not in text:
        return
    new_text = convert_link(text)
    await client.send_message(TARGET, new_text)
    print("Forwarded:", new_text[:100])

def run_bot():
    print("BOT RUNNING...")
    client.start()
    client.run_until_disconnected()

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=10000)
