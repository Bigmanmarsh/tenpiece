"""The thinking part: questions about the plan, patterns in someone's own payments, and one useful suggestion at a time.
It only reads their plan and their log. Every number comes from planner.py or is added up from that log."""
import calendar, math, re
from datetime import date, timedelta
from difflib import get_close_matches
from statistics import median
import goals, planner, rates, words
from words import show
A = None   # the agent, which fills this in when it starts

# ---- Small helpers
def near(c, up=False):
    """A round number to talk about: three figures are plenty for a guess."""
    if c <= 0: return 0
    p = 10 ** max(0, len(str(int(c))) - 3); return int(math.ceil(c / p) if up else c / p + .5) * p
def ahead(g, today, keep=None, by=None, slow=None, good=None, add=0, price=None):
    return planner.make(g["slow"] if slow is None else slow, g["good"] if good is None else good, g["must"], price or g["price"], A.saved(g) + add, by or max(date.fromisoformat(g["by"]), today + timedelta(days=30)), today, g.get("keep") if keep is None else None if keep == "auto" else keep, line=goals.line(g, today))
pct = lambda x: round(x * 100)
room = lambda p: int((1 - p["must"]) * 100 + 1e-6)
days = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days
def gap(n, word="day"): return f"{n:,} {word}{'' if n == 1 else 's'}"
def moved(old, new):
    if not old or not new: return ""
    d = days(new, old); return f", {gap(d)} sooner" if d > 0 else f", {gap(-d)} later" if d < 0 else ", the same day"
spare = lambda p: near(p["month"] * p["free"])
came = lambda g: [x for x in g["log"] if x["amount"] > 0]

# ---- What their own history says
def rhythm(g, today):
    """How often money reaches them, from the days it landed. Needs at least four different days."""
    d = sorted({date.fromisoformat(x["t"]) for x in came(g)})[-12:]
    if len(d) < 4: return None
    gaps = [(b - a).days for a, b in zip(d, d[1:])]; m = max(1, round(median(gaps))); return dict(every=m, last=d[-1], next=d[-1] + timedelta(days=m), steady=max(gaps) - min(gaps) <= max(3, m))
def learned(g, today):
    """Their real slow and good months, once three whole months are on record and they differ from the guess by a fifth."""
    log = came(g)
    if not log: return None
    m, out = min(x["t"] for x in log)[:7], []; m = words._on(date.fromisoformat(m + "-01"), 1)   # the first month may be missing its start
    while m < today.replace(day=1): out.append(sum(x["amount"] for x in log if x["t"][:7] == m.isoformat()[:7])); m = words._on(m, 1)
    out = out[-6:]
    if len(out) < 3 or sum(out) <= 0: return None
    now, real = (g["slow"] + g["good"]) / 2, (min(out) + max(out)) / 2
    return dict(slow=near(min(out)), good=near(max(out)), months=len(out), better=real > now) if abs(real - now) > .2 * now else None
def rate(g, today):
    """The share of recent money they really put aside. Needs three payments in the last 90 days."""
    since = (today - timedelta(days=90)).isoformat(); log = [x for x in g["log"] if x["t"] >= since]; total = sum(x["amount"] for x in log)
    return max(0, sum(map(goals.kept, log))) / total if total and sum(x["amount"] > 0 for x in log) >= 3 else None

def notes(g, today):
    """Things worth knowing without being asked, the most useful first: [{k, text, do}]."""
    p, out, the, m = ahead(g, today), [], A.the(g), A.code_of(g)
    if not p["need"]: return []
    if l := learned(g, today):
        q = ahead(g, today, keep="auto", slow=l["slow"], good=l["good"]); same = l["slow"] == l["good"]
        out.append(dict(k="real", text=f"You're making {'more' if l['better'] else 'less'} than you guessed. Your last {l['months']} full months were " + (f"about {show(l['slow'], m)} each" if same else f"between {show(l['slow'], m)} and {show(l['good'], m)}") + (f". With those numbers, {pct(q['keep'])}% gets you {the} by {A.long(q['date'])}." if q["date"] else ". The plan needs to change to match."), do=dict(t="Use my real numbers", d="set:real:yes")))
    k = rate(g, today)
    if k is not None and k < p["keep"] - .03:
        q = ahead(g, today, keep=k) if k > 0 else None; out.append(dict(k="rate", text=f"You've put aside {pct(k)}% of what came in over the last 90 days, and the plan needs {pct(p['keep'])}%. " + (f"If that carries on, {the} comes on {A.long(q['date'])} instead of {A.long(p['date'])}." if q and q["date"] and p["date"] else f"If that carries on, {the} is more than four years away.")))
    if (r := rhythm(g, today)) and (today - r["last"]).days <= 3 * r["every"]:
        out.append(dict(k="rhythm", text=f"Money has been reaching you about every {gap(r['every']) if r['every'] > 1 else 'day'}. " + (f"The next one could land around {A.long(r['next'])}." if r["next"] > today else "The next one could come any day now.")))
    s = A.saved(g) / g["price"]; q = next((x for x in (.1, .25, .5, .75, 1) if s < x), 1); left = math.ceil(q * g["price"] - A.saved(g))
    if p["keep"] > 0: out.append(dict(k="next", text=f"{show(near(left, True), m)} more and you {'have the whole amount' if q == 1 else f'reach {pct(q)}%'}. At {pct(p['keep'])}%, that's about {show(near(left / p['keep'], True), m)} coming in."))
    n = pct(p["keep"]) + 5
    if p["date"] and n <= room(p) - 10 and (q := ahead(g, today, keep=n / 100))["date"] and days(q["date"], p["date"]) >= 7: out.append(dict(k="faster", text=f"Put aside {n}% instead of {pct(p['keep'])}% and {the} comes {gap(days(q['date'], p['date']))} sooner.", do=dict(t=f"Use {n}%", d=f"set:keep:{n}")))
    return out[:3]

