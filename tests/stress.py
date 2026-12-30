"""Random people doing random things, for as long as you like. Nothing may crash, lose money or say nonsense.   python tests/stress.py [seconds] [seed]"""
import collections, json, os, random, re, sys, tempfile, time, traceback
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.environ.update(DATA=folder.name, TELEGRAM_BOT_TOKEN="", ROAD_WITH="", ROAD_WITHOUT="", ROAD_KEY="", RATES="off", SPRITES="off")
import agent, goals, ledger, server
T, SEED = float(sys.argv[1]) if len(sys.argv) > 1 else 45, int(sys.argv[2]) if len(sys.argv) > 2 else 1; r = random.Random(SEED); end = time.time() + T
today = agent.datetime.now(agent.zone("UTC")).date(); ahead = lambda d: (today + timedelta(days=d)).isoformat()
THINGS = ["a car", "a laptop", "a trip to Ghana", "a phone", "my wedding", "a PS5 (slim)", "school fees", "a good bike", "fridge and freezer", "l'été à Paris", "गाड़ी", "سيارة", "🚗", "a house in 2030", "rent", "iPhone 17", "a+b(c", "x"]
AMT = lambda: r.choice(["200k", "1.5m", "45,000", "₦20k", "3 million", "500", "1", "0", "99999999999999999999", "12", "$50", "7k", "two hundred thousand", "0.5", "900b", "10m"])
SAY = ["I got {a} from Ada and spent {a} on food", "I spent {a}", "I spent {a} on {t}", "I spent {a} on {t} yesterday", "bought {t} for {a}", "paid {a} for rent and {a} to my mum", "food {a}, bus {a}", "my mum sent me {a}", "I have {a} left", "I've got {a}", "how much do I have left?", "where did my money go this week?", "how much did I spend on {t}?", "how much did I spend and earn last month", "how long will my money last?", "who pays me most", "call me from the end of the month", "I want {t} for {a} by June", "{t}", "it was for {t}",
    "I got {a}", "I got {a} and {a}", "I got {a} yesterday", "I got {a} and moved {a}", "Can I buy {t} for {a}?", "Can I buy it for {a}?", "I took {a} from my savings", "I saved {a}", "undo", "How am I doing?", "How can I get it sooner?", "How much can I spend?", "What if I save {n}%?", "What if I get {a}?", "What if I make {a} a month?", "What if no money comes for {n} months?",
    "I also want to save for {t} for {a} by June", "I also want to save for {t}", "add another goal", "put {t} first", "remove {t}", "{t} now costs {a}", "the price is now {a}", "my must-pays are now {a}", "a slow month is {a}", "a good month is {a}", "can I get it by December?", "Can I get it by {n} March 2028?", "new date June 2028", "why so much?", "how much came in last month?", "what is my biggest payment", "when do I usually get paid",
    "{a}", "{a} or {a}?", "{t}", "?", "no", "yes", "thanks", "I lost my job", "should I invest {a}?", "how much will I have by August?", "how much do I need to make a month?", "I moved {a}", "it went up to {a}", "what should I do", "next year", "in {n} months", "my rent went up to {a}", "stop", "remind me", "help", "new goal", "how much came in in March", "Did {a} land?", "I got paid", "\u0000<b>{a}</b>", "i gt 200k", "and {a}?", "what about June?"]
