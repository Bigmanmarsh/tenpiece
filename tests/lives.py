"""The other you, and every number said on the phone. python tests/lives.py"""
import http.client, json, os, random, re, subprocess, sys, tempfile, time
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; D = tempfile.mkdtemp(); os.environ.update(DATA=D, RATES="off", SPRITES="off", TELEGRAM_BOT_TOKEN="", WORKOS_API_KEY="", ROAD_KEY=""); sys.path.insert(0, str(ROOT / "engine"))
import agent, calls, lives, planner, words
from words import show
n, bad = [0], []
def ok(what, good, seen=""): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", str(seen)[:400]))
G = dict(what="a red car", price=450000000, by="2027-12-01", have=60000000, log=[], keep=None, slow=40000000, good=120000000, must=25000000, code="NGN", pic=None)
def talk(g, st=None, q=None, tap=None): t = agent.WebTalk(g, st or {}, "UTC"); t.tap(tap) if tap else t.hear(q); return t
T = agent.WebTalk(G, {}, "UTC").today

# ---- Every date, amount and number of days that is spoken, worked out again from planner.py alone
DATE = re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})\b"); DAYS = re.compile(r"\b([\d,]+) days?\b"); PCT = re.compile(r"\b(\d+)%")
def said(c):
    t = " ".join(l["t"] for l in c["lines"]); found = {("date", m[0]) for m in DATE.finditer(t)} | {("days", int(m[1].replace(",", ""))) for m in DAYS.finditer(t)} | {("pct", int(m[1])) for m in PCT.finditer(t)}
    rest = DATE.sub(" ", t); return found | {("money", round(v * 100)) for v, cur in words.amounts(rest) if cur}
shown = lambda c, code: ("money", round(words.amounts(show(c, code))[0][0] * 100)) if c else None
rng = random.Random(4); wrong, count, numbers, kinds = [], 0, 0, {}
t0 = time.time()
while count < 1500 and time.time() - t0 < (25 if len(kinds) == 4 and min(kinds.values()) > 50 else 75):  # a slow computer gets longer
    code = rng.choice(["NGN", "USD", "GBP", "EUR", "USDT", "KES"]); unit = 10 ** rng.randint(4, 7); slow = rng.randint(1, 60) * unit; good = slow + rng.randint(0, 90) * unit; price = rng.randint(20, 900) * unit; have = rng.choice([0, rng.randint(0, 60) * unit]); by = T + timedelta(days=rng.randint(40, 1100))
    g = dict(what=rng.choice(["a car", "a laptop", "a wedding", "a drum kit", "my school fees"]), price=price, by=by.isoformat(), have=min(have, price - 1), log=[], keep=rng.choice([None, None, rng.randint(5, 70) / 100]), slow=slow, good=good, must=rng.randint(0, 50) * unit, code=code, pic=None)
    cost = rng.randint(1, 80) * unit // 2; what = rng.choice(["phone", "shoes", "medicine", ""]); share = min(1, g["must"] / ((slow + good) / 2)); by2 = max(by, T + timedelta(days=30))
    p = planner.make(slow, good, g["must"], price, g["have"], by2, T, g["keep"]); q = planner.make(slow, good, g["must"], price, g["have"] - cost, by2, T, p["keep"])
    near = lambda c: calls.B.near(c); gap = lambda a, b: abs((date.fromisoformat(b) - date.fromisoformat(a)).days) if a and b else None; D8 = lambda d: ("date", f"{date.fromisoformat(d).day} {date.fromisoformat(d):%B %Y}") if d else None
    first, both = calls.first(g, T), calls.choice(g, what, cost, T, "aaaaaaaa")
    may1 = {D8(p["date"]), ("days", gap(g["by"], p["date"])), ("pct", round(p["keep"] * 100)), shown(near(slow * p["keep"]), code), shown(near(good * p["keep"]), code)}
    may2 = {D8(p["date"]), D8(q["date"]), D8(g["by"]), ("days", gap(p["date"], q["date"])), shown(near(p["month"] * p["free"]), code), ("money", 0), shown(g["have"], code)}
    land = rng.randint(1, 90) * unit // 3; s = planner.split(land, p); pay = calls.payday(g, land, T); may3 = {D8(p["date"])} | {shown(x, code) for x in (land, s["car"], s["must"], s["free"])}
    life = lives.start(g, what, cost, "with", T, p["keep"]); got = [rng.randint(1, 90) * unit for _ in range(rng.randint(0, 4))]; mine = [round(x * rng.choice([0, p["keep"]])) for x in got]; h = {**g, "log": [dict(t=T.isoformat(), amount=a, car=c) for a, c in zip(got, mine)]}; own = g["have"] - cost; put = 0
    for x in got: c = min(max(0, price - own), round(x * p["keep"])); own += c; put += c
    me = planner.make(slow, good, g["must"], price, g["have"] + sum(mine), by2, T, g["keep"]); them = planner.make(slow, good, g["must"], price, own, by2, T, round(p["keep"], 4)); a, b = (T.isoformat() if not x["need"] else x["date"] for x in (me, them))
    ring = calls.other(h, life, T); may4 = {D8(T.isoformat()), D8(b), ("days", gap(a, b)), shown(put, code), shown(sum(mine), code), ("money", 0)}
    for name, c, may in (("first", first, may1), ("choice", both, may2), ("payday", pay, may3), ("other", ring, may4)):
        if not c: continue
        count += 1; kinds[name] = kinds.get(name, 0) + 1; s = said(c); numbers += len(s)
        if s - may: wrong.append((name, s - may, may, [l["t"] for l in c["lines"]]))