# ---- Answers. Each one gets the chat and says something.
use = lambda n: (f"Use {n}%", f"set:keep:{n}")
def faster(t):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); k, top = pct(p["keep"]), room(p)
    if not p["need"]: return t.say(f"You already have all the money for {the}.")
    lines, btn, was = [], [], p["date"]
    for n in sorted({min(k + 5, top), min(k + 10, top)} - set(range(k + 1))):
        q = ahead(g, t.today, keep=n / 100)
        if q["date"]: lines.append(f"Put aside {n}% instead of {k}%: {A.long(q['date'])}{moved(was, q['date'])}. That leaves about {show(spare(q), m)} a month free to spend."); btn.append(use(n))
    if spare(p) and (q := ahead(g, t.today, keep=p["keep"], add=min(p["need"], spare(p))))["date"]: lines.append(f"Add one month's free money once, about {show(spare(p), m)}: " + (f"{A.long(q['date'])}{moved(was, q['date'])}." if q["need"] else "you'd have the whole amount."))
    if (q := ahead(g, t.today, keep=p["keep"], price=round(g["price"] * .9)))["date"]: lines.append(f"Find one for {show(near(g['price'] * .9), m)}, a tenth less: {A.long(q['date'])}{moved(was, q['date'])}.")
    if not lines: return t.say(f"Your must-pays take {pct(p['must'])}% of what you make, so there's no room to put more aside. What helps now is making more, lowering a must-pay, or choosing a cheaper {A.bare(g)}.")
    t.say((f"Right now {the} comes on {A.long(was)}. " if was else "") + "You could:\n\n" + "\n\n".join(lines), [btn] if btn else None)
def by_date(t, d, earning=False):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); now = ahead(g, t.today); p = ahead(g, t.today, keep="auto", by=d); months = max(.25, (d - t.today).days / 30.4375); t.state["topic"] = "by"
    if not p["need"]: return t.say(f"You already have all the money for {the}.")
    least = near(g["must"] + p["need"] / months, True); move = [[(f"Move my date to {A.long(d)}", "set:by:" + d.isoformat())]]
    if p["fits"]:
        n, k = pct(p["best"]), pct(now["keep"])
        return t.say(f"Yes, {A.long(d)} can work. Put aside {n}% of every payment" + (f" instead of {k}%" if n != k else ", the same as now") + f". That leaves about {show(spare(p), m)} a month free to spend." + (f"\n\nAt the very least you need to make about {show(least, m)} a month, and that leaves nothing to spend." if earning else ""), move if d.isoformat() != g["by"] else None)
    careful = p["need"] / p["wanted"] if p["wanted"] < 9 else 0; short = near(p["need"] - careful * (1 - p["must"]), True); best = ahead(g, t.today, keep=room(p) / 100) if room(p) else None
    t.say(f"{A.long(d)} is too soon on what you make now. {show(p['need'], m)} is still missing, and after must-pays a careful guess leaves you about {show(near(careful * (1 - p['must'])), m)} by then. You'd be short by about {show(short, m)}.\n\nTo make that date you'd have to make about {show(least, m)} every month, with nothing left to spend." + (f"\n\nThe soonest careful date is {A.long(best['date'])}, and that also means spending on nothing but must-pays." if best and best["date"] else ""))
def percent(t, n):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); k = pct(p["keep"]); t.state["topic"] = "pct"
    if not 1 <= n <= 100: return t.say("Pick a percentage between 1 and 100.")
    if n > room(p): return t.say(f"{n}% doesn't leave enough for your must-pays. They need about {pct(p['must'])}% of what you make, so {room(p)}% is the most you can put aside.", [[use(room(p))]] if room(p) > k else None)
    q = ahead(g, t.today, keep=n / 100); t.say(f"At {n}%, " + (f"{the} comes on {A.long(q['date'])}{moved(p['date'], q['date']) if n != k else ''}" if q["date"] else f"{the} is more than four years away") + f". You'd have about {show(spare(q), m)} a month free to spend" + (f", instead of {show(spare(p), m)}." if n != k else ". That's what you're doing now."), [[use(n)]] if n != k else None)
