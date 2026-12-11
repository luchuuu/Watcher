from datetime import datetime
import requests
from playwright.sync_api import sync_playwright

BOT_TOKEN = "9274998290:AAEBThvARmeB7-hPUHsNthwJ8aZhkQYIWpY"
CHAT_ID = "-5589690405"

PRIMARY_URL = "https://ticket.cineplexbd.com/home"
BACKUP_URL = "https://starcineplex.com"
MESSENGER_URL = "https://m.me/mycineplex"
END_TIMESTAMP = datetime(2026, 12, 20, 23, 59, 59).timestamp()

BRANCHES = {
    "Sony Square (Mirpur)": ["sony", "mirpur"],
    "Shimanto Square (Dhanmondi)": ["shimanto", "dhanmondi"],
    "Bashundhara City": ["bashundhara", "boshundhara"],
}

def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for _ in range(3):
        try:
            r = requests.post(
                url,
                data={"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True},
                timeout=15,
            )
            if r.ok:
                return True
        except Exception:
            pass
    return False

def is_live(text):
    t = text.lower()
    if "doomsday" not in t:
        return False
    has_dates = any(
        d in t for d in [
            "16 dec", "17 dec", "18 dec", "dec 16", "dec 17", "dec 18",
            "16/12", "17/12", "18/12", "16-12", "17-12", "18-12",
            "2026-12-16", "2026-12-17", "2026-12-18",
        ]
    )
    return has_dates or (t.count("doomsday") > 1)

def build_alert(text, source):
    t = text.lower()
    branch_lines = [
        f"• {name}: {'LISTED ON PORTAL' if any(k in t for k in keys) else 'Open link & select branch'}"
        for name, keys in BRANCHES.items()
    ]
    return (
        "🚨🚨 AVENGERS: DOOMSDAY TICKETS ARE LIVE! 🚨🚨\n\n"
        f"Detected on: {source}\n\n"
        + "\n".join(branch_lines)
        + f"\n\n1️⃣ Sony Square Mirpur:\n{PRIMARY_URL}\n\n"
        f"2️⃣ Shimanto Square Dhanmondi:\n{PRIMARY_URL}\n\n"
        f"3️⃣ Bashundhara City:\n{PRIMARY_URL}\n\n"
        f"⚡ Backups if website lags:\n• Main Site: {BACKUP_URL}\n• Messenger Bot: {MESSENGER_URL}"
    )

if datetime.now().timestamp() > END_TIMESTAMP:
    print("Past Dec 20 — exiting.")
    raise SystemExit(0)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    page = context.new_page()
    detected_text = None
    detected_src = None

    for url in (PRIMARY_URL, BACKUP_URL):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2500)
            body = page.inner_text("body")
            if is_live(body):
                detected_text = body
                detected_src = url
                break
        except Exception as e:
            print(f"Error checking {url}: {e}")

    browser.close()

if detected_text:
    send_telegram(build_alert(detected_text, detected_src))
    print("ALERT SENT!")
else:
    print("Checked — not live yet.")