ok(f"all {numbers:,} numbers said in {count:,} calls match the planner", not wrong, wrong[:1]); ok("every kind of call was tried", len(kinds) == 4 and min(kinds.values()) > 50, kinds); print(f"  {count:,} calls, {numbers:,} numbers, {len(wrong)} wrong", kinds)

# ---- Choosing, and living on
t = talk(G, q="Can I buy a phone for 450k?"); c = t.out[-1]["call"]; k = t.state["choice"]["id"]; ok("two of you ring", len(c["who"]) == 2 and c["who"][1]["tag"] == "bought the phone"); ok("your choice is a button", [b["t"] for r in t.out[-1]["buttons"] for b in r] == ["I'll leave it", "I'm taking ₦450,000 from my savings"])
left = talk(t.plan, t.state, tap="pick:no:" + k); ok("leaving it: the buyer lives on", left.plan["log"] == [] and left.plan["lives"][0]["side"] == "with" and left.plan["lives"][0]["have"] == 15000000, left.plan["lives"]); took = talk(t.plan, t.state, tap="pick:yes:" + k); ok("buying it: the one who left it lives on", agent.saved(took.plan) == 15000000 and took.plan["lives"][0]["side"] == "without" and took.plan["lives"][0]["have"] == 60000000, took.plan)
ok("only once", "already answered" in talk(left.plan, left.state, tap="pick:no:" + k).out[-1]["text"]); ok("a made-up choice", "already answered" in talk(G, {}, tap="pick:yes:deadbeef").out[-1]["text"])
un = talk(took.plan, took.state, q="undo"); ok("undoing the buy brings you back together", un.plan["log"] == [] and un.plan["lives"] == [], un.plan)
g, st = left.plan, left.state
for a in ("900k", "800k"): z = talk(g, st, q="I got " + a); z = talk(z.plan, z.state, tap="skip:" + z.state["wait"][-1]["id"]); g, st = z.plan, z.state
d = lives.visit(g, g["lives"], T)[0]; ok("the same payments reach them", d["count"] == 2 and d["put"] == sum(round(x * g["lives"][0]["keep"]) for x in (90000000, 80000000)), d); card = calls.card(g, g["lives"][0], d, T); ok("skip paydays and they overtake you", card["ahead"] > 0 and "ahead of you" in card["text"], card); ok("and they say so", any("never skip a payday" in l["t"] for l in calls.other(g, g["lives"][0], T)["lines"]))
u = talk(g, st, q="undo"); ok("undo a payment, and it leaves their life too", lives.visit(u.plan, u.plan["lives"], T)[0]["count"] == 1); z = talk(left.plan, left.state, q="I got 300k"); ok("a payment you haven't answered yet has already reached them", lives.visit(z.plan, z.plan["lives"], T, z.state["wait"])[0]["count"] == 1); y = talk(z.plan, z.state, tap="did:" + z.state["wait"][0]["id"]); ok("and is not counted twice", lives.visit(y.plan, y.plan["lives"], T, y.state["wait"])[0]["count"] == 1); ok("the chat mentions them", "already moved theirs" in z.out[-1]["text"])
g, st = G, {}
for i in range(5): z = talk(g, st, q=f"Can I buy thing{i} for 20k?"); z = talk(z.plan, z.state, tap="pick:no:" + z.state["choice"]["id"]); g, st = z.plan, z.state
ok("three others at most", [l["what"] for l in g["lives"]] == ["thing2", "thing3", "thing4"], g["lives"]); ok("one can be let go", len(talk(g, st, tap="bye:" + g["lives"][0]["id"]).plan["lives"]) == 2)
z = talk(G, q="Can I buy my mum's medicine for 200k?"); ok("nobody is pushed to skip medicine", "need it, get it" in " ".join(l["t"] for l in z.out[-1]["call"]["lines"]) and z.out[-1]["call"]["ask"][0][0]["t"].startswith("I'm taking"), z.out[-1]["call"]); z = talk(G, q="Can I buy shoes for 45k?"); ok("free money is offered when it fits", any("free money" in b["t"] for r in z.out[-1]["buttons"] for b in r))
z = talk(G, q="Can I buy a new phone?"); z = talk(z.plan, z.state, q="450k"); ok("the price can come later", z.out[-1]["call"]["what"] == "new phone", z.out[-1]); ok("nothing rings when it is all saved", "call" not in talk({**G, "have": 450000000}, q="can i buy shoes for 45k").out[-1])
for name, v in (("not a list", {}), ("a script in the name", [dict(g["lives"][0], id="<img>")]), ("a strange share", [dict(g["lives"][0], keep=5)]), ("a missing date", [dict(g["lives"][0], t="soon")]), ("free money", [dict(g["lives"][0], cost=-5)])):
    try: lives.tidy(v, 0); ok("refused: " + name, False)
    except (ValueError, KeyError, TypeError): ok("refused: " + name, True)