def income(t, c):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); q = ahead(g, t.today, keep="auto", slow=c, good=c)
    if not room(q): return t.say(f"{show(c, m)} a month wouldn't cover your must-pays of {show(g['must'], m)}, so there would be nothing to put aside.")
    t.say(f"If every month brings {show(c, m)}, put aside {pct(q['keep'])}% and " + (f"{the} comes on {A.long(q['date'])}{moved(p['date'], q['date'])}." if q["date"] else f"{the} is still more than four years away.") + f" Your must-pays would take {pct(q['must'])}%, and about {show(spare(q), m)} a month is free to spend.")
def dry(t, n, unit="month"):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); months = n if unit == "month" else n * 12 / 52; need, pot = round(g["must"] * months), max(0, A.saved(g)); wait = round(months * 30.4375)
    if not g["must"]: tail = ""
    elif pot >= need: tail = f"\n\nYour must-pays would still need about {show(near(need), m)}. The {show(pot, m)} you've put aside could cover it, but that would push {the} back further."
    else: tail = f"\n\nYour must-pays would still need about {show(near(need), m)}, and you have {show(pot, m)} put aside. If you see a quiet spell coming, hold on to some of your free-to-spend money now."
    t.say(f"If nothing comes in for {gap(n, unit)}, " + (f"{the} moves from {A.long(p['date'])} to about {A.long(date.fromisoformat(p['date']) + timedelta(days=wait))}." if p["need"] and p["date"] else "the plan just waits for you.") + tail)
def pause(t, n=1, sorry=False):
    """Nothing put aside for a while, on purpose or not."""
    g, the = t.plan, A.the(t.plan); p = ahead(g, t.today); date_ = p["need"] and p["date"]
    t.say(("That's okay. Some months are like that, and your must-pays come first. " if sorry else "") + (f"If you put nothing aside for {gap(n, 'month')}, {the} comes around {A.long(date.fromisoformat(p['date']) + timedelta(days=round(n * 30.4375)))} instead of {A.long(p['date'])}." if date_ else "The plan waits for you.") + " What you've already put aside stays where it is.")
def trouble(t):
    g, m = t.plan, A.code_of(t.plan); pot = max(0, A.saved(g)); n = pot / g["must"] if g["must"] else 0
    t.say("I'm sorry. Look after your must-pays first; the goal can wait." + (f"\n\nThey need about {show(g['must'], m)} a month. What you've put aside would cover " + (f"about {gap(int(n), 'month')} of them." if n >= 1 else f"about {gap(int(n * 30), 'day')} of them." if n * 30 >= 1 else "none of that yet.") if g["must"] else "") + "\n\nWhen money lands again, even a little, tell me and we'll carry on from there.")
def why(t):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today, keep="auto"); by = max(date.fromisoformat(g["by"]), t.today + timedelta(days=30)); k = pct(ahead(g, t.today)["keep"])
    if not p["need"]: return t.say(f"There's nothing left to put aside. You have all the money for {the}.")
    careful = p["need"] / p["wanted"] if p["wanted"] < 9 else 0; own = f"You chose {k}% yourself. Here is how I'd get to {pct(p['best'])}%.\n\n" if g.get("keep") is not None and k != pct(p["best"]) else ""
    how = f"You need {show(p['need'], m)} more by {A.long(by)}. " + (f"Every month brings about {show(p['slow'], m)}, so by then you'd make about {show(near(careful), m)}. " if p["slow"] == p["good"] else f"I tried {planner.RUNS:,} different ways your months could go, each one somewhere between {show(p['slow'], m)} and {show(p['good'], m)}. In 8 out of 10 of them you make at least {show(near(careful), m)} by then. ")
    t.say(own + how + (f"{show(p['need'], m)} is {pct(p['best'])}% of that, rounded up." if p["fits"] and (not p["behind"] or p["best"] == math.ceil(round(p["wanted"] * 100, 2)) / 100) else f"{show(p['need'], m)} is {max(1, pct(p['wanted']))}% of that. The same money also has to pay for what comes after {the}, so the plan says {pct(p['best'])}%." if p["fits"] else f"The whole {show(p['need'], m)} would take {pct(p['wanted'])}% of that, but must-pays already use {pct(p['must'])}%. So I suggest {pct(p['best'])}% and a later date, which leaves you something to live on."))
def forecast(t, d):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); q = ahead(g, t.today, by=d, keep=p["keep"])
    if not p["need"]: return t.say(f"You already have all the money for {the}.")
    careful = q["need"] / q["wanted"] if q["wanted"] < 9 else 0; have = A.saved(g) + p["keep"] * careful; usual = A.saved(g) + p["keep"] * p["month"] * (d - t.today).days / 30.4375
    t.say(f"By {A.long(d)} you should have " + (f"all {show(g['price'], m)} for {the}" if have >= g["price"] else f"at least {show(near(have), m)} put aside for {the}, and closer to {show(near(min(usual, g['price'])), m)} if your months are average") + f". That's if you put aside {pct(p['keep'])}% each time.")
