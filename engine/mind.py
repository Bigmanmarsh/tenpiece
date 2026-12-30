"""Understanding someone who talks the way people talk.
A clear message ('I got 200k') never comes here: our own rules answer it at once. For everything else a model is shown the plan as our code
worked it out, and says either which of our own questions this was, or a short answer of its own. Every sentence of that answer is checked
against the plan before anyone hears it: a number or a month that isn't in there is thrown away, and so is any claim to have done something."""
import calendar, json, re
from datetime import date, timedelta
import cloud, goals, words
from words import show
A = B = L = None   # the agent and the brain, filled in when the agent starts

# What our own code can answer. Whatever changes the plan is only ever offered as a button
BOOK = """How much did I earn <period>? | How much did I spend <period>? | How much did I spend on <thing> <period>? | How much did I spend on <thing>? | Where did my money go <period>? | How much did I earn and spend <period>? | How much do I have left? | How much can I spend? | How long will my money last? | Who pays me the most? | What is my biggest payment? | Can I buy <thing> for <amount>? | How am I doing? | Call me from the end of the month"""
WRITE = "I spent <amount> on <thing> | I spent <amount> | I got <amount> from <thing> | I got <amount> | I have <amount> left | Undo"
ASKS = """I got <amount> | I got <amount> and <amount> | Can I buy <thing> for <amount>? | What if I get <amount>? | What if I make <amount> a month? | What if I save <number>%? | What if no money comes for <number> months? | What if I stop saving for <number> months?
When will I get it? | How much is left? | How can I get it sooner? | Can I get it by <date>? | How much will I have by <date>? | How much should I save each month? | How much can I spend? | Why so much? | How am I doing? | Am I on track? | What should I do?
How much came in this week? | How much came in last month? | What is my biggest payment? | When do I usually get paid? | How much have I made this year? | I lost my job | Call me from the future | I also want to save for <thing> | I also want to save for <thing> for <amount> by <date>"""
CHANGES = "I took <amount> from my savings | My must-pays are now <amount> | A slow month is now <amount> | A good month is now <amount> | The price is now <amount> | Change my date to <date> | I want <thing> instead | Undo"
SHAPES = [s.strip() for s in re.split(r"[|\n]", BOOK + "|" + WRITE + "|" + ASKS + "|" + CHANGES) if s.strip()]
HEAD = """You are Tenpiece, an app that keeps count of what one person earns and spends, and answers their questions about it. %s You are talking with one person, often out loud. They may ramble, use slang, make mistakes, or be misheard by speech recognition.
Work out what THIS person means by their last message, then answer that and nothing else. Answer with JSON only: {"do": "...", "say": "..."}

"do" is for when the app should work something out. Pick the ONE sentence below that means what they said and fill it in, in English. Copy amounts exactly as they said them.
%s
Only when they clearly tell you something happened or changed: %s
<period> is something like: today, yesterday, this week, last week, this month, last month, in November, this year.
Leave "do" as "" when none of them is really what they meant. A near miss is worse than "".
- When they are thinking of getting or doing something for themselves (a phone, a trip, a party) and gave a price, always use "Can I buy <thing> for <amount>?".
- Lending, giving, family needs, fees and bills are not that. Leave "do" empty and tell them, in "say", what THE PLAN says that amount does: whether an average month's free money covers it, and how much later their goal comes if it comes out of what they put aside. It's their choice, so don't tell them not to.
- "I got" and "I spent" are only for things that already happened, never for plans or money they expect.
- A one-time cost never changes their must-pays.
- To write down spending, use one plain word or two for <thing>, like food, transport or rent.

"say" is what you tell them, in simple, warm, spoken English, like a good friend who is on their side.
- With a "do": one short sentence that shows you heard them. No numbers, no advice, no answer, because the app adds the answer right after it.
- Without a "do": one to three short sentences that really answer them, using THE PLAN. If they are upset, start with how they feel, then one true and hopeful thing from THE PLAN. If you need one more detail from them, ask for it.
- Use only numbers and dates written in THE PLAN or in the conversation, exactly as written and for the same thing. Never work out, round, compare or guess one. If THE PLAN doesn't say, tell them you'd need to know more.
- You cannot change, save, move or record anything yourself, so never say that you did or that something will now be different.
- Never recommend loans, investments, crypto or betting. Never invent facts about them. If you don't know, say so.
- If someone is ill, or something bad has happened, say you're sorry to hear it first, and that it matters more than the goal.
- Don't comfort them with things THE PLAN doesn't say, like a buffer or plenty of room.
- If they're annoyed with you, ask what went wrong.
- If they say you got it wrong, say sorry in a few words and answer what they said before that, properly this time.
- If it has nothing to do with money, answer kindly in one or two sentences, and don't push them back to the plan.
- Talk straight to them. Don't start with "I hear", "I get", "I understand", "It sounds like" or by repeating what they said. Say "you", never "the plan assumes".
- Don't end with offers like "let me know" or "how can I help". No lists, no markdown, no emoji, no dashes between sentences."""
def orders(g):
    """What the model is told about its job. Someone who isn't saving for anything never hears about goals."""
    if g.get("none"): return HEAD % ("", BOOK, WRITE)
    return HEAD % ("It also helps them save for something big when their money comes in bits.", BOOK + "\n" + ASKS, WRITE + " | " + CHANGES)

