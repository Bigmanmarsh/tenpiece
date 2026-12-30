"""Today's exchange rates, free and without a key. One source is used and a second one checks it.
When they disagree, or are too old, there is no rate: better to ask the person than to guess."""
import accounts
import json, os, re, threading, time, urllib.request
from datetime import date, datetime
from pathlib import Path
MAIN = ["https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json", "https://latest.currency-api.pages.dev/v1/currencies/usd.json"]
CHECK = "https://open.er-api.com/v6/latest/USD"
FRESH, OLDEST, APART = 6 * 3600, 4, .05   # look again after 6 hours; never use a rate over 4 days old; 5% apart is too far
lock, tried = threading.Lock(), [0]
where = lambda: Path(accounts.setting("DATA") or Path(__file__).resolve().parent.parent / "data") / "rates.json"

def load(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "savings-planner/1.0"}), timeout=8) as r: return json.loads(r.read(2_000_000))
def read():
    try: return json.loads(where().read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
def look():
    """Fetch both tables and keep them. Each says how many units one US dollar buys."""
    new = {"at": time.time()}
    for url in MAIN:
        try: d = load(url); new["main"], new["day"] = {k.upper(): v for k, v in d["usd"].items() if isinstance(v, (int, float)) and v > 0}, d["date"]; break
        except (OSError, ValueError, KeyError, AttributeError): pass
    try: d = load(CHECK); new["check"] = {**{"USDT": 1, "USDC": 1}, **d["rates"]}; new.setdefault("day", datetime.fromtimestamp(d["time_last_update_unix"]).date().isoformat())
    except (OSError, ValueError, KeyError, TypeError): pass
    if "main" in new or "check" in new: where().parent.mkdir(parents=True, exist_ok=True); tmp = where().with_suffix(".new"); tmp.write_text(json.dumps(new), encoding="utf-8"); os.replace(tmp, where())

COINS, prices = dict(ETH="ethereum", BTC="bitcoin", SOL="solana", BNB="binancecoin", POL="polygon-ecosystem-token", TRX="tron"), {}
def live(coin):
    """What one costs in dollars right now, kept for five minutes."""
    if time.time() - prices.get("at", 0) > 300 and os.environ.get("RATES") != "off":
        prices["at"] = time.time()
        try: d = load("https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids=" + ",".join(COINS.values())); prices.update({k: d[v]["usd"] for k, v in COINS.items() if d.get(v, {}).get("usd")}, good=time.time())
        except (OSError, ValueError, AttributeError): pass
    return prices.get(coin) if time.time() - prices.get("good", 0) < 3600 else None

def rate(a, b, today=None):
    """How many b one a buys: dict(rate, day), or None when we can't be sure."""
    if not all(re.fullmatch("[A-Z]{3,4}", x or "") for x in (a, b)): return None
    if a == b: return dict(rate=1, day=None)
    with lock:
        d = read()
        if time.time() - d.get("at", 0) > FRESH and time.time() - tried[0] > 60 and os.environ.get("RATES") != "off": tried[0] = time.time(); look(); d = read()
    if not d or (today or date.today()).toordinal() - date.fromisoformat(d["day"]).toordinal() > OLDEST: return None
    got = [t[b] / t[a] for t in (d.get("main"), d.get("check")) if t and t.get(a) and t.get(b)]
    if a in COINS:   # prices move all day, so ask for the newest one and only use yesterday's to check it
        usd = live(a); d1 = got and d["main"].get("USD", 1) / d["main"][a]; r = usd and rate("USD", b, today)
        if r and (not d1 or abs(usd / d1 - 1) < .25): return dict(rate=usd * r["rate"], day=date.today().isoformat())
        return dict(rate=got[0], day=d["day"]) if got and not usd and date.today().toordinal() - date.fromisoformat(d["day"]).toordinal() <= 1 else None
    if not got or len(got) == 2 and abs(got[0] / got[1] - 1) > APART: return None
    return dict(rate=got[0], day=d["day"])

def swap(amount, r):
    """Hundredths of the new currency, tidy: whole units once it is 100 or more."""
    v = amount * r["rate"]; return round(v) * 100 if v >= 100 else round(v * 100)