def monthly(t, earning=False):
    g, m, the = t.plan, A.code_of(t.plan), A.the(t.plan); p = ahead(g, t.today); k = pct(p["keep"])
    if not p["need"]: return t.say(f"You already have all the money for {the}.")
    if earning:
        by = max(date.fromisoformat(g["by"]), t.today + timedelta(days=30)); x = near(p["need"] / max(.01, p["keep"]) / ((by - t.today).days / 30.4375), True)
        return t.say(f"To get {the} by {A.long(by)} at {k}%, you need to make about {show(x, m)} a month on average. You told me your months run from {show(g['slow'], m)} to {show(g['good'], m)}, so the middle is {show(p['month'], m)}.")
    t.say(f"{k}% of whatever lands. In a slow month that's about {show(near(g['slow'] * p['keep']), m)}, and in a good month about {show(near(g['good'] * p['keep']), m)}. Go by each payment, not by the month, so a slow month never hurts you.")
def spendable(t, weekly=False):
    g, m = t.plan, A.code_of(t.plan); p = ahead(g, t.today); first = t.today.replace(day=1); rows = [x for x in came(g) if x["t"] >= first.isoformat()]
    if not rows: return t.say(f"Nothing has landed this month that I know of. An average month leaves you about {show(spare(p), m)} free to spend" + (f", or about {show(near(spare(p) * 12 / 52), m)} a week." if weekly else "."))
    free = sum(max(0, x["amount"] - max(0, goals.kept(x)) - round(x["amount"] * p["must"])) for x in rows); left = calendar.monthrange(t.today.year, t.today.month)[1] - t.today.day + 1
    t.say(f"{show(free, m)} of what came in this month is free to spend, after your must-pays and what you put aside. " + (f"Spread over the {gap(left)} left this month, that's about {show(near(free / left), m)} a day. " if left > 1 and free else "") + "I can't see your spending, so take off whatever you've already used.")
def between(text, today):
    """A stretch of time that has already happened: (first day, last day, what to call it)."""
    s, mon, first = text.lower(), today - timedelta(days=today.weekday()), today.replace(day=1); one = timedelta(days=1)
    if "yesterday" in s: return today - one, today - one, "Yesterday"
    if re.search(r"\btoday\b", s): return today, today, "Today"
    if re.search(r"\b(last|past) week\b", s): return mon - 7 * one, mon - one, "Last week"
    if re.search(r"\bweek\b", s): return mon, today, "This week"
    if re.search(r"\b(last|past) month\b", s): return words._on(first, -1), first - one, "Last month"
    if re.search(r"\bthis month\b", s): return first, today, "This month"
    if re.search(r"\blast year\b", s): return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31), "Last year"
    if re.search(r"\b(this )?year\b", s): return date(today.year, 1, 1), today, "This year"
    if x := re.search(r"\b(?:last|past) (\d{1,3}) (day|week|month)s?\b", s): n = int(x[1]); return (words._on(today, -n) if x[2] == "month" else today - (n * (7 if x[2] == "week" else 1) - 1) * one), today, f"The last {gap(n, x[2])}"
    if x := re.search(rf"\b(?:in|for|during|of) ({words._mon})\b(?: (\d{{4}}))?", s):
        k = words.MONTHS[x[1]]; y = int(x[2]) if x[2] else today.year - (k > today.month); return date(y, k, 1), min(today, words._end(y, k)), f"In {calendar.month_name[k]} {y}"
def tally(t, span):
    g, m = t.plan, A.code_of(t.plan); a, b, name = span; rows = [x for x in g["log"] if a.isoformat() <= x["t"] <= b.isoformat()]; kept, n = sum(map(goals.kept, rows)), sum(x["amount"] > 0 for x in rows)
    total = A.made(g, t.today.year)[0] if name == "This year" else sum(x["amount"] for x in rows)
    if not rows and not total: return t.say(f"I have nothing written down for {name[0].lower() + name[1:]}. I only know about money you've told me about, or that I saw land in your wallets.".replace("for in ", "for "))
    t.say(f"{name}, " + (f"{show(total, m)} came in" + (f" from {gap(n, 'payment')}" if n and name != "This year" else "") + (f", and you put aside {show(kept, m)}" + (f", {pct(kept / total)}% of it." if name != "This year" else ".") if kept > 0 else ". You didn't put any aside." if kept == 0 else f". You took {show(-kept, m)} out of your savings.") if total else f"no money came in that I know of. You {'put aside' if kept >= 0 else 'took out'} {show(abs(kept), m)}."))
def biggest(t, month=False):
    g, m = t.plan, A.code_of(t.plan); log = came(g)
    if not log: return t.say("I haven't seen any payments yet. Tell me when money lands and I'll keep track.")
    if month:
        by = {}
        for x in log: by[x["t"][:7]] = by.get(x["t"][:7], 0) + x["amount"]
        k = max(by, key=by.get); return t.say(f"Your best month so far is {calendar.month_name[int(k[5:])]} {k[:4]}, with {show(by[k], m)}." + (f" The slowest was {calendar.month_name[int(min(by, key=by.get)[5:])]} {min(by, key=by.get)[:4]}, with {show(min(by.values()), m)}." if len(by) > 1 else ""))
    x = max(log, key=lambda x: x["amount"]); t.say(f"Your biggest payment so far is {show(x['amount'], m)}, on {A.long(x['t'])}" + (f", in {x['via']}" if x.get("via") else "") + f". An average one is about {show(near(sum(y['amount'] for y in log) / len(log)), m)}.")
