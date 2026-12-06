import os
import asyncio
import threading
from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

# --- ENV VARIABLES ---
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")

# Yaha comma se jitne chahe source group daal de
# Example: -1001234567890,-1009876543210,@groupusername
SOURCE_GROUPS_RAW = os.environ.get("SOURCE_GROUPS", "")
FORWARD_TO_BOT = os.environ.get("FORWARD_TO_BOT", "")  # Jisko forward karna hai, us bot ka username - jaise @ekconverter9bot

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot Live!"

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

# Source groups ko list me badlo
def get_source_list():
    sources = []
    for s in SOURCE_GROUPS_RAW.split(","):
        s = s.strip()
        if not s:
            continue
        # Agar number hai to int banao, nahi to username hi rakho
        try:
            sources.append(int(s))
        except:
            sources.append(s)
    return sources

SOURCE_LIST = get_source_list()
print(f"Listening on: {SOURCE_LIST}")
print(f"Forwarding to: {FORWARD_TO_BOT}")

@client.on(events.NewMessage(chats=SOURCE_LIST if SOURCE_LIST else []))
async def forward_handler(event):
    try:
        # Bas forward kar do, kuch change mat karo
        await client.forward_messages(FORWARD_TO_BOT, event.message)
        print(f"Forwarded msg {event.message.id} from {event.chat_id}")
    except Exception as e:
        print("Forward Error:", e)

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