ok("names are cleaned", lives.tidy([dict(g["lives"][0], what="<b>phone</b>")], 0)[0]["what"] == "b phone b")

# ---- Each road on a computer of its own
P1, P2 = 8171, 8172; env = lambda p, name: {**os.environ, "DATA": tempfile.mkdtemp(), "PORT": str(p), "SITE": f"http://localhost:{p}", "ROAD_KEY": "k" * 40, "SPRITE_NAME": name}; run = [subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env(p, name), stdout=subprocess.DEVNULL) for p, name in ((P1, "road-with"), (P2, "road-without"))]
try:
    for p in (P1, P2):
        for _ in range(80):
            try: c = http.client.HTTPConnection("127.0.0.1", p, timeout=3); c.request("GET", "/api/health"); c.getresponse().read(); break
            except OSError: time.sleep(.1)
    here = lives.visit(left.plan, left.plan["lives"], T)[0]; os.environ.update(ROAD_KEY="k" * 40, ROAD_WITH=f"http://127.0.0.1:{P1}", ROAD_WITHOUT=f"http://127.0.0.1:{P2}"); far = lives.visit(left.plan, left.plan["lives"], T)[0]; ok("the other life answers from its own computer", far["home"] == "road-with" and {**far, "home": ""} == here, far)
    both = calls.choice(G, "phone", 45000000, T, "aaaaaaaa"); ok("two computers on one call", [w["home"] for w in both["who"]] == ["road-without", "road-with"], both["who"])
    def raw(mark): c = http.client.HTTPConnection("127.0.0.1", P1, timeout=5); c.request("POST", "/api/live", b"{}", {"X-Road": mark}); r = c.getresponse(); r.read(); return r.status
    ok("strangers can't ask it", raw("") == 403 and raw("0" * 64) == 403); os.environ["ROAD_KEY"] = "wrong"; ok("nor with the wrong key: it is worked out here instead", lives.visit(left.plan, left.plan["lives"], T)[0] == here)
finally: [p.terminate() for p in run]
os.environ["ROAD_KEY"] = "k" * 40; ok("and if that computer is gone, the call still works", lives.visit(left.plan, left.plan["lives"], T)[0] == here)
print(f"{n[0] - len(bad)} of {n[0]} passed"); sys.exit(bool(bad))