def usual(t):
    r = rhythm(t.plan, t.today)
    if not r: return t.say("I need to see money land on at least four different days before I can spot a pattern. Keep telling me when it comes.")
    t.say(f"Money has been reaching you about every {gap(r['every']) if r['every'] > 1 else 'day'}. The last one was on {A.long(r['last'])}, so the next could come " + (f"around {A.long(r['next'])}." if r["next"] > t.today else "any day now.") + (" That's a guess from your past payments, not a promise." if r["steady"] else " Your gaps vary a lot, so don't lean on that date."))
def track(t):
    g, m = t.plan, A.code_of(t.plan); p = ahead(g, t.today); k = rate(g, t.today); l = learned(g, t.today)
    if not p["need"]: return t.show(A.outlook(g, t.today))
    head = "" if not p["date"] else "Yes. " if days(p["date"], g["by"]) >= 0 and (k is None or k >= p["keep"] - .03) else "A little behind. " if k is not None and k < p["keep"] - .03 else f"Later than the {A.long(g['by'])} you wanted. "
    n = [x for x in notes(g, t.today) if x["k"] in ("rate", "real")]; body = "\n\n".join(x["text"] for x in n) or (f"You've put aside {pct(k)}% of what came in lately and the plan needs {pct(p['keep'])}%. " if k is not None else "") + A.outlook(g, t.today)
    t.show(head + A.progress(g) + "\n\n" + body, [[(x["do"]["t"], x["do"]["d"])] for x in n if x.get("do")])
def advice(t):
    g, m = t.plan, A.code_of(t.plan); w = next(iter(t.state.get("wait", [])[-1:]), None)
    if w: return t.say(f"Start with the {show(w['car'], m)} from your last payment. Move it before you spend anything else.", [[(f"I've moved {show(w['car'], m)}", "did:" + w["id"])], [("Not this time", "skip:" + w["id"])]])
    n = notes(g, t.today)
    if not n: return t.say(A.outlook(g, t.today))
    x = next((x for k in ("real", "rate", "faster", "next") for x in n if x["k"] == k), n[0]); t.say("Here's the one thing I'd look at. " + x["text"], [[(x["do"]["t"], x["do"]["d"])]] if x.get("do") else None)
def compare(t, found):
    g, m, mine = t.plan, A.code_of(t.plan), []
    for v, cur in found[:4]:
        r = dict(rate=1) if not cur or cur == m else rates.rate(cur, m)
        if not r: return t.say("I can't get today's rate for one of those. Give me both prices in " + m + ".")
        mine.append(round(v * r["rate"] * 100))
    p = ahead(g, t.today)
    if not p["need"]: return t.say(f"You already have the money for {A.the(g)}, so that's up to you.")
    lines = []
    for c in sorted(mine): d = A.sums(g, t.today, extra=c)[0]["delay"]; lines.append(f"{show(c, m)}: " + ("fits in an average month's free money" if c <= p["month"] * p["free"] else "more than an average month's free money") + ", or " + (f"pushes {A.the(g)} more than four years away" if d is None else "no delay" if d < 1 else f"{gap(d)} later") + " if it comes from your savings.")
    t.say("\n\n".join(lines))
def together(t, found):
    """Several payments in one message, added up in the plan's own currency. None when a rate is missing."""
    mine, kinds = A.code_of(t.plan), {c or A.code_of(t.plan) for _, c in found}
    if len(kinds) == 1: k = kinds.pop(); total = sum(v for v, _ in found); t.about = " + ".join(show(v * 100, k) for v, _ in found) + f" is {show(total * 100, k)}.\n\n"; kept = t.about; c = t.one([(total, k if k != mine else None)], "landed"); t.about = kept[:-2] + " " + t.about if c and t.about != kept else t.about; return c
    parts, total = [], 0
    for v, c in found:
        r = dict(rate=1) if not c or c == mine else rates.rate(c, mine)
        if not r: t.say(f"I can't get today's rate for {c}, so send me those one at a time."); return None
        x = round(v * r["rate"] * 100); total += x; parts.append(show(x, mine) if not c or c == mine else f"{show(v * 100, c)} (about {show(x, mine)})")
    t.about = " + ".join(parts) + f" is about {show(total, mine)}.\n\n"; return total

# ---- Reading the question
PAST = {d.lower(): i for i, d in enumerate(calendar.day_name)}
def landed_on(text, today):
    """The day money really landed, when they say so: 'yesterday', 'on Monday', '3 days ago', '20 December'. None means today."""
    s = text.lower()
    if "day before yesterday" in s: return today - timedelta(days=2)
    if "yesterday" in s: return today - timedelta(days=1)
    if x := re.search(r"\b(\d{1,2}|two|three|four|five|six|a) (day|week)s? ago\b", s): n = int(x[1]) if x[1].isdigit() else ["a", "", "two", "three", "four", "five", "six"].index(x[1]) or 1; return today - timedelta(days=n * (7 if x[2] == "week" else 1))
    if x := re.search(r"\b(last |on |this )(" + "|".join(PAST) + r")\b", s): n = (today.weekday() - PAST[x[2]]) % 7; return today - timedelta(days=n or 7 * (x[1] == "last ")) if n or x[1] == "last " else None
    if x := re.search(rf"\bon (?:the )?(\d\d?)(?:st|nd|rd|th)? (?:of )?({words._mon})\b", s) or re.search(rf"\bon ({words._mon}) (\d\d?)(?:st|nd|rd|th)?\b", s):
        a, b = (x[1], x[2]) if x[1].isdigit() else (x[2], x[1])
        try: d = date(today.year, words.MONTHS[b], int(a)); return d if d <= today else d.replace(year=d.year - 1)
        except ValueError: return None
