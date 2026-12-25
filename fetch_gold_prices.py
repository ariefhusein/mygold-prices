"""
MyGold — Robot Update Harga Emas Harian (Gratis & Otomatis)
Mengambil harga jual & buyback 1 gram dari:
- Galeri24 : https://galeri24.co.id/harga-emas
- UBS      : https://ubslifestyle.com/harga-buyback-hari-ini/
- Antam    : https://www.hargaemas.com/ (mencatat harga resmi logammulia.com, yang
             menolak dibaca robot). Harga Antam di Galeri 24 hanya jadi pembanding.

Aturan:
- Tanggal harga memakai tanggal yang tertulis di halaman, bukan tanggal robot berjalan.
- Merek yang tidak didapat TIDAK dicatat sebagai harga hari itu.
- Bila tidak ada satu pun harga yang didapat, robot berhenti dengan tanda gagal (merah)
  supaya GitHub mengirim email pemberitahuan.
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

WIB = timezone(timedelta(hours=7))
DATA_FILE = "prices.json"
GALERI24_URL = "https://galeri24.co.id/harga-emas"
ANTAM_URL = "https://www.hargaemas.com/"
UBS_URL = "https://ubslifestyle.com/harga-buyback-hari-ini/"
MIN_VALID_PRICE = 1_000_000
MAX_VALID_PRICE = 10_000_000
MAX_CHANGE = 0.10  # harga yang melompat lebih dari ini ditahan; isi tangan bila memang benar
# Harga Antam ditolak bila selisihnya dari pembanding lebih dari ini
MAX_ANTAM_GAP = 0.05

NAMES = {"antam": "Antam", "galeri24": "Galeri24", "ubs": "UBS"}
# kunci di prices.json -> id bagian di halaman Galeri 24
GALERI24_SECTIONS = {"antam_pembanding": "ANTAM", "galeri24": "GALERI 24"}
MONTHS = {
    name: i + 1
    for i, name in enumerate(
        ["januari", "februari", "maret", "april", "mei", "juni", "juli",
         "agustus", "september", "oktober", "november", "desember"]
    )
}
MONTHS.update({"january": 1, "february": 2, "march": 3, "may": 5, "june": 6,
               "july": 7, "august": 8, "october": 10, "december": 12})
MONTHS.update({name[:3]: n for name, n in list(MONTHS.items())})


def parse_rp(text):
    digits = re.sub(r"[^0-9]", "", str(text or ""))
    n = int(digits) if digits else 0
    return n if MIN_VALID_PRICE <= n <= MAX_VALID_PRICE else None


def text_cells(html):
    return [" ".join(c.split()) for c in re.findall(r">([^<>]+)<", html) if c.strip()]


def find_date(text):
    for day, month, year in re.findall(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text):
        if month.lower() in MONTHS:
            return f"{year}-{MONTHS[month.lower()]:02d}-{int(day):02d}"
    return None


def one_gram(cells, label):
    """Baris 1 gram: [label, harga jual, harga buyback], beserta tanggalnya."""
    date = find_date(" ".join(cells))
    for i, cell in enumerate(cells[:-2]):
        if cell.lower() == label and cells[i + 1].startswith("Rp"):
            jual, buyback = parse_rp(cells[i + 1]), parse_rp(cells[i + 2])
            if date and jual and buyback and buyback <= jual:
                return {"jual": jual, "buyback": buyback, "date": date}
            return None
    return None


def parse_galeri24(html):
    parts = re.split(r'<div id="([^"]+)">', html)
    sections = dict(zip(parts[1::2], parts[2::2]))
    found = {k: one_gram(text_cells(sections.get(sid, "")), "1") for k, sid in GALERI24_SECTIONS.items()}
    return {k: v for k, v in found.items() if v}


def parse_antam(html):
    """Kotak 'Emas Antam': tanggal, JUAL, BUYBACK, lalu harga dan perubahannya."""
    m = re.search(
        r"Emas Antam (\d{1,2} [A-Za-z]+ \d{4}) [\d:.]+ JUAL BUYBACK ([\d.]+) [+-]?[\d.]+ ([\d.]+) ",
        " ".join(text_cells(html)),
    )
    if not m:
        return {}
    date, jual, buyback = find_date(m[1]), parse_rp(m[2]), parse_rp(m[3])
    if not (date and jual and buyback and buyback <= jual):
        return {}
    return {"antam": {"jual": jual, "buyback": buyback, "date": date}}


def check_antam(result):
    """Buang harga Antam yang terlalu jauh dari pembanding, lalu buang pembandingnya."""
    reference = result.pop("antam_pembanding", None)
    antam = result.get("antam")
    if antam and reference and any(
        abs(antam[f] / reference[f] - 1) > MAX_ANTAM_GAP for f in ("jual", "buyback")
    ):
        print(f"[PERINGATAN] Harga Antam {antam} terlalu jauh dari pembanding {reference}, tidak dipakai.")
        del result["antam"]
    return result


def parse_ubs(html):
    _, _, table = html.partition("Harga BuyBack UBS Gold Bar</h1>")
    price = one_gram(text_cells(table), "1 gram")
    return {"ubs": price} if price else {}


def fetch_prices():
    result = {}
    for url, parse in ((GALERI24_URL, parse_galeri24), (ANTAM_URL, parse_antam), (UBS_URL, parse_ubs)):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; harga-emas-harian/1.0)"})
            with urlopen(req, timeout=30) as resp:
                result.update(parse(resp.read().decode("utf-8", errors="ignore")))
        except Exception as exc:
            print(f"[PERINGATAN] {url} gagal dibuka: {exc}")
    return check_antam(result)


def read_manual_overrides(today):
    """Harga yang diisi tangan lewat tombol Run workflow."""
    result = {}
    for key in NAMES:
        jual = parse_rp(os.getenv(f"MANUAL_{key.upper()}_JUAL", ""))
        buyback = parse_rp(os.getenv(f"MANUAL_{key.upper()}_BUYBACK", ""))
        if jual or buyback:
            result[key] = {k: v for k, v in (("jual", jual), ("buyback", buyback)) if v}
            result[key]["date"] = today
            result[key]["manual"] = True
    return result


def is_plausible(key, new, old):
    """Tahan harga yang tanggalnya mundur atau berubah lebih dari 10% dari harga terakhir."""
    if new.get("manual"):
        return True
    if old.get("date") and new["date"] < old["date"]:
        print(f"::warning::Harga {NAMES[key]} ditahan: tanggal {new['date']} lebih lama dari {old['date']}.")
        return False
    for field in ("jual", "buyback"):
        if new.get(field) and old.get(field) and abs(new[field] / old[field] - 1) > MAX_CHANGE:
            print(f"::error::Harga {NAMES[key]} ditahan: {field} {old[field]} menjadi {new[field]}.")
            return False
    return True


def update(db, fetched):
    """Gabungkan harga baru ke isi prices.json."""
    latest = db.setdefault("latest", {})
    fetched = {k: v for k, v in fetched.items() if is_plausible(k, v, latest.get(k, {}))}
    if not fetched:
        print("[GAGAL] Semua harga ditahan. prices.json tidak diubah.")
        sys.exit(1)
    history = {h["date"]: h for h in db.get("history", [])}
    for key, new in fetched.items():
        day = history.setdefault(new["date"], {"date": new["date"]})
        for field in ("jual", "buyback"):
            if new.get(field):
                day[f"{key}_{field}"] = new[field]
        entry = {**latest.get(key, {}), **new, "name": NAMES[key]}
        entry.pop("manual", None)
        previous = next(
            (history[d][f"{key}_jual"] for d in sorted(history, reverse=True)
             if d < new["date"] and history[d].get(f"{key}_jual")),
            None,
        )
        change = entry["jual"] - previous if previous and entry.get("jual") else None
        entry["change_rp"] = change
        entry["change_pct"] = round(change / previous * 100, 1) if change is not None else None
        entry.pop("spread", None)
        entry.pop("spread_pct", None)
        latest[key] = entry
    db["date"] = max(entry["date"] for entry in latest.values() if entry.get("date"))
    db["history"] = [history[d] for d in sorted(history)][-365:]
    return db


def main():
    now = datetime.now(WIB)
    fetched = fetch_prices()
    for key, manual in read_manual_overrides(now.strftime("%Y-%m-%d")).items():
        fetched[key] = {**fetched.get(key, {}), **manual}

    if not fetched:
        print("[GAGAL] Tidak ada harga yang didapat. prices.json tidak diubah.")
        sys.exit(1)
    for key in NAMES:
        if key not in fetched:
            print(f"[PERINGATAN] Harga {NAMES[key]} tidak ditemukan, harga lama dipertahankan.")

    with open(DATA_FILE, encoding="utf-8") as f:
        db = json.load(f)
    db = update(db, fetched)
    db["updated_at"] = now.isoformat(timespec="seconds")
    # File ini terbuka untuk umum: jangan tulis sumber harga di dalamnya
    for key in ("source", "source_label", "note"):
        db.pop(key, None)
    for day in db["history"]:
        day.pop("source", None)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    print(f"[SUKSES] Harga {db['date']}: " + ", ".join(fetched))
    if len(fetched) < len(NAMES):
        # Data yang didapat tetap disimpan. Di aplikasi, merek yang gagal menampilkan tanggal harganya sendiri.
        missing = ", ".join(NAMES[k] for k in NAMES if k not in fetched)
        print(f"::warning::Harga {missing} tidak diperbarui hari ini.")


if __name__ == "__main__":
    main()