# ---- Messages our own rules can be trusted with
FILLER = r"(?:about|around|like|roughly|exactly|just|another)?\s*"
def _amount(s): return len(words.amounts(s)) == 1 and not re.sub(FILLER, "", words.MONEY.sub("", s), flags=re.I).strip(" .!?")
def _thing(s): return len(s.split()) <= 6 and not re.search(r"\b(but|because|so|it|is|was|will|would|don'?t|if|when|and then|for)\b", s, re.I)
def _date(s): return len(s.split()) <= 5 and bool(words.when(s, date.today()))
_ON = date(2026, 6, 15)   # a day in the middle of a year, only to see whether the words are a stretch of time
FITS = dict(period=lambda s: len(s.split()) <= 4 and bool(B.between(s, date.today()) or B.between(s, _ON)), amount=_amount, thing=_thing, date=_date, number=lambda s: bool(re.fullmatch(r"\d{1,3}|an?|one|two|three|four|five|six", s.strip(), re.I)))
flat = lambda t: re.sub(r"\s+", " ", re.sub(r"[?!\u201c\u201d\"]|\.(?!\d)", "", t.replace("\u2019", "'"))).strip().lower()
def _shape(s):
    kinds = re.findall(r"<(\w+)>", s); parts = re.split(r"<\w+>", flat(s)); return re.compile("(.{1,60}?)".join(re.escape(p) for p in parts).replace("months", "months?")), kinds
READY = [_shape(s) for s in SHAPES + ["Can I afford <thing> for <amount>?", "Can I spend <amount>?", "I received <amount>", "I got paid <amount>", "I made <amount>", "<amount>", "I saved <amount>", "I moved <amount>", "I want to buy <thing> for <amount>", "How much did I make this month?", "How much did I save this month?", "How much came in this month?", "How much is left to save?", "Thanks", "Thank you", "Okay"]]
def clear(text):
    """Whether this is exactly one of the sentences our rules are built for."""
    t = flat(text)
    for rule, kinds in READY:
        if (m := rule.fullmatch(t)) and all(FITS[k](v) for k, v in zip(kinds, m.groups())): return True
    return False