R = lambda p: re.compile(p, re.I)
SMALL = R(r"\W*(thanks?( you| u)?|thx|ok(ay)?|cool|nice( one)?|great|awesome|perfect|alright|good (morning|afternoon|evening|night|day)|well done|love (it|this)|lol)( (so much|a lot|tenpiece|bro|boss|man|dear))?\W*")
RISKY = R(r"\b(loans?|invest(ing|ment|ments)?|stocks|shares|forex|trading|bet(ting)?|gambl\w+|crypto|bitcoin)\b"); ASKING = R(r"\b(should|can|could|is it|good idea|worth|advice|safe)\b")
LOST = R(r"\b(lost my (job|gig|client|work)|got (fired|sacked)|laid off|(i'?m|i am) (so |very |completely |flat )?broke)\b")
DRY = R(r"\b(no (money|income|work|payments?)|nothing|don'?t (get|make|earn|receive)|not (get|be) paid|without (money|income|work|pay))\b.*?\b(?P<n>\d{1,2}|an?|one|two|three|four|five|six) (?P<unit>week|month)s?\b")
WHY = R(r"^\W*(but )?why\b|\bhow (did|do|does) (you|it|this|tenpiece) (get|work|calculate|know|come|decide|figure)|\bexplain\b|\bwhere (did|does) .*\b(come|get)\b"); FAST = R(r"\b(faster|sooner|quicker|quickly|earlier|speed (it |this )?up)\b(?! (this|in the) (year|month|week))")
FUTURE = R(r"\bhow much (will|would|should|can|could) i (have|save|put aside|get)\b"); EARN = R(r"\b(need|have|must|should|ought)( i)?( to)? (make|earn|bring in)\b|\bmust i (make|earn)\b")
WANT = R(r"\b(what if|think i can|if i (want|need)|can i|could i|possible|need|must|have to|how about|is it)\b"); STOP = R(r"\b(stop|pause|skip|quit|take a break from) (saving|putting)\b(?!.*\b(remind|messag))"); HARD = R(r"\b(can'?t|cannot|don'?t think i can|won'?t be able to|unable to|not able to) (save|put (anything|any|money) aside)\b|\b(things|money|it)( is|'s| are)? (really |very |so |a bit )?tight\b|\btired of being broke\b|\b(didn'?t|did not|haven'?t|have not) (get|got|gotten|been) paid (at all )?this month\b"); MONTHLY = R(r"\b(per|every|each|a|this) month\b|\bmonthly\b|/ ?month")
SAVE = R(r"\bhow much (should|must|do|can|could) i\b.*\b(save|put aside|set aside|keep|put away)\b"); SPEND = R(r"\bhow much (can|could|may|should|do|have) i\b.*\bspend\b|\bhow much\b.*\bfree\b|\b(what|how much) ?(can|'?s)?\b.*\b(free|left) to spend\b")
TALLY = R(r"\bhow much\b.*\b(save|saved|put aside|set aside|make|made|earn|earned|got|get|received?|come in|came in|entered|landed|spend)\b|\b(show|what) .*\b(earnings|income|savings)\b|\bwhat (did|have) i (make|made|earn|earned|get)\b"); BIG = R(r"\b(biggest|largest|highest|best|slowest|average)\b.*\b(payments?|amount|month|pay)\b")
NEXT = R(r"\bnext (payment|pay|money|alert)\b|\bget paid next\b|\bhow often\b|\bwhen (do|will|does|should) .*\b(usually|normally|paid|pay|money (come|land))"); TRACK = R(r"\b(on track|on course|doing (well|good|okay|ok|fine)|behind|realistic|am i (good|okay|ok|fine))\b")
ADVICE = R(r"\b(advi[cs]e|what (should|do|can|must) i do|what (next|now)|any tips?|help me (save|plan)|suggest(ion|ions)?|what do you think)\b"); FOLLOW = R(r"^\W*(and|what about|how about|or|what of|then)\b")
BILL = R(r"\bmy (rent|bills?|fees|transport|data|food|feeding|light|electricity)\b.*\b(went up|gone up|(is |are )?going up|goes up|increas(ed|es|ing)|will be|is now|are now|now costs?|went down|dropped|reduced)\b")
JOINED = R(r"\s*(,|and|plus|\+|&|then|also)[\s,]*(also |another |got |i got |then )?"); UNSUM = R(r"\b(but|spent|bought|lost|owe|owing|gave|sent (it|out)|minus|instead|out of|is for|was for|is|are|goes?|going|left|from my savings|paid for|used|remaining|supposed|not|didn'?t)\b"); KEPT = R(r"\b(moved|saved|put aside|set aside|kept|put away)\b")
DATES = R(rf"\b\d{{4}}-\d\d?-\d\d?\b|\b\d\d?[/.]\d\d?[/.]\d{{4}}\b|\b(\d\d?(st|nd|rd|th)? (of )?)?({words._mon})\b( \d\d?(st|nd|rd|th)?\b(?!\d))?(,? \d{{4}}\b)?|\b(by|in) 20\d\d\b|\b\d{{1,3}} (day|week|month|year)s?\b")
NUM = dict(a=1, an=1, one=1, two=2, three=3, four=4, five=5, six=6)

