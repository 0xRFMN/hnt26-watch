#!/usr/bin/env python3
"""
Watches MDT's HNT26 blem listing for a Remington 700 LA CIP 3.850 restock.
Sends a push notification through ntfy.sh when a matching variant becomes available.

Setup:
  1. Install the ntfy app on your phone and subscribe to the topic set in NTFY_TOPIC below.
  2. Run once by hand:  python3 hnt26_watch.py
  3. Schedule every 5 minutes with cron:
       */5 * * * * /usr/bin/python3 /home/you/hnt26_watch.py >> /home/you/hnt26_watch.log 2>&1

Standard library only. Python 3.8+.
"""

import json
import os
import sys
import time
import urllib.request

PRODUCT_JS = "https://mdttac.com/products/hnt26-chassis-system-factory-second.js"
PRODUCT_URL = "https://mdttac.com/products/hnt26-chassis-system-factory-second"

# Variants to watch. A variant matches if its title contains this text.
MATCH_TEXT = "Remington 700 LA"

# Pick a long random topic name so strangers can't guess it.
NTFY_TOPIC = os.environ["NTFY_TOPIC"]

# Remembers which variants were already alerted, so you get one alert per restock.
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hnt26_state.json")


def fetch_variants():
    req = urllib.request.Request(
        PRODUCT_JS,
        headers={"User-Agent": "Mozilla/5.0 (restock watcher)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    return data["variants"]


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


def notify(title, message):
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={
            "Title": title,
            "Priority": "urgent",
            "Tags": "rotating_light",
            "Click": PRODUCT_URL,
        },
        method="POST",
    )
    urllib.request.urlopen(req, timeout=20)


def main():
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        variants = fetch_variants()
    except Exception as e:
        print(f"{ts} fetch failed: {e}")
        sys.exit(1)

    state = load_state()
    in_stock = []

    for v in variants:
        if MATCH_TEXT not in v["title"]:
            continue
        vid = str(v["id"])
        available = bool(v["available"])
        price = v["price"] / 100
        print(f"{ts} {v['title']} | ${price:,.2f} | available={available}")

        if available and not state.get(vid):
            in_stock.append(f"{v['title']}: ${price:,.2f}")
        state[vid] = available

    if in_stock:
        notify("HNT26 Rem 700 LA blem IN STOCK", "\n".join(in_stock))
        print(f"{ts} ALERT SENT: {in_stock}")

    save_state(state)


if __name__ == "__main__":
    main()
