import os, requests
from datetime import datetime, timezone, timedelta

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID   = os.environ["CHAT_ID"]
NTFY      = os.environ.get("NTFY_TOPIC", "")
TEST      = os.environ.get("TEST") == "true"

SLUG = "avengers-doomsday"
API  = "https://api.kichole.com/catalog/api/movies?listing=active&orgId=0ab00001-0000-0000-0000-000000000001"
H = {"User-Agent": "Mozilla/5.0", "Origin": "https://starcineplex.com",
     "Referer": "https://starcineplex.com/", "Accept": "application/json"}
LINKS = ["https://starcineplex.com", "https://ticket.cineplexbd.com/home"]
BASELINE = {"bdReleaseMode": "coming-soon", "releaseClassification": "ComingSoon",
            "isNowShowing": False, "isUpcoming": True}

def now():
    return datetime.now(timezone(timedelta(hours=6))).strftime("%d %b, %I:%M:%S %p")

def notify(title, msg):
    text = f"{title}\n\n{msg}\n\nTime (Dhaka): {now()}\n" + "\n".join(LINKS)
    try:
        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                      json={"chat_id": CHAT_ID, "text": text}, timeout=15)
    except Exception as e:
        print("telegram error:", e)
    if NTFY:
        try:
            requests.post(f"https://ntfy.sh/{NTFY}", data=msg.encode(),
                          headers={"Title": title, "Priority": "urgent", "Click": LINKS[0]}, timeout=15)
        except Exception as e:
            print("ntfy error:", e)

if TEST:
    notify("Doomsday watcher TEST", "If you can see this, alerts work.")
    raise SystemExit

r = requests.get(API, headers=H, timeout=20)
r.raise_for_status()
d = r.json()
items = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), [])
movie = next((m for m in items if m.get("slug") == SLUG), None)

if movie is None:
    print(now(), "Doomsday not in listing")
else:
    cur = {k: movie.get(k) for k in BASELINE}
    print(now(), cur)
    if cur != BASELINE:
        notify("AVENGERS: DOOMSDAY STATUS CHANGED", f"Was {BASELINE}\nNow {cur}\nTickets may be live. Check now!")