def hear(t, text, kind, found):
    """Answers what it can and says whether it did. Anything left goes through the ordinary rules."""
    if kind in ("undo", "forget", "help", "mute", "wake", "new", "web", "wallet"): return False
    if kind in ("landed", "saved") and re.match(r"\W*(so |and |please )?(how|what|when|show|did|which)\b", text, re.I) and not words.amounts(DATES.sub(" ", text)): kind, found = "unsure", []
    if found and kind not in ("landed", "saved") and DATES.search(text): found = words.amounts(DATES.sub(" ", text))   # the numbers in a date are not money
    s, today, ask, topic = text.strip(), t.today, t.state.get("ask"), t.state.get("topic"); n = re.search(r"(?<![\d.])(\d{1,3})\s?(%|per ?cent\b)", s)
    if ask and ask != "landed" and found: return False   # they are answering my question
    def go(f, *a): t.state.pop("ask", None); t.state.pop("topic", None); f(t, *a); return True
    if ask == "must" or not s: return False
    if kind in ("landed", "saved") or ask == "landed":
        t.on = landed_on(s, today); spots = [m for m in words.MONEY.finditer(s) if words.amounts(m[0])]
        if kind in ("landed", "saved") and len(found) == 2 and len(spots) == 2 and (k := KEPT.search(s)) and re.search(r"\b(got|received?|landed|paid|made|came|earned|entered)\b", s, re.I):
            i = 0 if k.end() <= spots[0].start() else 1; car, all_ = found[i], found[1 - i]; m = A.code_of(t.plan)
            if {car[1] or m, all_[1] or m} == {m} and car[0] <= all_[0]: t.state.pop("ask", None); t.put(round(car[0] * 100), round(all_[0] * 100)); return True
        if len(found) > 1 and len(found) == len(spots) and not UNSUM.search(s) and not re.search(r"\bor\b", s, re.I) and re.search(r"\b(and|plus|also|then)\b|[+&,]", s[spots[0].end():spots[-1].start()], re.I):
            c = together(t, found)
            if c: t.state.pop("ask", None); t.landed(c)
            return True
        return False
    if not found:
        if kind == "unsure" and SMALL.fullmatch(s): return go(lambda t: t.say("Anytime. Tell me when money lands." if re.search("than|thx", s, re.I) else "Good! I'm here when money lands, or before you buy something."))
        if LOST.search(s): return go(trouble)
    if RISKY.search(s) and ASKING.search(s) and kind not in ("spent", "took"):
        p = ahead(t.plan, today); return go(lambda t: t.say("I can't tell you whether that's a good idea. I only plan the money you already make. " + (f"What I can say is that {A.the(t.plan)} still needs {show(p['need'], A.code_of(t.plan))}, and money you could lose shouldn't come from that or from your must-pays." if p["need"] else "Keep your must-pays out of anything you could lose.")))
    if BILL.search(s) and found and not re.search(r"must[- ]?pay", s, re.I):
        m = A.code_of(t.plan)
        if len(found) == 2 and re.search(r"\bfrom\b.*\bto\b", s, re.I) and all((c or m) == m for _, c in found): return go(lambda t: t.alter("must", max(0, t.plan["must"] + round((found[1][0] - found[0][0]) * 100))))
        t.state.pop("topic", None); t.state["ask"] = "must"; t.say(f"Okay. Your must-pays are {show(t.plan['must'], m)} a month in the plan, for everything together. What's the new total?"); return True
    d = None if found else words.when(s, today)
    if (x := DRY.search(s)) and (re.search(r"\b(if|happens?|suppose|say)\b", s, re.I) or kind == "whatif"): return go(dry, int(x["n"]) if x["n"].isdigit() else NUM[x["n"].lower()], x["unit"].lower())
    if not found and (STOP.search(s) or HARD.search(s)):
        x = re.search(r"\b(\d{1,2}|an?|one|two|three|four|five|six) months?\b", s, re.I); return go(pause, max(1, min(36, int(x[1]) if x[1].isdigit() else NUM[x[1].lower()])) if x else 1, not STOP.search(s))
    if WHY.search(s): return go(why)
    if len(found) > 1 and re.search(r"\bor\b", s, re.I) and (kind in ("buy", "unsure", "price") or re.search(r"\bwhich\b", s, re.I)): return go(compare, found)
    if len(found) == 1 and kind in ("whatif", "unsure", "landed", "later") and MONTHLY.search(s) and re.search(r"\b(if|say|suppose)\b", s, re.I):
        c = t.one(found, "landed"); return go(income, c) if c else True
    if found:
        if FOLLOW.search(s) and topic in ("buy", "whatif") and kind in ("unsure", "amount") and len(found) == 1:
            c = t.one(found, "buy" if topic == "buy" else "landed")
            if c: t.buy(c) if topic == "buy" else t.landed(c, True); t.state["topic"] = topic
            return True
        return False
    if n: return go(percent, int(n[1])) if topic != "x" else False
    if FUTURE.search(s) and d and not re.search(r"\b(should|need|must)\b", s, re.I): return go(forecast, d)
    if d and kind != "by" and (WANT.search(s) or EARN.search(s) or FOLLOW.search(s) and topic == "by"): t.state.pop("ask", None); by_date(t, d, bool(EARN.search(s) or re.search(r"\b(make|earn)\b", s, re.I))); return True
    if FAST.search(s): return go(faster)
    if SPEND.search(s): return go(spendable, "week" in s.lower())
    if EARN.search(s): return go(monthly, True)
    if SAVE.search(s): return go(monthly)
    if BIG.search(s): return go(biggest, bool(re.search(r"\bmonth\b", s, re.I)))
    if NEXT.search(s): return go(usual)
    if (span := between(s, today)) and not (kind == "made" and span[2] == "This year") and (TALLY.search(s) or FOLLOW.search(s) and topic == "tally"): t.state.pop("ask", None); tally(t, span); t.state["topic"] = "tally"; return True
    if TRACK.search(s): return go(track)
    if ADVICE.search(s): return go(advice)
    return False

