"""The other you. When someone faces a choice, two lives go on from that day: the one who bought the thing and the one who left it.
You live one of them. The other keeps living beside you: the same payments reach it, and it follows its own plan every time,
so if you skip a few paydays, the you who bought the phone can overtake you.
On Fly.io each road has a Sprite of its own (ROAD_WITH and ROAD_WITHOUT). Without them, both live here."""
import hmac, json, re, threading, time, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import accounts, planner, words
from accounts import setting
SIDES, MOST = ("with", "without"), 3   # with: bought it, without: left it. At most three others at a time
saved = lambda g: g["have"] + sum(x["car"] for x in g["log"])

# ---- What it is they want to buy
SERIOUS = re.compile(r"\b(medicines?|drugs|medication|hospital|clinic|doctor|dentist|surgery|treatment|glasses|insulin|inhaler|school fees|tuition|exam fees?|rent|food|groceries|baby|nappies|diapers|funeral|bail|electricity|generator repair|repairs?|visa fee)\b", re.I)
def thing(text):
    """'Can I buy a new phone for 450k?' gives 'new phone'. Empty when they only said a price."""
    t = re.sub(r"[?!.\"\u201c\u201d]+\s*$", "", text.strip()); t = re.sub(r"\s+", " ", t)
    if m := re.search(r"\bspend\b.*?\bon\b\s+(.+)", t, re.I): t = m[1]
    elif m := re.search(r"\b(?:buy(?:ing)?|get(?:ting)?|afford|order(?:ing)?|pay(?:ing)? for|go(?:ing)? for|purchase)\b\s+(.+)", t, re.I): t = m[1]
    else: return ""
    t = re.sub(r"\s+(for|at|costing|worth|that(?:'s| is| costs?)|which(?:'s| is| costs?)|it(?:'s| costs?))\s+[^a-z]{0,4}\S*\d.*$", "", t, flags=re.I)
    sure = [m for m in words.MONEY.finditer(t) if m["sign"] or m["times"] or m["before"] or m["after"] or len(re.sub(r"\D", "", m["num"])) > 3]
    for m in reversed(sure): t = t[:m.start()] + " " + t[m.end():]
    t = re.sub(r"\b(please|today|tomorrow|now|this (week|month)|right now|from my savings|with my savings|instead)\b", " ", t, flags=re.I)
    t = words.clean(t, 200); t = re.sub(r"^(?:(?:a|an|the|some|this|that|these|those|my|one|myself|me|of|for)\s+)+", "", t, flags=re.I); t = re.sub(r"\s+(for|at|of|on|and)$", "", t, flags=re.I)
    return "" if t.lower() in ("it", "this", "that", "one", "something", "them", "for", "a", "") else t[:32].strip()
named = lambda w: f"the {w}" if w else "it"
title = lambda l: f"The you who {'bought' if l['side'] == 'with' else 'left'} {named(l['what'])}"

# ---- Living on
def start(g, what, cost, side, today, share, before=None):
    """A life that goes the other way from today. before is what was put aside at the moment of choosing."""
    before = saved(g) if before is None else before
    return dict(id=uuid.uuid4().hex[:8], what=what, cost=cost, side=side, t=today.isoformat(), n=len(g["log"]), have=before - (cost if side == "with" else 0), keep=round(share, 4))
def paydays(g, life, wait=()):
    """Every payment that reached this person since the choice, answered or not. It reaches the other life too."""
    n = min(life["n"], len(g["log"])); out = [dict(t=x["t"], amount=x["amount"]) for x in g["log"][n:] if x["amount"] > 0]
    for w in wait:
        if any(x["amount"] == w["amount"] for x in g["log"][int(w.get("n", 0)):]): continue   # already answered
        if (d := w.get("on") or date.fromtimestamp(w["at"]).isoformat()) >= life["t"]: out.append(dict(t=d, amount=w["amount"]))
    return out
def live(g, life, pays, today):
    """Its whole life so far, worked out from what it owned on the day of the choice and the payments since."""
    share = min(1, g["must"] / max(1, (g["slow"] + g["good"]) / 2)); log = []; own = life["have"]
    for x in pays:
        s = planner.split(x["amount"], dict(need=max(0, g["price"] - own), keep=life["keep"], must=share)); own += s["car"]; log.append(dict(t=x["t"], amount=x["amount"], car=s["car"]))
    by = max(date.fromisoformat(g["by"]), today + timedelta(days=30)); p = planner.make(g["slow"], g["good"], g["must"], g["price"], own, by, today, life["keep"])
    return dict(id=life["id"], side=life["side"], saved=own, put=sum(x["car"] for x in log), log=log[-12:], count=len(log), date=p["date"], done=not p["need"], home=setting("SPRITE_NAME") or "")
