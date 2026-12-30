"""What the future you says on the phone. The words are ours; every amount, date and number of days comes from planner.py.
'a' is always the first voice. 'b', when there is one, is the other you."""
import re
from datetime import date
import lives, words
from lives import named
from words import show
A = B = L = None   # the agent and the brain, filled in when the agent starts
long = lambda d: A.long(d)
month = lambda d: f"{date.fromisoformat(d):%B}"
gap = lambda n: B.gap(n)
# What it looks like to have the thing, and to be without it a while longer
SCENES = [(r"\b(car|suv|jeep|sedan|truck|van)\b", "I'm sitting in it right now.", "I was still begging people for lifts", "Mind the paint."), (r"\b(motorbike|motorcycle|scooter|bike|bicycle)\b", "I'm on it right now.", "I was still walking", "Wear the helmet."),
    (r"\b(laptop|macbook|computer|pc)\b", "I'm typing on it right now.", "I was still on the old one, waiting for it to load", "Back it up this time."), (r"\b(phone|iphone|samsung|pixel)\b", "I'm calling you on it.", "I was still on the cracked one", "Get a case."),
    (r"\b(house|flat|apartment|home|land|plot|rent)\b", "I've got the keys in my hand.", "I was still packing boxes in my head", "Bring a mop."), (r"\b(wedding|ring)\b", "Everything is paid for.", "we were still counting chairs", "Practise the dance."),
    (r"\b(trip|holiday|vacation|visa|flight|travel)\b", "My bag is packed.", "my bag was still empty", "Pack light."), (r"\b(school|degree|fees|tuition|course|masters?|university)\b", "It's paid. All of it.", "I was still waiting to start", "Go to the lectures.")]
def scene(g):
    for rule, here, without, bye in SCENES:
        if re.search(rule, g["what"], re.I): return here, without, bye
    return "It's mine. All paid for.", "I was still waiting for it", "It was worth it."
def missed(g, a, b):
    """Something real that falls between the two dates."""
    a, b = date.fromisoformat(a), date.fromisoformat(b); _, without, _ = scene(g)
    for y in range(a.year, b.year + 1):
        if a <= date(y, 12, 25) < b: return f"So that Christmas, {without}."
    for y in range(a.year + 1, b.year + 1):
        if a < date(y, 1, 1) <= b: return f"So on New Year's Day, {without}."
    if a <= date.fromisoformat(g["by"]) < b: return f"You wanted it by {long(g['by'])}. I missed that."
    return f"All that time, {without}."
def make(kind, g, who, lines, **more): return dict(kind=kind, goal=A.bare(g), who=who, lines=[dict(w=w, t=re.sub(r"\s+", " ", t).strip()) for w, t in lines if t], **more)
def person(k, day, tag="", **more): return dict(k=k, day=day, tag=tag, **more)

def first(g, today):
    """The first ring: the day you will get it, from the one who is already there."""
    p, _ = A.sums(g, today); m = A.code_of(g); t = A.the(g)
    if not p["need"] or not p["date"]: return None
    share = round(p["keep"] * 100); low, high = B.near(g["slow"] * p["keep"]), B.near(g["good"] * p["keep"]); here, _, bye = scene(g); late = B.days(g["by"], p["date"])
    return make("first", g, [person("a", p["date"])], [("a", f"Hello? It's you. I'm calling from {long(p['date'])}. I've got {t}. {here}"),
        ("a", f"I know that's {gap(late)} later than you wanted. But this one is real, and nobody went hungry for it." if late > 0 else ""),
        ("a", f"Here's all I did. Every time money landed, I moved {share}% of it before I touched anything." + (f" In a slow month that was about {show(low, m)}. In a good one, about {show(high, m)}." if low != high else f" That's about {show(low, m)} a month.")),
        ("a", "So tell me when money lands, and I'll tell you what to move. And before you buy something big, ask me. I'll bring the other one of us."), ("a", f"See you in {month(p['date'])}. {bye}")])

