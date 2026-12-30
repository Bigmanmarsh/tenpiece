"""Everyday questions, and whether the answers are right. python tests/brain.py"""
import json, os, re, sys, tempfile, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
D = Path(tempfile.mkdtemp()); os.environ.update(DATA=str(D), RATES="off"); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
(D / "rates.json").write_text(json.dumps(dict(at=time.time(), day=date.today().isoformat(), main=dict(USD=1, NGN=1400, USDT=1, USDC=1))))
import agent as A, brain as B, planner
bad, n = [], [0]
def ok(what, good, seen=""): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", str(seen)[:600]))
T = datetime.now(timezone.utc).date(); day = lambda d: (T + timedelta(days=d)).isoformat(); num = lambda s: int(re.sub(r"\D", "", s))
G = lambda **k: {**dict(what="a car", price=450000000, by=day(365), have=60000000, log=[], keep=None, slow=40000000, good=160000000, must=35000000, code="NGN", pic=None), **k}
def chat(text=None, g=None, state=None, tap=None):
    t = A.WebTalk(g or G(), state or {}, "UTC"); t.tap(tap) if tap else t.hear(text); return t, "\n---\n".join(o["text"] for o in t.out)
btn = lambda t: [b["d"] for o in t.out for r in o["buttons"] for b in r]
g = G(); p = B.ahead(g, T); k = B.pct(p["keep"])
# -- every one of these used to be missed or misread
W = {"how much should i save each month": f"{k}% of whatever", "how much must i earn every month": "you need to make about", "how can i get it sooner": "Put aside", "can i get it faster": "Put aside", "how can i save faster": "Put aside", "what if i save 40%": "At 40%", "what happens if no money comes for 2 months": "If nothing comes in for 2 months",
 "what if i dont get paid for 3 weeks": "If nothing comes in for 3 weeks", "how much did i save this month": "nothing written down", "how much can i spend this week": "Nothing has landed this month", "how much can i spend": "free to spend", "what is my biggest payment": "any payments yet", "when is my next payment": "four different days", "when do i usually get paid": "four different days",
 "am i on track": "put aside", "am i doing well": "put aside", "give me advice": "one thing", "what should i do": "one thing", f"why {k}%": "8 out of 10", "why so much": "8 out of 10", "how did you calculate that": "8 out of 10", "is my date realistic": "put aside", "my rent went up to 150k": "new total", "thanks": "Anytime", "ok": "Good!", "good morning": "Good!", "should i take a loan": "can't tell you",
 "is it a good idea to invest in crypto": "can't tell you", "which one should i buy, 40k or 90k": "₦90,000:", "i lost my job": "I'm sorry", "what if i make 900k a month": "If every month brings ₦900,000", "hw much cn i spend": "free to spend", "how cna i get it soner": "Put aside", "suggset something": "one thing", "my brother 40k": "not sure what you mean by ₦40,000", "what if i put aside 99%": "doesn't leave enough"}