FIELDS = ("price", "by", "slow", "good", "must")
def key(): return setting("ROAD_KEY")
def road(side): return setting("ROAD_" + side.upper()).rstrip("/") if key() else ""
def far(url, g, life, pays, today):
    """Asks the Sprite where this life lives. Only sums travel: no name, no goal, no wallet."""
    body = json.dumps(dict(plan={k: g[k] for k in FIELDS}, life={**life, "what": ""}, pays=pays, today=today.isoformat())).encode()
    q = urllib.request.Request(url + "/api/live", data=body, headers={"Content-Type": "application/json", "User-Agent": "tenpiece/1.0", "X-Road": sign(body)})
    with urllib.request.urlopen(q, timeout=6) as r: d = json.loads(r.read(100_000))
    if d["id"] != life["id"] or not all(isinstance(d[k], int) for k in ("saved", "put", "count")): raise ValueError("not that life")
    return d
_woke = [0]
def wake():
    """The roads sleep when nobody rings. Someone just opened the page, so wake them now and the first call won't have to wait."""
    urls = [u for u in map(road, SIDES) if u]
    if not urls or time.time() - _woke[0] < 20: return
    _woke[0] = time.time()
    def knock(u):
        try: urllib.request.urlopen(urllib.request.Request(u + "/api/health", headers={"User-Agent": "tenpiece/1.0"}), timeout=15).read(2000)
        except (OSError, ValueError): pass
    for u in urls: threading.Thread(target=knock, args=(u,), daemon=True).start()
def count():
    """For a road's own page: how many lives go on here, and how many payments have reached them."""
    with accounts.db() as c:
        try: rows = c.execute("select page from diary").fetchall()
        except accounts.sqlite3.OperationalError: return 0, 0
    return len(rows), sum(json.loads(r[0])["count"] for r in rows)
def sign(body): return hmac.new(key().encode(), body, "sha256").hexdigest()
def answer(raw, mark):
    """This Sprite is somebody's other road: it lives that life, and writes it in its own diary."""
    if not key() or not hmac.compare_digest(sign(raw), str(mark or "")): return None
    b = json.loads(raw); d = live(b["plan"], b["life"], b["pays"], date.fromisoformat(b["today"]))
    if b["life"].get("maybe"): return d   # only a question so far: nobody has gone this way yet
    with accounts.db() as c, c:
        c.execute("create table if not exists diary(life text primary key, seen real not null, page text not null)"); c.execute("insert into diary values(?,?,?) on conflict(life) do update set seen=excluded.seen, page=excluded.page", (d["id"], time.time(), json.dumps(d))); c.execute("delete from diary where seen<?", (time.time() - 400 * 86400,))
    return d
def visit(g, lives, today, wait=()):
    """How each of these lives is doing. They are asked at the same time, and one that can't be reached is worked out here."""
    def one(l):
        pays = paydays(g, l, wait); url = road(l["side"])
        if url:
            try: return far(url, g, l, pays, today)
            except (OSError, ValueError, KeyError, TypeError) as e: print("the other Sprite did not answer:", type(e).__name__, flush=True)
        return live(g, l, pays, today)
    if len(lives) < 2 or not key(): return [one(l) for l in lives]
    with ThreadPoolExecutor(4) as x: return list(x.map(one, lives))
def tidy(v, longest):
    """Lives can come from a browser, so none of it is trusted. Raises ValueError if it isn't one we made."""
    if not isinstance(v, list): raise ValueError("not lives")
    n = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) <= 10**15; out = []
    for l in v[-MOST:]:
        if not (re.fullmatch("[0-9a-f]{8}", l["id"]) and l["side"] in SIDES and isinstance(l["what"], str) and n(l["cost"]) and l["cost"] > 0 and n(l["have"]) and n(l["keep"]) and 0 <= l["keep"] <= 1 and isinstance(l["n"], int) and l["n"] >= 0): raise ValueError("not a life")
        date.fromisoformat(l["t"]); out.append(dict(id=l["id"], what=words.clean(l["what"], 32), cost=round(l["cost"]), side=l["side"], t=l["t"], n=min(l["n"], longest), have=round(l["have"]), keep=l["keep"]))
    return out