def choice(g, what, cost, today, k):
    """Both of you on the line: the one who left it, and the one who bought it."""
    p, _ = A.sums(g, today, extra=cost); m = A.code_of(g); t, it = A.the(g), named(what)
    if not p["need"] or not p["date"]: return None
    here, _, bye = scene(g); share = p["keep"]; have = A.saved(g); spare = B.near(p["month"] * p["free"]); fits = cost <= p["month"] * p["free"]; need = bool(lives.SERIOUS.search(what)); d = p["delay"]
    no, yes = [lives.start(g, what, cost, s, today, share) for s in ("without", "with")]; one, two = lives.visit(g, [dict(no, maybe=True), dict(yes, maybe=True)], today); a, b = one["date"], two["date"]; wait = B.days(a, b) if b else None
    who = [person("a", a, f"left {it}", home=one["home"]), person("b", b, f"bought {it}", home=two["home"])]; nice = f"With the very nice {what}." if what else "Worth it? Ask me later."
    money = f"If it fits in this month's free money, pay from that. You have about {show(spare, m)} free in an average month, and then nothing moves at all." if fits else f"It's more than the {show(spare, m)} an average month leaves you to spend, so it would come out of {t}." if spare > 0 else f"There's nothing free to spend in the plan, so it would come out of {t}."
    if need: lines = [("a", f"Hey, it's you. {long(a)}. I've got {t}."), ("b", f"It's you here too. I'm the one who paid for {it}."), ("a", "Tell them it's fine."), ("b", f"It's fine. {t[0].upper() + t[1:]} came on {long(b)}. {gap(wait)} later, that's all it cost us. I'd do it again." if b else f"It's fine. {t[0].upper() + t[1:]} takes a lot longer now, but some things come first."), ("a", "If you need it, get it. That's what money is for. We still get there.")]
    elif not b: lines = [("a", f"Hey, it's you. It's {long(a)} and I've got {t}. {here}"), ("b", f"It's you as well. I'm the one who bought {it}."), ("a", "And your date?"), ("b", "I don't have one yet. It's more than four years away."), ("a", money), ("b", "Listen to them. Please.")]
    elif wait < 1: lines = [("a", f"Hey, it's you. It's {long(a)} and I've got {t}."), ("b", f"Same. I bought {it}, and it's {long(b)} here too."), ("a", "So there's nothing to argue about?"), ("b", "Nothing. Buy it."), ("a", "First time we've ever agreed.")]
    else: lines = [("a", f"Hey, it's you. It's {long(a)} and I've got {t}. {here}"), ("b", f"Hello? Yes, it's you here as well. I'm the one who bought {it}."), ("a", "Tell them your date."), ("b", f"{long(b)}. {gap(wait)} later. {missed(g, a, b)}" if wait >= 5 else f"{long(b)}. {gap(wait)} later. Honestly, I barely noticed."), ("a", nice if wait >= 5 else "That's nothing."), ("b", nice if wait >= 5 else "That's what I'm saying."),
        ("a", (f"There's only {show(have, m)} put aside for {t}, so {it} would take all of it and more." if have > 0 else f"Nothing is put aside for {t} yet, so {it} would go first and {t} would wait.") if cost > have and not fits else money), ("b", "And if you still want it, buy it. I'm not sorry. I'm just later." if wait < 60 else f"I still got here. But {gap(wait)} is a long time to wait for one {what or 'thing'}."), ("a", f"It's your money and your call. See you in {month(a)}. Or {month(b)}." if month(a) != month(b) else f"It's your money and your call. See you in {month(a)}, one way or the other.")]
    rows = [[("I'll leave it", "pick:no:" + k)]] + ([[(f"I'm taking {show(cost, m)} from my savings", "pick:yes:" + k)]] if cost <= have else []) + ([[("I'll pay from free money", "pick:free:" + k)]] if fits else [])
    if need and len(rows) > 1: rows.append(rows.pop(0))   # never push someone to go without their medicine
    return make("choice", g, who, lines, wait=wait, cost=show(cost, m), what=what, ask=[[dict(t=x, d=d) for x, d in r] for r in rows])

