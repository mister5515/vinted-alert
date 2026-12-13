"""
Controllo Vinted (una passata) -> notifiche Telegram.
Pensato per girare ogni 5 minuti su GitHub Actions.
"""
import json
import os
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

DOMINI = ("www.vinted.it", "www.vinted.com")

# ====== LE TUE RICERCHE ======
RICERCHE = [
    {"nome": "Lotto minifigure LEGO", "testo": "lotto minifigure lego", "min": 40, "max": 70},
    {"nome": "LEGO", "testo": "lego", "min": 40, "max": 70},
]
# =============================

SEEN_FILE = "visti.json"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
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
    resp = requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        data={"chat_id": TELEGRAM_CHAT_ID, "text": testo},
        timeout=15,
    )
    resp.raise_for_status()


def create_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    retry = Retry(
        total=2,
        connect=2,
        read=2,
        status=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        backoff_factor=1,
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def get_items(s, params):
    ultimo_errore = None
    for dominio in DOMINI:
        base = f"https://{dominio}"
        s.headers.update({
            "Referer": f"{base}/",
            "Origin": base,
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        })

        try:
            s.get(base, timeout=15)
            resp = s.get(f"{base}/api/v2/catalog/items", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict):
                return data.get("items", [])
        except Exception as e:
            ultimo_errore = e
            time.sleep(1)

    raise requests.RequestException(str(ultimo_errore))


def main():
    primo_avvio = not os.path.exists(SEEN_FILE)
    visti = set(json.load(open(SEEN_FILE))) if not primo_avvio else set()

    s = create_session()

    errori = 0
    for r in RICERCHE:
        params = {"search_text": r["testo"], "order": "newest_first", "per_page": 30}
        if r.get("min"):
            params["price_from"] = r["min"]
        if r.get("max"):
            params["price_to"] = r["max"]
        try:
            items = get_items(s, params)
        except Exception as e:
            print("Errore ricerca", r["nome"], e)
            errori += 1
            continue
        for it in items:
            key = f"{r['nome']}:{it['id']}"
            if key in visti:
                continue
            visti.add(key)
            if not primo_avvio:
                telegram(it, r["nome"])
                print("Notificato:", it.get("title"))

    json.dump(sorted(visti)[-5000:], open(SEEN_FILE, "w"))
    if errori == len(RICERCHE):
        print("::warning::Tutte le ricerche Vinted sono fallite; lo stato resta salvato.")


if __name__ == "__main__":
    main()
