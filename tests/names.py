"""Goals with awkward names, and orders about one goal out of several.   python tests/names.py"""
import json, os, sys, tempfile
from datetime import timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.environ.update(DATA=folder.name, TELEGRAM_BOT_TOKEN="", ROAD_WITH="", ROAD_WITHOUT="", ROAD_KEY="", RATES="off", SPRITES="off")
import agent, brain, goals, opening, planner, server
n = [0, 0]
def ok(what, good, saw=""): n[0] += 1; n[1] += bool(good); print(("ok    " if good else "FAIL  ") + what + ("" if good else f" | saw: {str(saw)[:500]}"))
T = agent.datetime.now(agent.zone("UTC")).date(); ahead = lambda d: (T + timedelta(days=d)).isoformat()
for w in ["a good bike", "a car for my family", "house rent", "a food truck", "a fridge and a freezer", "the best camera", "a PS5 for my 2 kids", "a big generator", "a transport van", "a low table", "गाड़ी", "سيارة", "l'été à Paris", "a strong laptop"]:
    d, miss = opening.read(f"I want {w} for 4.5m by December. I make 400k in a slow month and 1.6m in a good one. Rent and food take 250k.", T); ok(f"“{w}” is a goal, not a kind of month or bill", not miss and (d["price"], d["slow"], d["good"], d["must"]) == (450000000, 40000000, 160000000, 25000000) and d["what"] == w.replace(" and ", " & "), (d, miss))
    d, miss = opening.read(f"I make 400k to 1.6m a month, bills are 250k and I'm saving for {w} for 4.5m", T); ok(f"“{w}”, said last", (d.get("price"), d.get("slow"), d.get("good"), d.get("must")) == (450000000, 40000000, 160000000, 25000000), (d, miss))
G = dict(what="a laptop", price=60000000, by=ahead(500), have=0, log=[], keep=None, slow=40000000, good=120000000, must=25000000, code="NGN", pic=None, next=[dict(what="a car", price=450000000, by=ahead(700), have=60000000)])
def say(m, g=G, s=None): t = agent.WebTalk(json.loads(json.dumps(g)), s or {}, "UTC"); t.hear(m); assert server.good(json.loads(json.dumps(t.plan))), m; return t
t = say("the car now costs 5m"); ok("the car's price is the car's", t.plan["price"] == 60000000 and t.plan["next"][0]["price"] == 500000000, t.plan)
t = say("the laptop price is now 700k"); ok("and the laptop's the laptop's", t.plan["price"] == 70000000 and t.plan["next"][0]["price"] == 450000000, t.plan)
t = say("I want the car by December 2028"); ok("each has its own date", t.plan["by"] == G["by"] and t.plan["next"][0]["by"] == "2028-12-31", t.plan)
t = say("When will I get the car?"); ok("a waiting goal can be asked about", "The car comes after the laptop, on" in t.out[-1]["text"] and t.out[-1]["buttons"][0][0]["d"] == "order:0", t.out)
t = say("I took 20k from my savings"); ok("taking money out reaches the goals behind", goals.pot(t.plan) == 58000000 and "for the goals after the laptop" in t.out[-1]["text"], (goals.pot(t.plan), t.out)); t.hear("undo"); ok("and can be undone", goals.pot(t.plan) == 60000000, t.plan)
t = say("I took 700k from my savings"); ok("never more than there is", goals.pot(t.plan) == 60000000 and "₦600,000" in t.out[-1]["text"], t.out)
t = say("don't forget the car"); ok("“don't forget” removes nothing", len(t.plan["next"]) == 1, t.out)
t = say("remove the car"); ok("removing asks first", len(t.plan["next"]) == 1 and t.out[-1]["buttons"], t.out); d = t.out[-1]["buttons"][0][0]["d"]; other = json.loads(json.dumps(t.plan)); other["next"][0]["what"] = "a boat"; u = agent.WebTalk(other, {}, "UTC"); u.tap(d); ok("an old button never removes another goal", len(u.plan["next"]) == 1, u.out); t.tap(d); ok("then does it", not t.plan["next"] and goals.pot(t.plan) == 60000000, t.plan)
for m in ("I also want to know when I get it", "I also need 200k for rent", "I also want to thank you"): ok(f"“{m}” isn't a goal", "also" not in say(m).state, say(m).out)
ok("how to add a goal starts one", say("How do I add another goal?").state.get("ask") == "also"); t = say("add another goal"); u = say("what is my biggest payment", t.plan, t.state); ok("they may talk about something else first", "also" not in u.state and "cost" not in u.out[-1]["text"], u.out)
ok("must-pays can become nothing", say("my must-pays are now 0").plan["must"] == 0); t = say("What if I save 100%?", dict(G, must=0)); d = t.out[-1]["buttons"][0][0]["d"]; t.tap(d); ok("so you can put everything aside", t.plan["keep"] == 1, (d, t.out)); d = t.out[-1]["buttons"][0][0]["d"]; t.tap(d); t.tap(t.out[-1]["buttons"][0][0]["d"]); ok("and go back and forth", t.plan["keep"] == 1, t.out)
g = dict(G, have=90000000); t = agent.WebTalk(g, {}, "UTC"); t.tap("next:go"); ok("too much saved moves on", goals.pot(t.plan) == 90000000, t.plan); g = dict(G, have=999000000); t = agent.WebTalk(g, {}, "UTC"); t.tap("next:go"); ok("all of it, however much", goals.pot(t.plan) == 999000000, t.plan)
g = dict(G, price=60000000, have=59999999, next=[], slow=10**9, good=10**12); [ok(f"a tiny amount left doesn't crash “{m}”", say(m, g).out) for m in ("why so much?", "Can I get it by March 2028?", "how much will I have by August?")]
for k, bad in {"a day that isn't": "2026-02-30", "short form": "20261229", "year 1": "0001-01-01", "words": "soon"}.items(): ok(f"{k} is refused", not server.good(dict(json.loads(json.dumps(G)), by=bad)) and not server.good(dict(json.loads(json.dumps(G)), log=[dict(t=bad, amount=1, car=1)])))
print(f"{n[1]} of {n[0]} passed", flush=True); sys.exit(n[0] != n[1])
