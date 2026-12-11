import re
from datetime import datetime, timezone, timedelta
import requests
from playwright.sync_api import sync_playwright

# --- TELEGRAM CONFIGURATION ---
BOT_TOKEN = "9274998290:AAEBThvARmeB7-hPUHsNthwJ8aZhkQYIWpY"
CHAT_ID = "-5589690405"
# ------------------------------

DHAKA_TZ = timezone(timedelta(hours=6))
END_TIME = datetime(2026, 12, 20, 23, 59, 59, tzinfo=DHAKA_TZ)

URLS = [
    ("Primary Ticket Portal", "https://ticket.cineplexbd.com/home"),
    ("Official Star Cineplex Site", "https://starcineplex.com"),
]
MESSENGER_URL = "https://m.me/mycineplex"

BRANCHES = {
    "Sony Square (Mirpur)": ["sony", "mirpur"],
    "Shimanto Square (Dhanmondi)": ["shimanto", "dhanmondi"],
    "Bashundhara City (Panthapath)": ["bashundhara", "boshundhara"],
    "SKS Tower (Mohakhali)": ["sks", "mohakhali"],
}

TARGET_DATE_PATTERNS = [
    r"\b1[6-8]\s*dec(?:ember)?\b",
    r"\bdec(?:ember)?\s*1[6-8]\b",
    r"\b1[6-8][/-]12(?:[/-]2026)?\b",
    r"\b2026-12-1[6-8]\b",
]


def dhaka_now_str() -> str:
    return datetime.now(DHAKA_TZ).strftime("%d %b %Y, %I:%M:%S %p BST")


def escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def send_telegram(html_message: str) -> bool:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for attempt in range(1, 4):
        try:
            resp = requests.post(
                api_url,
                data={
                    "chat_id": CHAT_ID,
                    "text": html_message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=15,
            )
            if resp.ok:
                print(f"[{dhaka_now_str()}] Telegram alert delivered.")
                return True
            print(f"Telegram API error (attempt {attempt}): {resp.status_code} - {resp.text}")
        except Exception as err:
            print(f"Telegram request failed (attempt {attempt}): {err}")
    return False


def analyze_page(visible_text: str, raw_html: str, api_payloads: list[str]) -> dict:
    t = visible_text.lower()
    h = raw_html.lower()
    joined_api = "\n".join(api_payloads).lower()

    doomsday_visible_count = t.count("doomsday")
    doomsday_in_api = "doomsday" in joined_api
    doomsday_present = (doomsday_visible_count > 0) or ("doomsday" in h) or doomsday_in_api

    if not doomsday_present:
        return {"live": False, "reason": "Doomsday not found on page."}

    # 1. Check for Dec 16, 17, or 18 date strings
    matched_dates = []
    for pat in TARGET_DATE_PATTERNS:
        matched_dates.extend(re.findall(pat, t))
    matched_dates = sorted(set(matched_dates))

    # 2. Extract any showtime patterns (e.g., 11:00 AM, 07:30 PM) near Doomsday or in booking UI
    matched_times = sorted(set(re.findall(r"\b(?:0?[1-9]|1[0-2]):[0-5][0-9]\s*(?:am|pm)\b", t)))[:6]

    # 3. Check if Doomsday moved into Now Showing / Buy Ticket / Dropdown options (appears 2+ times visibly)
    in_active_listing = doomsday_visible_count > 1

    # 4. Check if backend XHR/JSON API returned Doomsday with schedule/hall/showtime keys
    api_has_schedule = doomsday_in_api and any(
        k in joined_api for k in ["showtime", "show_time", "hall", "seat", "schedule", "2026-12-1"]
    )

    is_ticket_live = bool(matched_dates) or in_active_listing or api_has_schedule

    if not is_ticket_live:
        return {
            "live": False,
            "reason": f"Coming Soon only (visible_count={doomsday_visible_count}, dates=0, api_schedule={api_has_schedule})",
        }

    # Check which branches appear on the portal
    active_branches = [
        name for name, keys in BRANCHES.items() if any(k in t or k in joined_api for k in keys)
    ]

    reasons = []
    if matched_dates:
        reasons.append(f"Dates matched: {', '.join(d.upper() for d in matched_dates)}")
    if in_active_listing:
        reasons.append(f"Listed in active booking section ({doomsday_visible_count}x mentions)")
    if api_has_schedule:
        reasons.append("Showtime/hall data detected in live booking API")

    return {
        "live": True,
        "reasons": reasons,
        "dates": matched_dates,
        "times": matched_times,
        "branches": active_branches,
    }


def build_alert_html(source_label: str, source_url: str, analysis: dict) -> str:
    reasons_text = "\n".join(f"• {escape_html(r)}" for r in analysis["reasons"])

    if analysis["branches"]:
        branch_text = "\n".join(f"✅ {escape_html(b)}" for b in analysis["branches"])
    else:
        branch_text = "• Open portal & select your preferred branch"

    times_line = ""
    if analysis["times"]:
        times_line = f"\n🕒 <b>Detected Showtimes:</b> {escape_html(', '.join(t.upper() for t in analysis['times']))}\n"

    return (
        "🚨🚨 <b>AVENGERS: DOOMSDAY TICKETS ARE LIVE!</b> 🚨🚨\n\n"
        f"📡 <b>Detected via:</b> {escape_html(source_label)}\n"
        f"⏱ <b>Time (Dhaka):</b> {escape_html(dhaka_now_str())}\n\n"
        f"🔍 <b>Trigger Details:</b>\n{reasons_text}\n"
        f"{times_line}\n"
        f"🏢 <b>Branch Status:</b>\n{branch_text}\n\n"
        f"🎟 <b>Book Immediately:</b>\n"
        f"👉 <a href=\"https://ticket.cineplexbd.com/home\">Open Star Cineplex Ticket Portal</a>\n"
        f"👉 <a href=\"{escape_html(source_url)}\">Open Detected Page Directly</a>\n\n"
        f"⚡ <b>Backups (if main portal lags):</b>\n"
        f"• <a href=\"https://starcineplex.com\">starcineplex.com</a>\n"
        f"• <a href=\"{MESSENGER_URL}\">Official Messenger Booking Bot</a>"
    )


def main():
    if datetime.now(DHAKA_TZ) > END_TIME:
        print(f"[{dhaka_now_str()}] Monitoring window (through Dec 20) ended. Exiting.")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 900},
        )
        page = context.new_page()

        for label, url in URLS:
            api_payloads: list[str] = []

            def handle_response(response):
                try:
                    ctype = response.headers.get("content-type", "")
                    if "json" in ctype or "text/plain" in ctype:
                        body = response.text()
                        if "doomsday" in body.lower():
                            api_payloads.append(body[:15000])
                except Exception:
                    pass

            page.on("response", handle_response)

            try:
                page.goto(url, wait_until="networkidle", timeout=35000)
                page.wait_for_timeout(2000)

                visible_text = page.inner_text("body")
                raw_html = page.content()
                result = analyze_page(visible_text, raw_html, api_payloads)

                print(f"[{dhaka_now_str()}] {label} -> {result.get('reason', 'LIVE!')}")

                if result["live"]:
                    alert_msg = build_alert_html(label, url, result)
                    send_telegram(alert_msg)
                    browser.close()
                    return
            except Exception as exc:
                print(f"[{dhaka_now_str()}] Error checking {label} ({url}): {exc}")
            finally:
                page.remove_listener("response", handle_response)

        browser.close()
        print(f"[{dhaka_now_str()}] Check complete — tickets not live yet.")


if __name__ == "__main__":
    main()