def person():
    slow, good = sorted([r.choice([0, 1, 100, 4 * 10**7, 10**9, 10**13]) for _ in "ab"]); good = max(good, 1); price = r.choice([1, 100, 45 * 10**7, 10**9, 10**14]); log = []; d = r.randint(0, 400)
    for _ in range(r.choice([0, 0, 1, 5, 30])): d = max(0, d - r.randint(0, 20)); a = r.randint(0, max(1, good)); log.append(dict(t=ahead(-d), amount=a, car=r.randint(0, a)))
    if r.random() < .4:
        g = ledger.book(r.choice(["NGN", "USD", "KES", "USDT"]), today); g["log"] = [dict(x, car=0) for x in log]; g["out"] = [dict(t=ahead(-r.randint(0, 40)), amount=r.randint(0, max(1, good // 9)), what=r.choice(["", *THINGS]), kind=r.choice([*ledger.NAMES]), id="%08x" % i, b="%08x" % i, at=0) for i in range(r.choice([0, 3, 40]))]; g["base"] = r.choice([0, 0, 1, good, -5]); return g
    return dict(what=r.choice(THINGS), price=price, by=ahead(r.choice([-400, 0, 1, 31, 200, 900, 9000])), have=r.choice([0, 0, price // 3, price, price * 2]), log=log, keep=r.choice([None, None, 0, .01, .5, 1]), slow=slow, good=good, must=r.choice([0, 1, slow, good // 2, good * 3]), code=r.choice(["NGN", "USD", "USDT", "KES"]), pic=None)
pot = lambda g: goals.saved(g) + sum(goals.held(g.get("next") or [], goals.past(g))); bad = collections.OrderedDict(); steps = people = 0
def trouble(k, *more):
    if k not in bad: bad[k] = [0, *more]
    bad[k][0] += 1
while time.time() < end:
    g, s, out, trail = person(), {}, [], []; people += 1; r2 = r.random()
    if not server.good(json.loads(json.dumps(g))): trouble("the made-up person was refused", g); continue
    for _ in range(r.randint(4, 25)):
        if time.time() > end: break
        was, before = json.loads(json.dumps(g)), pot(g); taps = [b["d"] for x in out for q in x["buttons"] for b in q]; line = g.get("next") or []
        if line: taps += ["order:%d" % r.randrange(len(line)), "drop:%d" % r.randrange(len(line)), "next:go"]
        tap = r.choice(taps) if taps and r.random() < .55 else ""; text = "" if tap else re.sub(r"\{(.)\}", lambda m: AMT() if m[1] == "a" else str(r.randint(0, 120)) if m[1] == "n" else r.choice([g["what"], *(n["what"] for n in line), *THINGS]), r.choice(SAY)); trail.append(tap or text)
        if g["log"] and r.random() < .1 and any(x.get("lives") for x in [g]): agent.calls.other(g, r.choice(g["lives"]), today, s.get("wait") or ())
        t = agent.WebTalk(g, s, "UTC"); steps += 1
        try:
            t.tap(tap) if tap else t.hear(text); (t.plan.get("none") or agent.brain.notes(t.plan, today), ledger.notes(t.plan, today), agent.mind.facts(t.plan, t.state, today, text), agent.mind.meanings(t.plan, today)) if t.plan else None
            if t.plan and (m := agent.calls.monthend(t.plan, today)): t.out.append(dict(text="", buttons=[], call=m))
            if t.plan and t.plan.get("none"): agent.due(t, time.time() + r.randint(0, 9) * 86400 / 3)
            elif t.plan: agent.sums(t.plan, today, r.randint(0, 10**9)); [agent.calls.card(t.plan, l, d, today) for l, d in zip(t.plan.get("lives") or [], agent.lives.visit(t.plan, t.plan.get("lives") or [], today))]; agent.calls.first(t.plan, today); agent.due(t, time.time() + r.randint(0, 9) * 86400 / 3)
        except Exception as e: f = traceback.extract_tb(e.__traceback__)[-1]; trouble(f"crash {type(e).__name__} in {Path(f.filename).name}:{f.lineno}", str(e)[:80], trail[-3:], {k: v for k, v in was.items() if k != "log"}); break
        if t.plan is None: break
        g, s, out = json.loads(json.dumps(t.plan)), json.loads(json.dumps(t.state)), t.out; words_ = " ".join(x["text"] + " " + " ".join(l["t"] for l in (x.get("call") or {}).get("lines", [])) + " ".join(b["t"] for q in x["buttons"] for b in q) for x in out)
        if not out and not tap.startswith(("order", "cur")): trouble("said nothing", trail[-2:])
        if re.search(r"\bNone\b|\bnan\b|\binf\b|\{|\}|\bTrue\b|-₦|\bthe the\b|-\d+ day", words_): trouble("nonsense words", trail[-3:], re.search(r".{0,60}(\bNone\b|\bnan\b|\binf\b|\{|\}|\bTrue\b|-₦|\bthe the\b|-\d+ day).{0,40}", words_)[0])
        if g.get("none") and any(x in words_ for x in ("the goal", "aside for the ")): trouble("talks about a goal nobody has", trail[-3:], words_[:200])
        if not server.good(json.loads(json.dumps(g))): trouble("the plan can no longer be opened", trail[-3:], {k: v for k, v in g.items() if k != "log"}); break
        if bool(was.get("none")) != bool(g.get("none")): trouble("a goal came or went by itself", trail[-3:])
        if g.get("none"): continue
        moved = sum(goals.kept(x) for x in g["log"]) - sum(goals.kept(x) for x in was["log"])   # money may only change through the log, unless a finished goal took its price with it
        paid = sum(x["price"] for x in (g.get("got") or [])[len(was.get("got") or []):]) if len(g.get("got") or []) < 12 else None
        if paid is not None and abs(pot(g) + paid - before - moved) > 1 : trouble("money appeared or vanished", trail[-4:], pot(g) + paid - before - moved, g.get("next"))
        if goals.saved(g) < 0 or any(h < 0 for h in goals.held(g.get("next") or [], goals.past(g))): trouble("a goal has less than nothing", trail[-4:])
print(f"seed {SEED}: {people:,} people, {steps:,} messages and taps, {len(bad)} kinds of trouble")
for k, (n, *more) in bad.items(): print(f"FAIL  {k} (x{n})", *(json.dumps(m, ensure_ascii=False)[:420] for m in more), sep="\n        ")
sys.stdout.flush(); os._exit(bool(bad))