# ---- What the model is told
def facts(g, state, today, text=""):
    """The plan in plain sentences. Every number here was worked out by planner.py."""
    if g.get("none"):
        m, l = A.code_of(g), L.left(g); out = [f"Today is {today:%A} {A.long(today)}."] + L.facts(g, today) + ["They aren't saving for anything in particular."]
        for c in mentioned(g, state, text): out.append(f"About the {show(c, m)} they mentioned: " + ("they don't have that much left." if c > l else f"paying it would leave them {show(l - c, m)}" + (f", which lasts until {A.long(d)} at the rate they spend." if (d := L.runs(g, today, c)) else ".")))
        return "\n".join(out)
    m, p, t = A.code_of(g), B.ahead(g, today), A.the(g); have = A.saved(g); D = A.long; out = [f"Today is {today:%A} {D(today)}."] + L.facts(g, today) + [f"They are saving for {t}. It costs {show(g['price'], m)} and they wanted it by {D(g['by'])}.", f"Put aside so far: {show(have, m)}, which is {max(0, int(have / g['price'] * 100))}% of it. Still missing: {show(p['need'], m)}."]
    out.append(f"They make about {show(g['slow'], m)} in a slow month and {show(g['good'], m)} in a good one, so about {show(p['month'], m)} in an average month. Must-pays (rent, food, bills) take {show(g['must'], m)} a month.")
    if p["need"]:
        k = B.pct(p["keep"]); out.append(f"The plan: put aside {k}% of every payment. That's about {show(B.near(g['slow'] * p['keep']), m)} in a slow month and {show(B.near(g['good'] * p['keep']), m)} in a good one." + (f" Then {t} comes on {D(p['date'])}, about {round(B.days(p['date'], today.isoformat()) / 30.4375)} months from now." if p["date"] else f" Then {t} is still more than four years away."))
        out.append(f"After must-pays and the {k}%, an average month leaves about {show(B.spare(p), m)} free to spend.")
        for n in sorted({min(k + 10, B.room(p)), max(1, k - 10)} - {k, 0}):
            if (q := B.ahead(g, today, keep=n / 100))["date"]: out.append(f"If they put aside {n}% instead, {t} comes on {D(q['date'])}{B.moved(p['date'], q['date'])}, with about {show(B.spare(q), m)} a month free to spend.")
        if p["date"]: out.append("If they put nothing aside " + "; ".join(f"for {n} month{'s' * (n > 1)}, {t} comes around {D(date.fromisoformat(p['date']) + timedelta(days=round(n * 30.4375)))}" for n in (1, 2, 3)) + ".")
    else: out.append(f"They have all the money for {t}.")
    for n, d, h in zip(g.get("next") or [], p.get("behind") or [], goals.held(g.get("next") or [], goals.past(g))): out.append(f"After that they are saving for {goals.the(n)}: {show(n['price'], m)}, {show(h, m)} of it already there, coming " + (f"on {D(d)}." if d else "in more than four years."))
    log = [x for x in g["log"] if x["amount"] > 0][-4:]; out.append("Last payments: " + "; ".join(f"{show(x['amount'], m)} on {D(x['t'])}, {show(max(0, goals.kept(x)), m)} of it put aside" for x in reversed(log)) + "." if log else "No payment has been written down yet.")
    for w in state.get("wait", [])[-2:]: out.append(f"{show(w['amount'], m)} landed and they haven't said yet whether they moved the {show(w['car'], m)} for {t}.")
    if p["need"]:
        for c in mentioned(g, state, text):
            d = A.sums(g, today, extra=c)[0]; spare = B.spare(p)
            out.append(f"About the {show(c, m)} they mentioned: " + (f"an average month's free money covers it, and paid from there {t} doesn't move." if c <= p["month"] * p["free"] else f"it's more than the {show(spare, m)} an average month leaves free to spend.") + (" They don't have that much put aside." if c > have else f" If it comes out of what they put aside, {t} comes more than four years from now." if d["delay"] is None else f" If it comes out of what they put aside, {t} still comes on time." if d["delay"] < 1 else f" If it comes out of what they put aside, {t} comes {B.gap(d['delay'])} later, on {D(d['later'])}."))
    for l in g.get("lives") or []: out.append(f"There is another version of them they can ring from the page: {A.lives.title(l)}.")
    return "\n".join(out)
def mentioned(g, state, text):
    """The amounts they have been talking about, the newest first."""
    m = A.code_of(g); near = " ".join(x["text"] for x in state.get("talk", [])[-6:] if x["me"]) + " . " + text
    return list(dict.fromkeys(reversed([round(v * 100) for v, c in words.amounts(words.digits(B.DATES.sub(" ", near))) if c in (None, m) and (g.get("none") or round(v * 100) not in (g["price"], g["must"], g["slow"], g["good"]))])))[:3]