# ---- Typing in a hurry
QUICK = dict(u="you", ur="your", r="are", hw="how", wat="what", wht="what", wats="what's", dat="that", dis="this", abt="about", cn="can", shud="should", shld="should", wen="when", wnt="want", mch="much", mony="money", wil="will", pls="please", plz="please", tmrw="tomorrow", yday="yesterday", yest="yesterday", im="i'm", cant="can't", dont="don't")
quick = lambda text: words.digits(re.sub(r"[A-Za-z']+", lambda m: QUICK.get(m[0].lower(), m[0]), re.sub(r"(?<=\d) ?per ?cent\b", "%", text, flags=re.I)))
KNOWN = "should could would receive received landed entered yesterday tomorrow money payment biggest average month months week weeks faster sooner quicker spend spent saved saving savings aside track progress advice explain salary earned going doing much what when how buy afford suggest realistic normally usually another happens nothing".split()
def closer(text):
    """The same message with likely typing mistakes put right, or None. Only tried after nothing else made sense."""
    fix = lambda m: m[0] if len(m[0]) < 4 or m[0].lower() in KNOWN else (get_close_matches(m[0].lower(), KNOWN, 1, .78) or [m[0]])[0]
    out = re.sub(r"[A-Za-z']+", fix, text); return out if out.lower() != text.lower() else None

# ---- Changing the plan with one tap
def change(t, what):
    """'keep:45', 'keep:auto', 'by:2027-06-30' or 'real:yes'. Always offers the way back."""
    field, _, v = what.partition(":"); g = t.plan; old = "auto" if g.get("keep") is None else str(pct(g["keep"]))
    if field == "keep" and (re.fullmatch(r"auto|[1-9]\d?", v) or v == "100" and room(ahead(g, t.today)) == 100): t.edit(lambda g: g.update(keep=None if v == "auto" else int(v) / 100)); back = ("Go back to " + ("the suggested amount" if old == "auto" else old + "%"), "set:keep:" + old); said = f"Done. It's {pct(ahead(t.plan, t.today)['keep'])}% now. "
    elif field == "by" and re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        try: d = date.fromisoformat(v)
        except ValueError: return
        if not t.today < d < t.today + timedelta(days=365 * 30): return t.say("That date has passed. Pick another one.")
        back = (f"Go back to {A.long(g['by'])}", "set:by:" + g["by"]); t.edit(lambda g: g.update(by=v, keep=None)); said = f"Done. You want it by {A.long(d)} now. "
    elif field == "real" and v == "yes" and (l := learned(g, t.today)):
        back = ("Go back to my own guess", f"set:guess:{g['slow']}-{g['good']}-{old}"); t.edit(lambda g: g.update(slow=l["slow"], good=max(1, l["good"]), keep=None)); m = A.code_of(g); said = f"Done. The plan now uses {show(l['slow'], m)} for a slow month and {show(l['good'], m)} for a good one. "
    elif field == "guess" and (x := re.fullmatch(r"(\d{1,15})-(\d{1,15})-(auto|\d{1,3})", v)) and int(x[2]) > 0: t.edit(lambda g: g.update(slow=min(int(x[1]), int(x[2])), good=int(x[2]), keep=None if x[3] == "auto" else int(x[3]) / 100)); back = None; said = "Okay, your own numbers are back. "
    else: return t.say("That button is too old. Ask me again.")
    t.show(said + A.outlook(t.plan, t.today), [[back]] if back else None)