for q, want in W.items(): t, r = chat(q); ok(q, want in r and t.plan["log"] == [], r)
# -- and these must still mean what they meant
for q, want in {"I got 200k": "₦200,000 landed. Here is", "can i buy shoes for 45k": "savings instead", "what if i get 400k": "If ₦400,000 lands", "i will get 200k tomorrow": "really in your hands", "how am i doing?": "of the car", "i bought food for 5k": "Spent ₦5,000 on food", "how much have i made this year": "haven't counted", "can i get an iphone 17 for 900k": "savings instead", "I like football": "I heard \u201cI like football", "i got 200k from trading": "landed", "no money yet": "really in your hands", "when will i get the car": "of the car", "delete my account": "only in this browser"}.items(): t, r = chat(q); ok("still: " + q, want in r, r)
# -- several payments at once
t, r = chat("got 200k from clipping and 50 usdt from hackathon"); ok("two currencies", "is about ₦270,000" in r and t.state["wait"][-1]["amount"] == 27000000, r); t, r = chat("i got 200k and 50k"); ok("two payments", "₦200,000 + ₦50,000 is ₦250,000" in r and t.state["wait"][-1]["amount"] == 25000000, r)
t, r = chat("received 20 usdt and 30 usdt"); ok("both in USDT", t.state["wait"][-1]["amount"] == 7000000 and t.state["wait"][-1]["paid"] == dict(code="USDT", amount=50), (r, t.state)); t, r = chat("i got paid 200k, moved 80k already"); ok("landed and moved", [(x["t"], x["amount"], x["car"]) for x in t.plan["log"]] == [(day(0), 20000000, 8000000)], t.plan["log"])
t, r = chat("i got 200k but spent 50k"); ok("got some, spent some", t.state["wait"][0]["amount"] == 20000000 and t.plan["out"][0]["amount"] == 5000000, (r, t.plan))
for q in ("i got 200k and 150k is for rent", "i got 200k or 250k"): t, r = chat(q); ok("never adds up: " + q, not t.state["wait"] and t.plan["log"] == [], r)
# -- money that landed on another day
t, r = chat("i got 200k yesterday"); w = t.state["wait"][-1]; ok("yesterday", w["on"] == day(-1) and "landed on" in r, r); u, _ = chat(tap="did:" + w["id"], g=json.loads(json.dumps(t.plan)), state=json.loads(json.dumps(t.state))); ok("and it is written on that day", u.plan["log"][0]["t"] == day(-1), u.plan["log"])
fri = next(d for d in range(1, 8) if (T - timedelta(days=d)).weekday() == 4); t, r = chat("i got 90k last friday"); ok("last friday", t.state["wait"][-1]["on"] == day(-fri), t.state); t, _ = chat("i got 90k 3 days ago"); ok("3 days ago", t.state["wait"][-1]["on"] == day(-3)); t, _ = chat("I got 90k today"); ok("today", "on" not in t.state["wait"][-1])
for x in ("2999-01-01", "x", 5, None): ok(f"a made-up day {x}", "on" not in A.tidy_state(dict(wait=[dict(id="aaaaaaaa", amount=1, car=1, at=1, on=x)]))["wait"][0])
# -- the numbers agree with the planner
t, r = chat("what if i save 50%"); q = B.ahead(g, T, keep=.5); ok("50% date", A.long(q["date"]) in r and f"{B.days(q['date'], p['date'])} days sooner" in r, r); ok("its button", "set:keep:50" in btn(t)); u, r = chat(tap="set:keep:50"); ok("changes the plan", u.plan["keep"] == .5 and "set:keep:auto" in btn(u), r); u, r = chat(tap="set:keep:auto", g=u.plan); ok("and back", u.plan["keep"] is None and "set:keep:50" in btn(u), r)
for x in ("set:keep:0", "set:keep:100", "set:keep:abc", "set:by:2020-01-01", "set:by:2027-99-99", "set:real:yes", "set:guess:0-0-auto", "set:price:1", "set:"): u, r = chat(tap=x); ok("refuses " + x, u.plan == G(), u.plan)
t, r = chat("why"); need = num(re.search(r"You need ₦([\d,]+)", r)[1]); careful = num(re.search(r"at least ₦([\d,]+)", r)[1]); share = int(re.search(r"is (\d+)% of that", r)[1]); ok("the reason adds up", need == 3900000 and need / careful * 100 <= share + .5 and need / careful * 100 > share - 1.5, r)
far, soon = T + timedelta(days=700), T + timedelta(days=60); t, r = chat(f"can i get it by {A.long(far)}"); f = B.ahead(g, T, keep="auto", by=far); ok("a later date needs less", r.startswith("Yes") and f"{B.pct(f['best'])}% of every payment instead of {k}%" in r and f["best"] < p["best"] and "set:by:" + far.isoformat() in btn(t), r)
t, r = chat(f"how much do i need to make to get it by {A.long(soon)}"); least = num(re.search(r"make about ₦([\d,]+) every", r)[1]); exact = (g["must"] + p["need"] / (60 / 30.4375)) / 100; ok("too soon says so, with the right income", "too soon" in r and exact <= least < exact * 1.01, (r, exact)); t2, r = chat("what about " + A.long(far), state=t.state); ok("follows up on a date", r.startswith("Yes"), r)
t, _ = chat("can i buy shoes for 45k"); t, r = chat("what about 90k?", state=t.state); ok("follows up on a price", "savings instead" in r, r); t, r = chat("and 200k", state=t.state); ok("and again", "savings instead" in r, r)
t, r = chat(f"how much will i have by {A.long(T + timedelta(days=180))}"); lo, hi = [num(x) for x in re.findall(r"₦([\d,]+)", r)[:2]]; ok("looking ahead", 600000 < lo < hi < 4500000, r)
t, r = chat("what if no money comes for 2 months"); ok("a dry spell moves the date by as long", A.long(date.fromisoformat(p["date"]) + timedelta(days=61)) in r and "₦700,000" in r, r)
t, r = chat("my rent went up from 100k to 150k"); ok("rent up by the difference", t.plan["must"] == 40000000, t.plan["must"]); t, r = chat("my rent is now 150k"); t, r = chat("400k", state=t.state); ok("asks for the total, then uses it", t.plan["must"] == 40000000 and "must-pays are now ₦400,000" in r, r)
# -- learning from their own payments
def months(k, *made): return [dict(t=words_on(-i, 5 + 9 * j), amount=round(m * 100 / 3), car=round(m * 100 / 3 * k)) for i, m in enumerate(made) for j in range(3)][::-1]
def words_on(m, d): return B.words._on(T.replace(day=1), m).replace(day=d).isoformat()
H = G(log=[x for x in months(.36, 0, 900000, 1800000, 1200000, 600000) if x["amount"]]); l = B.learned(H, T); ok("learns real months, not counting the first", l and (l["slow"], l["good"], l["months"]) == (90000000, 180000000, 3), l); ok("not from two months", B.learned(G(log=months(.3, 0, 900000, 900000)[:6]), T) is None)
u, r = chat(tap="set:real:yes", g=H); ok("uses them", (u.plan["slow"], u.plan["good"]) == (90000000, 180000000), r); b = [d for d in btn(u)][0]; u, r = chat(tap=b, g=u.plan); ok("and the way back", (u.plan["slow"], u.plan["good"], u.plan["keep"]) == (40000000, 160000000, None), (b, u.plan["slow"]))
E_ = G(log=[dict(t=day(-9 * i - 2), amount=10000000, car=3600000) for i in range(6)][::-1]); r = B.rhythm(E_, T); ok("every 9 days", r["every"] == 9 and r["next"].isoformat() == day(7) and r["steady"], r); t, s = chat("when is my next payment", g=E_); ok("says when", "every 9 days" in s and A.long(day(7)) in s, s); L = G(log=[{**x, "car": 1000000} for x in E_["log"]]); ok("notices saving too little", any(x["k"] == "rate" and "10%" in x["text"] for x in B.notes(L, T)), B.notes(L, T)); t, s = chat("am i on track", g=L); ok("and says so", s.startswith("A little behind"), s)
t, s = chat("how much came in in the last 30 days", g=E_); ok("adds up 30 days", "₦400,000 came in from 4 payments, and you put aside ₦144,000, 36%" in s, s); t, s = chat("what is my biggest payment", g=G(log=[dict(t=day(-3), amount=5000000, car=0, via="Main"), dict(t=day(-1), amount=1000000, car=0)])); ok("biggest", "₦50,000" in s and "in Main" in s and "₦30,000" in s, s)
t, s = chat("how much can i spend", g=G(log=[dict(t=day(0), amount=100000000, car=35000000)])); ok("free this month", num(re.match(r"₦([\d,]+)", s)[1]) == 300000, s); one = G(log=[dict(t=day(-30 * i), amount=100000000, car=30000000) for i in range(5)][::-1])
noon = lambda d: datetime.combine(T + timedelta(days=d), datetime.min.time(), timezone.utc).timestamp() + 12 * 3600; ok("paid monthly is not asked every week", A.due(A.WebTalk(one, {}, "UTC"), noon(9)) is None and (A.due(A.WebTalk(one, {}, "UTC"), noon(33)) or [""])[0].startswith("It's been 30 days"), A.due(A.WebTalk(one, {}, "UTC"), noon(33)))
# -- odd plans never break it
odd = [G(have=450000000), G(must=0), G(must=200000000), G(slow=0, good=100), G(price=10**15), G(have=0, keep=0), G(keep=1), G(by=day(1)), G(by=day(-5)), G(code="JPY"), G(what="🚗"), G(log=[dict(t=day(0), amount=0, car=-60000000)]), G(slow=160000000), H, L]; broke = []
for i, x in enumerate(odd):
    for q in list(W) + ["how much will i have by next june", "can i get it in 5 months", "how much came in this year", "best month", "what if i make 5 a month"]:
        try:
            t, r = chat(q, g=x)
            if not r or "None" in r or "nan" in r or re.search(r"[^\S\n]{2}|\.\.", r): broke.append((i, q, r[:200]))
        except Exception as e: broke.append((i, q, repr(e)))
    try: B.notes(x, T)
    except Exception as e: broke.append((i, "notes", repr(e)))
ok("no odd plan breaks an answer", not broke, broke[:4]); s = time.time(); B.notes(H, T); ok("quick", time.time() - s < .8, time.time() - s)
if "-v" in sys.argv: [print(">", q, "\n" + chat(q, g=E_)[1], "\n") for q in ("how can i get it sooner", "why", "am i on track", "how much can i spend", "what should i do", "what if no money comes for 2 months", "can i get it by next june", "how much will i have by august", "which should i buy, 40k or 90k")]; print(*[x["text"] for x in B.notes(E_, T)], sep="\n")
print(f"{n[0] - len(bad)} of {n[0]} passed"); sys.exit(bool(bad))