def meanings(g, today):
    """What each amount in the plan is about, so a real number can't be used for the wrong thing."""
    out = L.meanings(g, today)
    if g.get("none"): return out
    p = B.ahead(g, today); near = B.near
    for c, about in ((g["price"], "cost|price|goal|full|whole|worth|total|of the"), (A.saved(g), "aside|saved|savings|have|got|already"), (p["need"], "missing|left|more|still|need|remain|to go"), (g["slow"], "slow"), (g["good"], "good|best"), (p["month"], "average|month"), (g["must"], "must.pays?|rent|bills|food"), (near(g["slow"] * p["keep"]), "slow"), (near(g["good"] * p["keep"]), "good"), (B.spare(p), "free|spare|spend|left over|leaves")):
        if c: k = show(c, A.code_of(g)); out[k] = out[k] + "|" + about if k in out else about
    return out
def talk(state): return "\n".join(("Them: " if x["me"] else "You: ") + x["text"] for x in state.get("talk", [])[-6:])

# ---- Checking what it says back
UNITS = r"(?:day|week|month|year|payment|payday)s?"; SPELT = "two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty"
MONTH = re.compile(rf"\b({'|'.join(m for m in calendar.month_name if m)})\b")
CLAIM = re.compile(r"\bI(?:'ve| have)?(?: just| already| now)? (?:mov|add|chang|sav|updat|set|record|logg|remov|not|adjust|count|mark|put|writ|wrote|split|transferr)(?:ed|ted|ten|e)?\b(?! (?:sure|able|going|yet))|\b(?:is|are) now (?:updated|saved|changed|recorded)\b", re.I)
def figures(text):
    """Every number in a text, however it is written."""
    t = words.digits(text); return {round(v, 2) for v, _ in words.amounts(t)} | {round(float(n.replace(",", "")), 2) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", t) if n.strip(",")}
def stretches(text):
    """'2 weeks', 'fifty-five days', '32%': numbers together with what they count."""
    s = re.sub(r"[\u2010-\u2015-]", " ", text.lower()); s = re.sub(rf"\b({SPELT}|one)(?: (one|two|three|four|five|six|seven|eight|nine))?(?= {UNITS}\b)", lambda m: str(words.SMALL.get(m[1], 0) + words.SMALL.get(m[2] or "", 0)), s)
    return {(n.replace(",", ""), u.rstrip("s")) for n, u in re.findall(rf"(\d[\d,]*) ({UNITS})\b", s)} | {(n, "%") for n in re.findall(r"(\d+(?:\.\d+)?) ?(?:%|per ?cent)", s)}
VAGUE = re.compile(r"\b(early|mid|late|middle of|end of|start of|beginning of)\W?(" + "|".join(m for m in calendar.month_name if m) + r")\b|\b(few|couple of|several|half a|roughly a|about a|another) (more |extra )?(days?|weeks?|months?|years?)\b|\b(double|triple|half|twice|a third|a quarter)\b", re.I)
WRONG = re.compile(r"\byour (monthly |new )?(must.pays?|price|date|goal|plan|savings?|slow month|good month)[^.]{0,20} (will be|will now|are going to be|is now|are now|becomes?|goes? up|has changed|have changed)\b", re.I)
DRIFT = re.compile(r"\b(slower|faster|sooner|later|longer|earlier|delay\w*|quicker)\b", re.I)
def true(sentence, known, code, about=(), said=""):
    """Whether everything in this sentence can be found in the plan or in what they said, and means the same thing there."""
    if CLAIM.search(sentence) or WRONG.search(sentence) or re.search(r"https?:|www\.|[{}<>*#_]", sentence): return False
    if VAGUE.search(sentence) and not VAGUE.search(sentence)[0].lower() in said.lower(): return False
    if {x for x in stretches(sentence) - stretches(known) if x[0] != "1" or re.search(r"\b(later|sooner|earlier|delay|away)\b", sentence, re.I)}: return False   # 'one payday at a time' is fine
    if DRIFT.search(sentence) and not re.search(r"\d", sentence) and not DRIFT.search(said): return False   # "a bit slower" is a claim about their date too
    had = figures(known); bare = re.sub(rf"\b({SPELT}) (?={UNITS}\b)", "", sentence, flags=re.I)
    if any(v not in had for v in figures(bare)): return False
    if any(c and c != code and c not in {x for _, x in words.amounts(known)} for _, c in words.amounts(sentence)): return False
    theirs = {round(v, 2) for v, _ in words.amounts(words.digits(said))}
    for k, what in dict(about).items():
        if re.search(re.escape(k) + r"(?![\d,.]*\d)", sentence) and words.amounts(k)[0][0] not in theirs and not re.search(rf"\b({what})", sentence, re.I): return False
    return all(m in known for m in MONTH.findall(sentence) if m != "May" or re.search(r"\d\s*May|May\s*\d|(in|by|until|of) May", sentence))
def sentences(text): return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\u201c'\d₦$£€])", re.sub(r"\s+", " ", text)) if s.strip()]
PARROT = re.compile(r"(I (can )?(hear|see|get|understand)( that)? you|(It )?(sounds|seems) like you|You (sound|seem)|You.re (worried|asking|wondering|thinking|feeling))\b", re.I)
def fresh(good, state):
    """Without what it has just said to them already, or an opening that only repeats them. Never leaves nothing."""
    bare = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("\u2019", "'")).strip(); past = " ".join(bare(x["text"]) for x in state.get("talk", []) if not x["me"])
    out = [s for i, s in enumerate(good) if not (len(bare(s)) > 14 and bare(s) in past) and not (i == 0 and PARROT.match(s.replace("\u2019", "'")) and not re.search(r"\d|\?", s))]
    return out or good
