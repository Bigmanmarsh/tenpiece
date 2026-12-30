"""More than one goal: one lot of money, a line of goals, and the two of you arguing about which comes first.   python tests/goals.py"""
import json, os, random, re, sys, tempfile, time
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.environ.update(DATA=folder.name, TELEGRAM_BOT_TOKEN="", ROAD_WITH="", ROAD_WITHOUT="", ROAD_KEY="")
import agent, goals, planner, server
n = [0, 0]
def ok(what, good, saw=""): n[0] += 1; n[1] += bool(good); print(("ok    " if good else "FAIL  ") + what + ("" if good else f" | saw: {str(saw)[:900]}"))
today = agent.datetime.now(agent.zone("UTC")).date(); ahead = lambda d: (today + timedelta(days=d)).isoformat()
G = lambda **k: json.loads(json.dumps({**dict(what="a car", price=450000000, by=ahead(500), have=60000000, log=[], keep=None, slow=40000000, good=120000000, must=25000000, code="NGN", pic=None), **k}))
class Chat:
    def __init__(self, g): self.g, self.s, self.out = g, {}, []
    def __call__(self, text="", tap=""):
        assert server.good(json.loads(json.dumps(self.g))), "the server would refuse this plan"
        t = agent.WebTalk(self.g, self.s, "UTC"); t.tap(tap) if tap else t.hear(text); self.g, self.s, self.out = json.loads(json.dumps(t.plan)), json.loads(json.dumps(t.state)), t.out; return "\n".join(x["text"] for x in t.out)
    def tap(self, start): return next(b["d"] for x in reversed(self.out) for r in x["buttons"] for b in r if b["d"].startswith(start))
p = lambda g: agent.sums(g, today)[0]

# The sums
r = random.Random(3); bad = []; t0 = time.time(); tried = 0
while tried < 40 and time.time() - t0 < 20:
    s = r.randint(50, 900) * 10**5; g = round(s * r.uniform(1, 4)); a = (s + g) / 2; w = [(round(a * r.uniform(.3, 4)), today + timedelta(days=r.randint(60, 900))) for _ in range(3)]; tried += 1
    x, y = [planner.make(s, g, round(a * .3), q[0][0], 0, q[0][1], today, line=q[1:]) for q in (w, [w[1], w[0], w[2]])]
    if x["keep"] != y["keep"] or x["behind"] != [x["behind"][0], y["behind"][1]] or x["behind"][0] != y["behind"][0] or x["must"] + x["keep"] > 1.0001: bad.append((w, x, y))
ok(f"in {tried} made-up lives the order never moves the last day or the share", not bad, bad[:1])
one = planner.make(4e7, 12e7, 25e6, 45e7, 6e7, date.fromisoformat(ahead(500)), today); ok("one goal plans the same as before", one["behind"] == [] and one["past"] == 0 and "more" not in planner.split(10**7, one), one)
q = planner.make(4e7, 12e7, 25e6, 45e7, 6e7, date.fromisoformat(ahead(500)), today, line=[(60000000, date.fromisoformat(ahead(300)))]); ok("a second goal asks for more, never less", q["keep"] >= one["keep"], (q["keep"], one["keep"]))
s = planner.split(10**9, dict(need=1000, keep=.5, must=.2, past=700)); ok("what the first goal doesn't need goes to the next, and it all adds up", s["car"] == 1000 and s["more"] == 700 and sum(s.values()) == 10**9, s)

# Adding one by talking
c = Chat(G()); a = c("I also want to save for a laptop for 600k by June"); call = c.out[-1].get("call")
ok("a second goal rings both of you", call and call["kind"] == "order" and [w["what"] for w in call["who"]] == ["a car", "a laptop"], c.out)
ok("nothing is added until you choose", not c.g.get("next"), c.g); ok("it says the last day is the same", "finish on the same day" in a, a)
days = [agent.long(w["day"]) for w in call["who"]]; said = " ".join(l["t"] for l in call["lines"]); ok("both dates are said out loud", all(d in said for d in days), (days, said))
g = c.g; a = c(tap=c.tap("order:first")); ok("the laptop goes on top and the car keeps its money", c.g["what"] == "a laptop" and agent.saved(c.g) == 0 and c.g["next"][0]["what"] == "a car" and c.g["next"][0]["have"] == 60000000, c.g)
ok("the call's dates are the plan's dates", p(c.g)["date"] == call["who"][1]["day"], (p(c.g)["date"], call["who"])); ok("the answer names both", "the laptop is yours by" in a and "Then the car by" in a, a)
c2 = Chat(g); c2("I also want to save for a laptop for 600k by June"); c2(tap=c2.tap("order:stay")); ok("or the car stays on top", c2.g["what"] == "a car" and c2.g["next"][0]["what"] == "a laptop" and p(c2.g)["date"] == call["who"][0]["day"], c2.g)
c3 = Chat(g); c3("I also want to save for a laptop for 600k by June"); c3(tap=c3.tap("order:no")); ok("or nothing changes", c3.g == g, c3.g)