def down(v): n = 10 ** max(0, len(str(int(v))) - 2); return int(v // n) * n   # two figures, never rounded up
def monthend(g, today):
    """You, from the day this month's money runs out, or from the end of the month if it lasts."""
    m = A.code_of(g); a, b = L.month_of(today); i, o, k = L.earned(g, a, b), L.spent(g, a, b), L.by_kind(g, a, b); live = L.left(g) - L.aside(g); p, r = L.pace(g, today), L.runs(g, today)
    if not g["log"] and not L.outs(g): return None
    end = words._on(today.replace(day=1), 1) - L.timedelta(days=1)
    if (end - today).days < 3: end = words._on(today.replace(day=1), 2) - L.timedelta(days=1)
    days = (end - today).days; big = f" Most of it went on {L.NAMES[k[0][0]].lower()}, {show(k[0][1], m)}." if len(k) > 1 and k[0][0] != "other" else ""
    sums = f"By {long(today)}, you'd earned {show(i, m)} in {today:%B} and spent {show(o, m)}.{big}" if i or o else ""; rest = "I haven't counted big ones that come once in a while, like rent and school fees, so keep those in mind."
    if live <= 0: return make("month", g, [person("a", end.isoformat(), "wants to know what's really left", what="money")], [("a", f"Hey, it's you, calling from {long(end)}. {sums}"), ("a", "By what you've told me, there's nothing left to live on today. If that's wrong, tell me how much you have and I'll count from there."), ("a", "If it's right, look after food, rent and bills first when the next money lands. Everything else can wait.")])
    if r and r <= end: return make("month", g, [person("a", r.isoformat(), "ran out of money that day", what="money")], [("a", f"Hey, it's you, calling from {long(r)}. The money is finished."), ("a", sums), ("a", f"You were spending about {show(B.near(p), m)} a day, and I just carried on. {rest}"),
        ("a", f"Keep it under {show(down(live / days), m)} a day and it lasts to {long(end)}." if live / days >= p / 4 else f"There isn't enough here to stretch to {long(end)}, so the next money that lands matters most. Food, rent and bills first."), ("a", f"And if anything lands before then, my day moves too. You have {gap((r - today).days)} that I don't." if r > today else "Tell me the moment anything lands.")])
    if p: return make("month", g, [person("a", end.isoformat(), "made it to the end of the month", what="money")], [("a", f"Hey, it's you, calling from {long(end)}. We made it, with about {show(B.near(max(0, live - p * days)), m)} left."), ("a", sums), ("a", f"That's if you keep spending about {show(B.near(p), m)} a day, the way you have been, and nothing else comes in. {rest}"), ("a", "So you're doing fine. Keep telling me what you spend.")])
    return make("month", g, [person("a", end.isoformat(), "doesn't know how it ends yet", what="money")], [("a", f"Hey, it's you, calling from {long(end)}."), ("a", sums), ("a", "I can't tell you how it ends yet, because I only know a little. Tell me what you spend every day, even the small ones."), ("a", "After a few days I can tell you whether the money lasts, and if it doesn't, the day it runs out.")])
def purse(g, what, cost, today, k):
    """Both of you again, when nobody is saving for anything: how long the money lasts with the thing and without it."""
    one, two = L.runs(g, today), L.runs(g, today, cost); it = named(what); m = A.code_of(g)
    if not one or not two or two >= one: return None
    wait = (one - two).days; need = bool(lives.SERIOUS.search(what or "")); day = f"{gap(wait)} earlier"
    lines = [("a", f"Hey, it's you. I left {it}. My money lasts until {long(one)}."), ("b", f"It's you here too. I paid for {it}. Mine {'was finished the same day' if two <= today else 'is finished on ' + long(two)}."), ("a", "Tell them it's fine." if need else f"That's {day}."),
        ("b", f"It's fine. It's {day}, and some things come first." if need else "It is. But I do like it."), ("a", f"That's if nothing else lands before then. {'If you need it, get it.' if need else 'It is your money and your call.'}")]
    rows = [[("I'll leave it", "leave:" + k)], [(f"I'm paying {show(cost, m)} for it", "bought:" + k)]]
    if need: rows.reverse()
    return make("purse", g, [person("a", one.isoformat(), f"left {it}", what="money"), person("b", two.isoformat(), f"paid for {it}", what=what or "money")], lines, wait=wait, cost=show(cost, m), what=what, asks="Which one do you want to be?", ask=[[dict(t=x, d=d) for x, d in r] for r in rows])

def payday(g, cents, today, others=(), wait=()):
    """Money landed: the future you is quicker than you are."""
    p, s = A.sums(g, today, cents); m = A.code_of(g)
    if not p["need"] or not p["date"] or not s["car"]: return None
    who, lines = [person("a", p["date"])], [("a", f"It's you, {long(p['date'])}. {show(cents, m)} just landed. Move {show(s['car'], m)} for {A.the(g)} now, before anything else." + (f" And {show(s['more'], m)} for {A.goals.the(g['next'][0])}, because {A.the(g)} is nearly full." if s.get("more") else "")), ("a", (f"Keep {show(s['must'], m)} for must-pays. " if s["must"] else "") + (f"The other {show(s['free'], m)} is yours. Spend it, I never missed it." if s["free"] else "There's nothing spare in this one. The next one will be kinder."))]
    if others and (d := lives.visit(g, [others[-1]], today, wait)[0])["log"]:
        l = others[-1]; x = d["log"][-1]; who.append(person("b", d["date"], ("bought " if l["side"] == "with" else "left ") + named(l["what"]), home=d["home"]))
        lines.append(("b", f"It landed here too. I'm the one who {'bought' if l['side'] == 'with' else 'left'} {named(l['what'])}, and I've already moved my {show(x['car'], m)}."))
    return make("payday", g, who, lines + [("a", "Go on. It takes a minute.")])

def order(a, b, i, p, q, today, rows):
    """Two goals, one lot of money. 'a' saved for the first goal first. 'b' put the other one in front."""
    t, u = A.the(a), A.the(b); one, two = p["date"], q["date"]; mine, theirs, end = p["behind"][i], q["behind"][0], p["behind"][-1]
    if not p["need"] or not q["need"] or not one or not two: return None
    up = lambda s: s[0].upper() + s[1:]; day = lambda d: A.long(d) if d else ""; after = lambda x, y: "the same day as yours" if x == y else f"{gap(abs(B.days(x, y)))} {'after' if y > x else 'before'} yours"
    ok = lambda *w: all(d and d <= by for d, by in w); aok, bok = ok((one, a["by"]), (mine, b["by"])), ok((two, b["by"]), (theirs, a["by"])); scene_a, scene_b = scene(a), scene(b)
    lines = [("a", f"Hey, it's you. It's {day(one)} and I've got {t}. {scene_a[0]}"), ("b", f"It's you here too. For me it's {day(two)}, and I've got {u}. {scene_b[0]}"), ("a", f"So you put {u} first. What about {t}?"),
        ("b", f"{up(t)} comes on {day(theirs)}. That's {after(one, theirs)}." if theirs else f"{up(t)} is still more than four years away for me."), ("b", f"And when do you get {u}?"), ("a", f"{day(mine)}. That's {after(two, mine)}." if mine else "Not for more than four years.")]
    if len(a["next"]) == 1 and end: lines += [("b", "Wait. So we both finish on the same day?"), ("a", f"Same day, {day(end)}. It's the same money. The order doesn't cost anything.")]
    elif end: lines.append(("a", f"And everything is paid for by {day(end)}, whichever way you go."))
    if bok != aok: w, g, d = ("b", b, two) if bok else ("a", a, one); lines.append((w, "But only my way gets you everything by the dates you asked for."))
    elif not aok: lines.append(("a", "Neither of us makes every date you asked for, though. Something has to wait, or cost less."))
    lines.append(("a", "So pick the one you want to be holding while you wait."))
    return make("order", a, [person("a", one, f"got {t} first", what=a["what"]), person("b", two, f"got {u} first", what=b["what"])], lines, title="Which one first?", asks="Both of you end up with everything. Which one do you want sooner?" if end else "Which one do you want sooner?", ask=[[dict(t=x, d=d) for x, d in r] for r in rows])

def compared(g, l, d, today):
    """How the other life stands next to yours: days between the two dates. Above zero, the other you is ahead."""
    p, _ = A.sums(g, today); mine = today.isoformat() if not p["need"] else p["date"]; theirs = today.isoformat() if d["done"] else d["date"]
    return mine, theirs, (B.days(theirs, mine) if mine and theirs else None)
def card(g, l, d, today):
    """The other you, as the page shows it."""
    m = A.code_of(g); mine, theirs, ahead = compared(g, l, d, today); moved = sum(x["car"] for x in g["log"][min(l["n"], len(g["log"])):] if x["amount"] > 0)
    text = "Has all the money already." if d["done"] else "Still more than four years away." if not theirs else "You two are on the same day." if not ahead else f"{gap(abs(ahead))} {'ahead of' if ahead > 0 else 'behind'} you." if ahead is not None else ""
    return dict(pct=max(0, min(100, int(d["saved"] / g["price"] * 100))), you=max(0, min(100, int(A.saved(g) / g["price"] * 100))), id=l["id"], title=lives.title(l), day=long(theirs) if theirs else "", text=text, ahead=ahead or 0, since=long(l["t"]), count=d["count"], put=show(d["put"], m), mine=show(moved, m), saved=show(d["saved"], m), home=d["home"], log=[f"{long(x['t'])}: {show(x['amount'], m)} landed, I moved {show(x['car'], m)}" for x in reversed(d["log"][-4:])])
def other(g, l, today, wait=()):
    """You ring the other you, to hear how it is going."""
    d = lives.visit(g, [l], today, wait)[0]; m = A.code_of(g); mine, theirs, ahead = compared(g, l, d, today); it = named(l["what"]); bought = l["side"] == "with"; t = A.the(g); moved = sum(x["car"] for x in g["log"][min(l["n"], len(g["log"])):] if x["amount"] > 0)
    lines = [("b", f"Oh, it's you! It's me, the one who {'bought' if bought else 'left'} {it}. That was {long(l['t'])}.")]
    lines.append(("b", f"{'One payment has' if d['count'] == 1 else str(d['count']) + ' payments have'} landed since then, the same as yours. I put aside {show(d['put'], m)}. You put aside {show(moved, m)}." if d["count"] else "Nothing has landed since then, so not much to tell you."))
    if d["done"]: lines.append(("b", f"And I have all the money for {t}. {'Yes, with ' + it + '.' if bought and l['what'] else ''}"))
    elif not theirs: lines.append(("b", f"{t[0].upper() + t[1:]} is still more than four years away for me."))
    elif ahead is None: lines.append(("b", f"I get {t} on {long(theirs)}. You don't have a date yet, so let's fix that."))
    elif ahead > 0: lines.append(("b", f"I get {t} on {long(theirs)}. That's {gap(ahead)} before you. " + (f"And I bought {it}. I just never skip a payday." if bought else f"That's what leaving {it} did.")))
    elif ahead < 0: lines.append(("b", f"I get {t} on {long(theirs)}, {gap(-ahead)} after you. " + (f"I do still like {it}, though." if bought and l["what"] else "So you're winning." if bought else f"You bought {it} and you're still ahead of me. How?")))
    else: lines.append(("b", f"I get {t} on {long(theirs)}, the same day as you."))
    lines.append(("b", "Move the next one the minute it lands and you'll catch me." if (ahead or 0) > 0 else "Keep going. Ring me any time.")); return make("other", g, [person("b", theirs, ("bought " if bought else "left ") + it, home=d["home"])], lines)
