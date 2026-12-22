"""
MyGold — Robot Update Harga Emas Harian (Gratis & Otomatis)
Mengambil harga jual & buyback harian: Antam, Galeri24, dan UBS.
Menyimpan hasil ke prices.json (termasuk riwayat harian 365 hari).
"""

import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen

WIB = timezone(timedelta(hours=7))
DATA_FILE = "prices.json"
MIN_VALID_PRICE = 1_000_000
MAX_VALID_PRICE = 10_000_000

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "application/json,text/html;q=0.9,*/*;q=0.8",
}


def valid_price(val):
    try:
        n = int(float(val))
        return n if MIN_VALID_PRICE <= n <= MAX_VALID_PRICE else None
    except Exception:
        return None


def parse_rp(text):
    digits = re.sub(r"[^0-9]", "", str(text or ""))
    return valid_price(digits) if digits else None


def fetch_json(url, timeout=20):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_from_logammulia_api():
    result = {}
    try:
        data = fetch_json("https://logam-mulia-api.vercel.app/prices/hargaemas-org")
        items = data.get("data", []) if isinstance(data, dict) else []
        for item in items:
            sell = valid_price(item.get("sell"))
            buyback = valid_price(item.get("buy"))
            if sell and buyback and "antam" not in result:
                result["antam"] = {"jual": sell, "buyback": buyback}
    except Exception as exc:
        print(f"[INFO] Sumber publik Antam dilewati: {exc}")
    return result


def read_manual_overrides():
    overrides = {}
    mapping = {
        "antam": ("MANUAL_ANTAM_JUAL", "MANUAL_ANTAM_BUYBACK"),
        "galeri24": ("MANUAL_GALERI24_JUAL", "MANUAL_GALERI24_BUYBACK"),
        "ubs": ("MANUAL_UBS_JUAL", "MANUAL_UBS_BUYBACK"),
    }
    for brand, (k_jual, k_buy) in mapping.items():
        jual = parse_rp(os.getenv(k_jual, ""))
        buy = parse_rp(os.getenv(k_buy, ""))
        if jual or buy:
            overrides[brand] = {}
            if jual:
                overrides[brand]["jual"] = jual
            if buy:
                overrides[brand]["buyback"] = buy
    return overrides


def load_existing():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "updated_at": "",
        "date": "",
        "source": "seed",
        "latest": {
            "antam": {"name": "Antam", "jual": 2438000, "buyback": 2187000, "spread": 251000, "spread_pct": 10.3, "change_rp": -20000, "change_pct": -0.8},
            "galeri24": {"name": "Galeri24", "jual": 2338000, "buyback": None, "spread": None, "spread_pct": None, "change_rp": 5000, "change_pct": 0.2},
            "ubs": {"name": "UBS", "jual": 2278000, "buyback": None, "spread": None, "spread_pct": None, "change_rp": -25400, "change_pct": -1.1},
        },
        "history": [],
    }


def enrich_brand(name, prev, new_jual, new_buyback):
    old_jual = prev.get("jual")
    if new_jual is not None and new_buyback is not None:
        spread = int(new_jual - new_buyback)
        spread_pct = round((spread / new_jual) * 100, 1) if new_jual else 0.0
    else:
        spread = None
        spread_pct = None
    if new_jual is not None and old_jual is not None:
        change_rp = int(new_jual - old_jual)
        change_pct = round((change_rp / old_jual) * 100, 1) if old_jual else 0.0
    else:
        change_rp = 0
        change_pct = 0.0
    return {
        "name": name,
        "jual": int(new_jual) if new_jual is not None else None,
        "buyback": int(new_buyback) if new_buyback is not None else None,
        "spread": spread,
        "spread_pct": spread_pct,
        "change_rp": change_rp,
        "change_pct": change_pct,
    }


def main():
    now_wib = datetime.now(WIB)
    today_str = now_wib.strftime("%Y-%m-%d")
    db = load_existing()
    latest_prev = db.get("latest", {})

    fetched = fetch_from_logammulia_api()
    overrides = read_manual_overrides()

    names = {"antam": "Antam", "galeri24": "Galeri24", "ubs": "UBS"}
    updated_brands = []
    new_latest = {}

    for key, label in names.items():
        prev = latest_prev.get(key, {"jual": None, "buyback": None})
        jual = prev.get("jual")
        buyback = prev.get("buyback")

        if key in fetched:
            if fetched[key].get("jual") is not None:
                jual = fetched[key]["jual"]
            if fetched[key].get("buyback") is not None:
                buyback = fetched[key]["buyback"]
            updated_brands.append(f"{label}(auto)")

        if key in overrides:
            if overrides[key].get("jual") is not None:
                jual = overrides[key]["jual"]
            if overrides[key].get("buyback") is not None:
                buyback = overrides[key]["buyback"]
            updated_brands.append(f"{label}(manual)")

        new_latest[key] = enrich_brand(label, prev, jual, buyback)

    if not updated_brands:
        print("[PERINGATAN] Tidak ada pembaruan otomatis maupun manual hari ini. Data lama dipertahankan.")
        sys.exit(0)

    db["updated_at"] = now_wib.isoformat(timespec="seconds")
    db["date"] = today_str
    db["source"] = ", ".join(updated_brands)
    db["latest"] = new_latest

    history = [h for h in db.get("history", []) if h.get("date") != today_str]
    history.append({
        "date": today_str,
        "antam_jual": new_latest["antam"]["jual"],
        "antam_buyback": new_latest["antam"]["buyback"],
        "galeri24_jual": new_latest["galeri24"]["jual"],
        "galeri24_buyback": new_latest["galeri24"]["buyback"],
        "ubs_jual": new_latest["ubs"]["jual"],
        "ubs_buyback": new_latest["ubs"]["buyback"],
    })
    history.sort(key=lambda x: x["date"])
    db["history"] = history[-365:]

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

    print(f"[SUKSES] {today_str} diperbarui: {db['source']}")


if __name__ == "__main__":
    main()
