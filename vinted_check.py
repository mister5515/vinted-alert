"""
Controllo Vinted (una passata) -> notifiche Telegram.
Pensato per girare ogni 5 minuti su GitHub Actions.
"""
import json
import os
import sys

import requests

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

DOMINIO = "www.vinted.it"

# ====== LE TUE RICERCHE ======
RICERCHE = [
    {"nome": "Lotto minifigure LEGO", "testo": "lotto minifigure lego", "min": 40, "max": 70},
    {"nome": "LEGO", "testo": "lego", "min": 40, "max": 70},
]
# =============================

SEEN_FILE = "visti.json"
BASE = f"https://{DOMINIO}"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "it-IT,it;q=0.9",
}


def prezzo(item):
    p = item.get("price")
    if isinstance(p, dict):
        return f"{p.get('amount')} {p.get('currency_code', '€')}"
    return f"{p} €"


def telegram(item, nome):
    testo = (
        f"🆕 {nome}\n{item.get('title')}\n"
        f"💶 {prezzo(item)} | 📏 {item.get('size_title', '-')}\n"
        f"{item.get('url')}"
    )
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        data={"chat_id": TELEGRAM_CHAT_ID, "text": testo},
        timeout=15,
    )


def main():
    primo_avvio = not os.path.exists(SEEN_FILE)
    visti = set(json.load(open(SEEN_FILE))) if not primo_avvio else set()

    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(BASE, timeout=15)

    errori = 0
    for r in RICERCHE:
        params = {"search_text": r["testo"], "order": "newest_first", "per_page": 30}
        if r.get("min"):
            params["price_from"] = r["min"]
        if r.get("max"):
            params["price_to"] = r["max"]
        try:
            resp = s.get(f"{BASE}/api/v2/catalog/items", params=params, timeout=15)
            resp.raise_for_status()
        except Exception as e:
            print("Errore ricerca", r["nome"], e)
            errori += 1
            continue
        for it in resp.json().get("items", []):
            key = f"{r['nome']}:{it['id']}"
            if key in visti:
                continue
            visti.add(key)
            if not primo_avvio:
                telegram(it, r["nome"])
                print("Notificato:", it.get("title"))

    json.dump(sorted(visti)[-5000:], open(SEEN_FILE, "w"))
    if errori == len(RICERCHE):
        sys.exit(1)


if __name__ == "__main__":
    main()
