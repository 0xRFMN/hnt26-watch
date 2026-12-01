#!/usr/bin/env python3
"""
Watches Ridgeback Defense RHODIE 6 for a restock (any color).
Reads the WooCommerce Store API and sends a push through ntfy.sh when a
color variant flips to in stock. A failed fetch retries, then exits cleanly
so the GitHub run never shows as failed for a temporary site hiccup.
"""

import json
import os
import time
import urllib.request

STORE_API = "https://ridgebackdefense.com/wp-json/wc/store/v1/products"
SLUG = "rhodie-6"
PRODUCT_URL = "https://ridgebackdefense.com/product/rhodie-6/"
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (restock watcher)", "Accept": "application/json"}


def get_json(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r)
        except Exception as e:
            print(f"fetch attempt {i + 1} failed: {e}")
            time.sleep(5 * (i + 1))
    return None


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def notify(title, message, click):
    for i in range(3):
        try:
            req = urllib.request.Request(
                f"https://ntfy.sh/{NTFY_TOPIC}",
                data=message.encode("utf-8"),
                headers={"Title": title, "Priority": "urgent",
                         "Tags": "rotating_light", "Click": click},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=20)
            return True
        except Exception as e:
            print(f"notify attempt {i + 1} failed: {e}")
            time.sleep(5)
    return False


def main():
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    products = get_json(f"{STORE_API}?slug={SLUG}")
    if not products:
        print(f"{ts} could not reach Ridgeback; will try next run")
        return
    p = products[0]
    price = int(p["prices"]["price"]) / 100
    state = load_state()
    hits = []

    for v in p.get("variations", []):
        vid = str(v["id"])
        color = next((a["value"] for a in v["attributes"] if "Color" in a["name"]), vid)
        d = get_json(f"{STORE_API}/{vid}")
        if d is None:
            print(f"{ts} {color}: fetch failed, keeping last state")
            continue
        in_stock = bool(d.get("is_in_stock"))
        print(f"{ts} RHODIE 6 {color} | ${price:,.2f} | in_stock={in_stock}")
        if in_stock and not state.get(vid):
            hits.append(color.upper())
        state[vid] = in_stock

    if hits:
        sent = notify("RHODIE 6 IN STOCK",
                      f"Colors: {', '.join(hits)} at ${price:,.0f}. Tap to buy.",
                      PRODUCT_URL)
        if not sent:
            for v in p.get("variations", []):
                if next((a["value"] for a in v["attributes"] if "Color" in a["name"]), "").upper() in hits:
                    state[str(v["id"])] = False
        print(f"{ts} alert sent={sent}: {hits}")

    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


if __name__ == "__main__":
    main()