def whole(checked):
    """What still makes sense once the untrue sentences are gone: everything up to the first gap, or what follows it if that can stand by itself."""
    out = []
    for i, (s, fine) in enumerate(checked):
        if fine and not (i and not checked[i - 1][1] and re.match(r"(That|This|So|It|And|Then|But|Those|These|Which|If you do|Even so|Either way)\b", s)): out.append(s)
        elif out: break
    return out
def filled(do):
    """The sentence it picked, if it really is one of ours with something sensible in the gaps."""
    t = flat(do)
    for s in SHAPES:
        rule, kinds = _shape(s)
        if (m := rule.fullmatch(t)) and all(FITS[k](v) for k, v in zip(kinds, m.groups())): return do.strip()
def read(g, state, text, today):
    """(what to do or '', what to say or '') for a message, or None when no model could be reached."""
    safe = cloud.HIDE.sub("[hidden]", cloud.plain(text))[:500]; plan = facts(g, state, today, safe); past = cloud.HIDE.sub("[hidden]", talk(state))
    said = cloud.think(orders(g), f"THE PLAN\n{plan}\n\nTHE CONVERSATION SO FAR\n{past or '(nothing yet)'}\n\nTHEIR LAST MESSAGE\n{safe}", f"THE PLAN\n(not shown to you, so use no numbers in \"say\")\n\nTHEIR LAST MESSAGE\n{safe}")
    if said is None: return None
    try: d = json.loads(re.search(r"\{.*\}", said, re.S)[0]); do, say = str(d.get("do") or "").strip()[:200], str(d.get("say") or "").strip()[:700]
    except (ValueError, TypeError, AttributeError): return None
    if do and not (filled(do) and cloud.honest(safe + " " + past, do)): do = ""
    say = re.sub(r"\s*[\u2014\u2013]\s*", ", ", say.replace("\u2011", "-").replace("\u2010", "-").replace("\u202f", " ").replace("\u00a0", " ")); known = f"{plan}\n{past}\n{safe}"; mine = safe + " . " + " ".join(x["text"] for x in state.get("talk", []) if x["me"]); about = meanings(g, today); good = whole([(s, true(s, known, A.code_of(g), about, mine)) for s in sentences(say)]); good = fresh(good, state)
    if do: good = [s for s in good[:1] if not re.search(r"\d|\?$|\b(should|stick|can't|cannot|won't|enough|afford|too much|yes|no)\b", s, re.I) and not MONTH.search(s)]
    out = ""
    for s in good[:4]:
        if out and len(out) + len(s) > 380: break   # it is read aloud, so it stays short, and never stops in the middle
        out = (out + " " + s).strip()
    return do, out[:600]
