import os, re, asyncio, json, requests
from bs4 import BeautifulSoup
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
SESSION = os.environ.get("SESSION_STRING", "")

EK_BOT = os.environ.get("EK_BOT_USERNAME", "") # jaise @EarnKaroConverterBot
SOURCE_GROUP = int(os.environ.get("SOURCE_GROUP_ID", "0"))
TARGET_CHANNEL = int(os.environ.get("TARGET_CHANNEL_ID", "0"))

client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)

URL_RE = re.compile(r'https?://[^\s]+')

# Ye pending rakhega - Source ka link EK Bot ko bheja hai, reply ka wait hai
pending = {}  # {ek_msg_id: original_source_msg}
# Source se aaye link jo EK Bot ko bheje
waiting_links = []

def get_store_name(url):
    url = url.lower()
    if "【entity-nykaa¦canonical_name=Nykaa】" in url: return "【entity-Nykaa¦canonical_name=Nykaa】"
    if "【entity-ajio¦canonical_name=AJIO】" in url: return "【entity-AJIO¦canonical_name=AJIO】"
    if "【entity-amazon¦canonical_name=Amazon】" in url: return "【entity-Amazon¦canonical_name=Amazon】"
    if "flipkart" in url: return "Flipkart"
    if "【entity-myntra¦canonical_name=Myntra】" in url: return "【entity-Myntra¦canonical_name=Myntra】"
    if "【entity-meesho¦canonical_name=Meesho】" in url: return "【entity-Meesho¦canonical_name=Meesho】"
    return "Best Store"

def fetch_product(url):
    """Link se Pic + Title + Price + Desc nikalna"""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        soup = BeautifulSoup(r.text, "lxml")

        title = ""
        image = ""
        desc = ""
        price = ""
        mrp = ""

        # OpenGraph se
        def og(prop):
            t = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            return t["content"] if t and t.get("content") else ""

        title = og("og:title") or (soup.title.string if soup.title else "")
        image = og("og:image")
        desc = og("og:description")

        # JSON-LD se price nikalne ki koshish
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string)
                if isinstance(data, list): data = data[0]
                if isinstance(data, dict) and "offers" in data:
                    off = data["offers"]
                    if isinstance(off, list): off = off[0]
                    if "price" in off: price = str(off["price"])
                    if "priceCurrency" in off: pass
                if isinstance(data, dict) and "name" in data and not title:
                    title = data["name"]
            except: pass

        # Meta price tag se
        if not price:
            p = soup.find("meta", property="product:price:amount")
            if p: price = p.get("content", "")

        # Title saaf karna
        title = re.sub(r'\s+', ' ', title).strip()[:150]
        return {"title": title, "image": image, "desc": desc, "price": price, "mrp": mrp}
    except Exception as e:
        print("Fetch fail:", e)
        return {"title": "", "image": "", "desc": "", "price": "", "mrp": ""}

def make_format(store, info, profit_link, orig_text=""):
    title = info["title"] or "Best Deal Is Live!"
    price = info["price"]
    # Agar price nahi mila to original msg se price dhoondhna
    if not price:
        m = re.search(r'(?:Rs\.?|₹)\s?([\d,]+)', orig_text)
        if m: price = m.group(1)

    if price:
        line2 = f"{title} @ Rs {price} only on {store} Shop Now!..."
    else:
        line2 = f"{title} only on {store} Shop Now!..."

    caption = f"""🔥 {store}

{line2}

⭐ Limited Stock - Hurry Up!
✅ Best Quality | Trusted Store | Fast Delivery

🛒 GRAB NOW 👇
{profit_link}

#Deal #Loot #Offer #Shopping #Trending"""
    return caption

async def post_to_channel(profit_link, orig_text=""):
    store = get_store_name(profit_link)
    info = fetch_product(profit_link)
    caption = make_format(store, info, profit_link, orig_text)
    try:
        if info["image"]:
            await client.send_file(TARGET_CHANNEL, info["image"], caption=caption)
        else:
            await client.send_message(TARGET_CHANNEL, caption)
        print("Posted:", profit_link)
    except Exception as e:
        print("Post fail, text only:", e)
        await client.send_message(TARGET_CHANNEL, caption)

# ---------- KAAM 1 + 2 dono ka EK Bot Reply Handler ----------
@client.on(events.NewMessage(from_users=EK_BOT))
async def ek_reply_handler(event):
    text = event.raw_text or ""
    # "Convert Only Completed!" wala msg ignore
    if "Convert Only Completed" in text:
        return
    links = URL_RE.findall(text)
    if not links:
        return
    # Har profit link ke liye alag post (Nykaa wala format)
    # Agar ye reply Source Group ke liye tha, to bhi same format
    for link in links:
        await post_to_channel(link, text)
        await asyncio.sleep(2)

# ---------- KAAM 2 - Source Group Handler ----------
@client.on(events.NewMessage(chats=SOURCE_GROUP))
async def source_handler(event):
    text = event.raw_text or ""
    links = URL_RE.findall(text)
    if not links:
        return
    # Source ka link EK Bot ko bhej do convert karne ke liye
    # EK Bot reply karega, upar wala handler usko pakad ke post kar dega
    msg_to_ek = "\n".join(links)
    await client.send_message(EK_BOT, msg_to_ek)
    print("Source -> EK Bot bheja:", links)

# ---------- Keep Alive for Render ----------
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
def keep_alive():
    try:
        port = int(os.environ.get("PORT", "10000"))
        class H(BaseHTTPRequestHandler):
            def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
            def log_message(self, *a): pass
        threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), H).serve_forever(), daemon=True).start()
    except: pass

async def main():
    keep_alive()
    await client.start()
    print("BOT 24/7 ON - Dono kaam chal rahe hai")
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