# Paying in
def paid(c, text): c(text); return c(tap=c.tap("did:"))
a = paid(c, "I got 500k"); k = agent.saved(c.g); ok("a payment fills the top goal", k > 0 and c.g["log"][-1]["car"] == k and "more" not in c.g["log"][-1], c.g["log"])
a = c("I got 3m"); ok("a big one is split between both", "for the laptop" in a and "for the car, which is next" in a, a)
a = c(tap=c.tap("did:")); x = c.g["log"][-1]; ok("the laptop is full and the rest is with the car", agent.saved(c.g) == 60000000 and x["more"] > 0 and "The car is next" in a and goals.held(c.g["next"], goals.past(c.g))[0] == 60000000 + x["more"], (a, x))
before = c.g; c("undo"); ok("undo takes back both parts", agent.saved(c.g) == k and goals.past(c.g) == 0, c.g); c.g = before
total = agent.saved(c.g) + sum(goals.held(c.g["next"], goals.past(c.g))); c.out = [dict(text="", buttons=[[dict(d="next:go")]])]; a = c(tap="next:go")
ok("the car steps up with its money", c.g["what"] == "a car" and agent.saved(c.g) == 60000000 + x["more"] and not c.g["next"] and c.g["got"][0]["what"] == "a laptop" and total == 60000000 + agent.saved(c.g), (a, c.g))
a = c("undo"); ok("undo stops at the change", "can't undo" in a and len(c.g["log"]) == 2, a); a = c("I got 200k"); ok("and life goes on", "for the car" in a, a)
c.s = {}; ok("the history still counts", len(agent.brain.came(c.g)) == 3 and agent.made(c.g, today.year)[0] == 370000000, c.g["log"])

# Asking for what is missing, and changing your mind
c = Chat(G()); a = c("I want to add another goal"); ok("it asks what", "What else" in a, a); a = c("a trip to Ghana"); ok("then the price", "What does the trip to Ghana cost" in a, (a, c.s)); a = c("900k"); ok("then the date", "When do you want" in a, (a, c.s)); a = c("in 10 months"); ok("then it rings", c.out[-1].get("call"), a); c(tap=c.tap("order:stay")); ok("and it is in the plan", c.g["next"][0] == dict(what="a trip to Ghana", price=90000000, by=c.g["next"][0]["by"], have=0), c.g["next"])
c("I'm saving for a phone too, 300k by August"); c(tap=c.tap("order:stay")); ok("a third one joins the back", [x["what"] for x in c.g["next"]] == ["a trip to Ghana", "a phone"], c.g["next"])
a = c("put the phone first"); ok("asking for one first rings both ways", c.out[-1].get("call") and "Don't add" not in str(c.out[-1]["buttons"]), c.out); c(tap=c.tap("order:first")); ok("and the others keep their places", [c.g["what"]] + [x["what"] for x in c.g["next"]] == ["a phone", "a car", "a trip to Ghana"], c.g)
c("remove the trip to Ghana"); a = c(tap=c.tap("drop:")); ok("one can be taken out", [x["what"] for x in c.g["next"]] == ["a car"] and "out of your plan" in a, a)
a = c("I also want to save for a phone for 200k by May"); ok("the same goal twice is refused", "already in your plan" in a, a)
c = Chat(G()); a = c("I also want to save for a camera for $300 by May"); ok("another currency is swapped, or asked about", "about ₦" in a or "today's rate" in a, a)
c = Chat(G(have=450000000)); a = c("I also want to save for a laptop for 600k by June"); ok("when the first is done the new one simply starts", c.g["what"] == "a laptop" and not c.g["next"], (a, c.g))
c = Chat(G()); same = [("can i also buy a phone for 450k?", "choice"), ("I also got 200k", None), ("How much should I save?", None), ("I got 200k", None), ("how much did I also save this month", None)]
for text, kind in same: c = Chat(G()); c(text); ok(f"“{text}” isn't a new goal", (c.out[-1].get("call") or {}).get("kind") == kind and "order" not in c.s and "also" not in c.s, c.out)

# The other lives stay with their goal
c = Chat(G()); c("Can I buy a phone for 450k?"); c(tap=c.tap("pick:yes")); c("I also want to save for a laptop for 600k by June"); c(tap=c.tap("order:first")); ok("the other you waits with the car", not c.g["lives"] and len(c.g["next"][0]["lives"]) == 1, c.g)
c("put the car first"); c(tap=c.tap("order:first")); ok("and comes back with it", len(c.g["lives"]) == 1 and server.good(c.g), c.g); b = server.goals.copied(c.g); ok("their life still works out", agent.calls.card(b, b["lives"][0], agent.lives.visit(b, b["lives"], today)[0], today)["day"], b)

# Nothing from a browser is trusted
for what, bad in dict(price=dict(next=[dict(what="x", price=-1, by=ahead(9), have=0)]), date=dict(next=[dict(what="x", price=1, by="soon", have=0)]), long=dict(next=[dict(what="x", price=5, by=ahead(9), have=0)] * 9), since=dict(since=5), more=dict(log=[dict(t=ahead(0), amount=1, car=1, more="5")]), next=dict(next="x"), got=dict(got=[1])).items(): ok(f"a made-up {what} is refused", not server.good(G(**bad)))
ok("made-up state is dropped", agent.tidy_state(dict(also="x", order=dict(id="zz"))).get("also") is None and "order" not in agent.tidy_state(dict(order=dict(id="00000000", what="a", new=dict(what="<b>", price=1)))))
b = dict(slow=4e7, good=12e7, must=25e6, price=45e7, saved=6e7, by=ahead(500), today=today.isoformat(), next=[dict(price=6e7, have=0, by=ahead(200))], past=0, landed=10**7); d = server.plan(b); ok("the page gets a day for each goal", len(d["behind"]) == 1 == len(d["held"]) and sum(d["split"].values()) == 10**7, d)
print(f"{n[1]} of {n[0]} passed"); sys.exit(n[0] != n[1])
