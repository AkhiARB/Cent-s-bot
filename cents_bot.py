import os
import time
import requests
from bs4 import BeautifulSoup

# Official CISIA CEnT-S English Calendar URL
URL = "https://testcisia.it/calendario.php?tolc=cents&l=gb&lingua=inglese"

# How many times to check per 5-minute GitHub Actions run, and gap between checks
CHECKS_PER_RUN = 5
CHECK_INTERVAL = 60  # seconds (1 minute)

# Formats to watch: keep ["CENT@HOME"] or change to ["CENT@HOME", "CENT@UNI"]
TARGET_FORMATS = ["CENT@HOME"]

# Optional filters (leave empty [] to match ALL)
# Partial lowercase names work, e.g. ["sapienza", "padova", "bologna"]
PREFERRED_UNIVERSITIES = []

# Optional date filters in DD/MM/YYYY format, e.g. ["12/01/2027", "15/01/2027"]
PREFERRED_DATES = []

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

def send_telegram(title, message):
    """Sends an instant Telegram message to one or more comma-separated chat IDs."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Error: TELEGRAM_TOKEN or TELEGRAM_CHAT_ID secret is missing.")
        return

    api_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    chat_ids = [cid.strip() for cid in TELEGRAM_CHAT_ID.split(",") if cid.strip()]

    for chat_id in chat_ids:
        payload = {
            "chat_id": chat_id,
            "text": f"🚨 {title}\n\n{message}\n\nCheck now: {URL}",
            "disable_web_page_preview": True,
        }
        try:
            resp = requests.post(api_url, json=payload, timeout=15)
            resp.raise_for_status()
            print(f"Telegram alert sent to {chat_id}.")
        except requests.RequestException as e:
            print(f"Failed to send Telegram alert to {chat_id}: {e}")


def check_seats():
    """Fetches the CISIA calendar with 1 retry after 10s on network/DNS errors."""
    response = None

    for attempt in range(2):
        try:
            response = requests.get(URL, headers=HEADERS, timeout=15)
            response.raise_for_status()
            break
        except requests.RequestException as e:
            if attempt == 0:
                print(f"[Retry] Temporary error: {e}. Retrying in 10s...")
                time.sleep(10)
            else:
                print(f"[Error] Failed to fetch page after retry: {e}")
                return []

    soup = BeautifulSoup(response.text, "html.parser")
    available_sessions = []

    for row in soup.find_all("tr"):
        cols = [td.get_text(strip=True) for td in row.find_all("td")]

        if len(cols) >= 7:
            row_text = " ".join(cols).upper()

            matched_format = next((fmt for fmt in TARGET_FORMATS if fmt in row_text), None)
            if not matched_format or "AVAILABLE SEATS" not in row_text:
                continue

            university = cols[1]
            seats = cols[5]
            test_date = cols[7] if len(cols) > 7 else "Unknown Date"

            if PREFERRED_UNIVERSITIES:
                uni_lower = university.lower()
                if not any(pref.lower() in uni_lower for pref in PREFERRED_UNIVERSITIES):
                    continue

            if PREFERRED_DATES:
                if not any(d in test_date for d in PREFERRED_DATES):
                    continue

            available_sessions.append(f"• [{matched_format}] {university} ({test_date}) - {seats} seats")

    return available_sessions

def main():

    for i in range(CHECKS_PER_RUN):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] Check {i + 1}/{CHECKS_PER_RUN}: Checking CISIA CEnT-S calendar...")

        available = check_seats()
        if available:
            print(f"  Found {len(available)} open session(s)!")
            details = "\n".join(available[:10])
            send_telegram("CEnT-S Seat Available!", details)
        else:
            print("  No matching seats available right now.")

        # Wait 60 seconds before the next check, except after the final one
        if i < CHECKS_PER_RUN - 1:
            time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
    
