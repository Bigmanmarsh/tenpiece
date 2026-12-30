"""The book: everything they earned and everything they spent, in their own words. This is what Tenpiece is for; saving for something comes after it.
In a plan: 'log' is what came in, 'out' is what went out, 'base' is what they had before the first line, and 'none' means they aren't saving for anything.
Plain rules read the sentence and plain sums answer the question. Nothing here guesses an amount."""
import calendar, math, re, time, uuid
from datetime import date, timedelta
import goals, rates, words
from words import show
A = B = C = None   # the agent, the brain and the calls, filled in when the agent starts
MOST = 5000
R = lambda p: re.compile(p, re.I)

# ---- What money goes on. The page has the same list
KINDS = [("food", "Food", r"food|eat\w*|ate|lunch|dinner|breakfast|snacks?|grocer\w+|provisions?|restaurants?|coffee|tea|drinks?|water|bread|rice|beans|meat|fish|chicken|eggs?|fruits?|vegetables?|pizza|burgers?|shawarma|suya|noodles|indomie|garri|market|supermarket|foodstuffs?|feeding|meals?|takeaway|soup|milk|sugar|cake|ice cream"),
    ("move", "Transport", r"transport\w*|bus|taxi|cab|uber|bolt|lyft|fuel|petrol|diesel|gas station|okada|keke|train|tram|metro|subway|fares?|parking|tolls?|flights?|car wash|mechanic|tyres?|tires?|bike|ride|tickets? to"),
    ("home", "Rent and home", r"rent|house|home|furniture|landlord|mortgage|repairs?|plumber|electrician|curtains?|mattress|cleaning|cleaner|kitchen|pots?|bedding|detergent|soap"),
    ("bills", "Bills", r"bills?|light|electric\w*|nepa|power|gas|cooking gas|water bill|insurance|tax(?:es)?|subscriptions?|netflix|spotify|dstv|gotv|tv|bank charges?|charges|fees? to the bank|generator"),
    ("data", "Data and airtime", r"data|airtime|recharge\w*|internet|wifi|wi-fi|phone bill|mobile plan|sim|topped up|top.?up"),
    ("family", "Family and giving", r"mum|mom|mother|mummy|mama|dad|father|daddy|papa|parents?|brothers?|sisters?|siblings?|sons?|daughters?|kids?|child\w*|wife|husband|family|uncle|aunt\w*|cousins?|grand\w+|nephew|niece|gifts?|presents?|church|mosque|offering|tithes?|charity|donat\w+|friends?|girlfriend|boyfriend|wedding|birthday|burial|contribution"),
    ("health", "Health", r"hospital|doctor|drugs?|medicines?|medication|pharmacy|chemist|clinic|dentist|glasses|lens\w*|eye test|lab tests?|tests?|gym|health|surgery|vitamins?|pads?"),
    ("school", "School", r"school|tuition|course|books?|textbooks?|handouts?|exams?|class\w*|lessons?|library|stationery|pens?|printing|print|photocop\w+|project|university|college|school fees"),
    ("looks", "Clothes and looks", r"clothes|cloth\w*|shoes?|sneakers|shirts?|t-shirts?|trousers|jeans|dress\w*|bags?|watch|hair\w*|barber\w*|salon|nails?|makeup|make-up|perfume|cream|jewel\w+|cap|belt|tailor|laundry"),
    ("tech", "Phones and gadgets", r"phones?|iphone\w*|samsung|laptop|computer|charger|earphones?|headphones?|earbuds|airpods|power ?bank|screen|keyboard|mouse|gadgets?|tv set|console|ps\d|speaker"),
    ("fun", "Fun", r"fun|games?|gaming|movies?|cinema|concert|party|parties|club\w*|bar|beer|alcohol|wine|outing|hangout|date|holiday|vacation|trip|travel\w*|hotel|bet\w*|football|match|music|show"),
    ("work", "Work", r"work|business|stock|goods|supplies|tools?|equipment|ads?|advert\w*|domain|hosting|software|office|staff|wages|workers?|delivery|shipping|materials?|client")]
NAMES = {k: n for k, n, _ in KINDS} | {"other": "Everything else"}
_KIND = [(k, R(rf"\b(?:{p})\b")) for k, _, p in KINDS]
FIXED = ("home", "school")   # comes once in a while, so it says nothing about a normal day
MUST = ("food", "move", "home", "bills")
def kind_of(what):
    """The kind this belongs to. The word that comes first decides, so 'food at school' is food."""
    hits = [(m.start(), -len(m[0]), k) for k, r in _KIND if (m := r.search(what or ""))]; return min(hits)[2] if hits else "other"

# ---- Reading a sentence
VERB = R(r"\b(?:(?P<out>spent|bought|purchased|ordered|donated|tipped(?! me)|subscribed|recharged|renewed|topped up|blew|wasted|used up|used|lost|lent|settled|cost me|made (?:a |an )?(?:payment|transfer|donation)s?|went (?:on|to|into)|paid for)|(?P<in>(?:was|were|been|got|get|getting) paid|received?|recieved|earned|made|landed|came in|come in|entered|dropped|credited|won|sold|cashed|collected|refunded|tipped me|alert)|(?P<got>got|gotten)|(?P<who>paid|sent|gave|transferred|dashed)(?P<me> me| us)?)\b")
ASKS = R(r"^\W*(so |and |please |ok(ay)? )*(how|what|when|why|who|which|where|can|could|should|may|is|are|do|does|did|will|would|am|if|suppose|shall|show|tell)\b|\?\s*$")
UNSURE = R(r"\b(will|gonna|going to|want|wanna|plan|planning|might|should|needs?|have to|has to|must|about to|thinking|if|did ?n[o']?t|haven'?t|have not|not|never|supposed|expect\w*|hop(e|ing)|ow(e|es|ed|ing)|borrow\w*|would|could|can|can'?t|tomorrow|next (week|month|year)|every (day|week|month)|each (day|week|month)|(per|a) (day|week|month)|daily|weekly|monthly|usually|always|instead|savings?|saved?|put aside|set aside|moved|goal|withdr\w+|invest\w*|cancel|undo|wrong|or|buy|(?:went|gone|going|goes) (?:up|down)|increased?|raised|(?:is|are) now)\b")
_ON = rf"on (?:the )?\d\d?(?:st|nd|rd|th)? (?:of )?(?:{words._mon})\b|on (?:{words._mon}) \d\d?(?:st|nd|rd|th)?"
ENDS = r"yesterday|today|tonight|just now|now|this (?:morning|afternoon|evening|week|month|year)|last (?:night|week|month|\w+day)|(?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|on (?:the )?\d|(?:\d+|a|two|three|four|five|six) (?:days?|weeks?) ago|from my|with my|using|by (?:card|cash|transfer)|in cash|because|since|so|but|while|when|he|she|they|we|i|i'm|i've|it|which|that"
CUT = R(rf"[,.;!?\n(]|\s*\b(?:{ENDS}|{_ON})\b"); TAIL = R(r"(?:\s*(?:\b(?:and|then|plus|also|another|about|around|like|just|only|some|i|i've|we|my|the|a|for|on|of|at|worth|with|total|was|is)\b|[,;:&+=-]))+\s*$")
LEAD = R(r"^\s*(?:worth of|of|on|for|to buy|to pay for|to pay|to get|to|into|in|at)\s+"); EMPTY = R(r"\W*(it|that|this|them|something|stuff|things?|some|one|a|an|the|me|myself|us|money|cash|total|all|everything|other|others|of|to|for|on|in|payment|transfer)?\W*")
def tidy_name(s):
    s = TAIL.sub("", re.sub(rf"\b(?:{_ON})\b", " ", s, flags=re.I)); s = re.sub(r"^\s*(?:(?:a|an|the|some|my|our|this|that|these|those|new|another|more|of|for|on|to|buying|paying|getting)\s+)+", "", " " + s.strip() + " ", flags=re.I)
    s = words.clean(re.sub(r"\s+", " ", s)); return "" if EMPTY.fullmatch(s) or len(s) < 2 else s
def named(seg):
    """The thing at the start of what follows an amount: 'on food and drinks and spent' gives 'food and drinks'."""
    v = VERB.search(seg); seg = TAIL.sub("", seg[:v.start()] if v else seg); c = CUT.search(seg); seg = seg[:c.start()] if c else seg
    first, sep, rest = seg.partition(" and "); return tidy_name(seg if sep and len(rest.split()) <= 2 else first)
def spots_in(text):
    """Where the amounts are. A small bare number counts only right after a verb or before 'on' and 'for'; '3 shirts' is not money."""
    hide = lambda m: " " * len(m[0]); plain = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)\b|\b\d{1,2}:\d\d\b|\b\d{1,2} ?[ap]m\b", hide, B.DATES.sub(hide, text), flags=re.I); out = []
    for m in words.MONEY.finditer(plain):
        a = words.amounts(m[0])
        if not a: continue
        sure = a[0][1] or m["times"] or a[0][0] >= 1000 and not re.fullmatch(r"(19|20)\d\d", m["num"]); near = re.search(r"\b(spent|paid|got|received|earned|made|sent|gave|for|me|cost|used|bought|of|and|on|to)\s*(?:about |like |around |just |only )?$", plain[:m.start()], re.I) and not re.match(r"\s*[a-z]+s\b(?! ?ago)", plain[m.end():], re.I) or re.match(r"\s*(on|for|from|to)\b", plain[m.end():], re.I)
        if sure or near: out.append((m.start(), m.end(), *a[0]))
    return out
def parse(text, today):
    """[{way, amount, code, what, t}] for a sentence that says what happened, or None when it isn't clearly that."""
    text = text.replace("\u2019", "'").strip()
    if ASKS.search(text) or UNSURE.search(re.sub(r"\b(I can'?t believe|not (that )?bad)\b", "", text, flags=re.I)): return None
    spots = spots_in(text)
    if not spots or len(spots) > 12: return None
    whole, out, way, verb = B.landed_on(text, today), [], None, ""
    for i, (a, b, v, cur) in enumerate(spots):
        before, after = text[spots[i - 1][1] if i else 0:a], text[b:spots[i + 1][0] if i + 1 < len(spots) else len(text)]; vs = list(VERB.finditer(before)); m = vs[-1] if vs else None; what, fresh = "", bool(m)
        if m:
            verb = m[0].lower(); ahead, behind = before[:m.start()], TAIL.sub("", before[m.end():]); who = ""
            if m["who"]:
                s = tidy_name(re.split(r"[,.;]|\b(?:and|then|but)\b", ahead)[-1]); s = re.sub(r"\b(just|finally|also|already|later|now)\b", "", s, flags=re.I).strip()
                other = s and not re.fullmatch(r"(i|we|i've|we've|i have)", s, re.I); way = "in" if m["me"] or other else "out"; who = s if other else ""
            elif m["got"]: way = "out" if re.search(r"\bfor\s*(?:about |like |around |just |only )?$", before[m.end():], re.I) and tidy_name(behind) and not re.search(r"\b(paid|money|alert|payment|gift|job|gig|salary|bonus|deal|contract)\b", behind, re.I) else "in"
            else: way = "out" if m["out"] else "in"
            if way == "out" and re.match(r"gave|sent|lent|transferred|dashed|donated|tipped", verb): what = tidy_name(re.split(r"\bfor\b", behind)[0])
            elif way == "out" and re.match(r"bought|purchased|ordered|got|renewed|recharged|lost", verb): what = tidy_name(behind)
            elif way == "in": what = "sold " + tidy_name(behind) if verb == "sold" and tidy_name(behind) else who or (tidy_name(x[1]) if (x := re.search(r"\bfrom\s+(.+)$", behind, re.I)) else "")
        elif x := re.match(r"\s*(?:\w+\s+){0,3}?(came in|landed|entered|dropped|was paid|from)\b", after, re.I): way = "in" if not i or x[1].lower() != "from" or way == "in" else way
        elif x := re.match(r"\s*(?:went (?:on|to|into)|was spent|(?:is )?gone (?:on|to))\b", after, re.I): way = "out"; what = named(after[x.end():])
        elif way is None:
            if re.search(r"\b(for|at|costs?|about|worth)\s*$", before, re.I): return None   # 'shoes for 45k' could be a wish
            if re.search(r"\b(i|i'm|he|she|they|we|you|it|costs?|is|are|was)\b", before + " " + after, re.I) or {kind_of(tidy_name(before)), kind_of(named(after))} <= {"other", "family"}: return None   # 'my brother 40k' could go either way
            way = "out"   # 'food 5k, transport 2k'
        if way == "in":
            if not what and (x := re.match(r"\s*(?:\w+\s+){0,3}?from\s+(.+)", after, re.I)) and not re.match(r"my (savings|account)", x[1], re.I): what = named(x[1])
            if not what and (x := re.match(r"\s*(?:for|as)\s+(.+)", after, re.I)): what = named(x[1])
        elif not what:
            x = LEAD.match(after); what = named(after[x.end():]) if x else ""
            if not what and fresh: what = tidy_name(re.sub(r"\b(for|at|of)\s*$", "", behind))
            if not what and not x and not re.match(r"\s*([,.;&+]|and\b|then\b|plus\b|$)", after, re.I): what = named(after)
            if not what and not fresh: what = tidy_name(re.split(r"[,.;&+]|\b(?:and|then|plus|also)\b", before.rstrip(" ,.;&+"))[-1])
        k = kind_of(what) if what else kind_of(verb); own = re.split(r"\b(?:and|then)\b|[,.;]", after)[0]; d = B.landed_on(own, today) or whole or today
        out.append(dict(way=way, amount=v, code=cur, what=what, kind=k if way == "out" else "", t=d.isoformat()))
    return out

# ---- Sums
outs = lambda g: g.get("out") or []
def earned(g, a, b):
    e = g.get("earlier"); return sum(x["amount"] for x in g["log"] if a <= x["t"] <= b) + (e["amount"] if e and a <= f"{e['year']}-01-01" <= b else 0)
spent = lambda g, a, b, k=None: sum(x["amount"] for x in outs(g) if a <= x["t"] <= b and (k is None or x["kind"] == k))
def base(g):
    if g.get("base") is not None: return g["base"]
    return 0 if g.get("none") else g["have"] + sum(n["have"] for n in g.get("next") or [])
aside = lambda g: 0 if g.get("none") else max(0, goals.pot(g))
left = lambda g: base(g) + sum(x["amount"] for x in g["log"]) - sum(x["amount"] for x in outs(g))
def by_kind(g, a, b):
    out = {}
    for x in outs(g):
        if a <= x["t"] <= b: out[x["kind"]] = out.get(x["kind"], 0) + x["amount"]
    return sorted(out.items(), key=lambda x: -x[1])
def month_of(today): return today.replace(day=1).isoformat(), today.isoformat()
def pace(g, today):
    """What a normal day costs lately. Needs at least three days of spending written down, over four days or more."""
    since = (today - timedelta(days=29)).isoformat(); rows = [x for x in outs(g) if since <= x["t"] <= today.isoformat() and x["kind"] not in FIXED]; days = {x["t"] for x in rows}
    if len(days) < 3: return None
    span = (today - date.fromisoformat(min(days))).days + 1; return sum(x["amount"] for x in rows) / span if span >= 4 else None
def runs(g, today, less=0):
    """The day the money that isn't put aside is gone, at that pace. None when it can't be said, or is more than a year away."""
    p, have = pace(g, today), left(g) - aside(g) - less
    if not p: return None
    n = int(max(0, have) / p); return today + timedelta(days=n) if n <= 366 else None
def free(g, today):
    """What can really be spent now: not what is put aside, and not what this month's must-pays still need."""
    a, b = month_of(today); must = 0 if g.get("none") else max(0, g["must"] - sum(spent(g, a, b, k) for k in MUST)); return left(g) - aside(g) - must

# ---- Writing it down
def cents(t, amount, code, ask="landed"):
    """An amount in their own currency, and what it was before: (cents, paid), or None after saying what is missing."""
    mine = A.code_of(t.plan)
    if not code or code == mine: return round(amount * 100), None
    r = rates.rate(code, mine)
    if not r: t.state["ask"] = ask; t.say(f"I can't get today's rate for {code}. How much is that in {mine}?"); return None
    return rates.swap(amount, r), dict(code=code, amount=amount)
label = lambda x: x["what"] or (NAMES[x["kind"]].lower() if x.get("kind") not in (None, "", "other") else "")
def standing(g, today):
    m = A.code_of(g); a, b = month_of(today); i, o, l = earned(g, a, b), spent(g, a, b), left(g)
    return f"This month you've earned {show(i, m)} and spent {show(o, m)}. " + (f"You have {show(l, m)} left." if l >= 0 else f"That's {show(-l, m)} more than you've told me about. How much do you have right now?")
def write(t, items):
    """Puts the lines in the book. Money that came in while they are saving for something also gets its split."""
    m = A.code_of(t.plan); rows = []
    for x in items:
        c = cents(t, x["amount"], x["code"], "landed" if x["way"] == "in" else "spent")
        if not c and x["way"] == "out": t.state["want"] = x["what"][:32]
        if not c: return
        if c[0] < 1: return t.say("I need an amount for that one.")
        rows.append(dict(x, cents=c[0], paid=c[1]))
    if len(outs(t.plan)) + len(rows) > MOST or len(t.plan["log"]) + len(rows) > MOST: return t.say("This book is full. Download it from the page, then start a new one.")
    k, now = uuid.uuid4().hex[:8], round(time.time()); ins, gone = [x for x in rows if x["way"] == "in"], [x for x in rows if x["way"] == "out"]; split = bool(ins) and not t.plan.get("none"); ids = {}
    def go(g):
        for x in gone: i = uuid.uuid4().hex[:8]; ids[id(x)] = i; g["out"] = outs(g) + [dict(t=x["t"], amount=x["cents"], what=x["what"], kind=x["kind"] or "other", id=i, b=k, at=now, **({"paid": x["paid"]} if x["paid"] else {}))]
        for x in [] if split else ins: g["log"].append(dict(t=x["t"], amount=x["cents"], car=0, id=uuid.uuid4().hex[:8], b=k, at=now, **({"from": x["what"]} if x["what"] else {}), **({"paid": x["paid"]} if x["paid"] else {})))
    t.edit(go); t.state["heard"] = time.time(); t.state.pop("ask", None); t.about = ""; g = t.plan
    day = lambda x: "" if x["t"] == t.today.isoformat() else f" on {A.long(x['t'])}"; was = lambda x: f" ({show(x['paid']['amount'] * 100, x['paid']['code'])})" if x["paid"] else ""
    line = lambda x: (f"Earned {show(x['cents'], m)}{was(x)}" + (f", {x['what']}" if x["what"].startswith("sold ") else f" from {x['what']}" if x["what"] else "") if x["way"] == "in" else f"Spent {show(x['cents'], m)}{was(x)}" + (f" on {label(x)}" if label(x) else "")) + day(x) + "."
    said = rows if not split else gone
    if said:
        ask = gone[0] if len(rows) == 1 and gone and not label(gone[0]) else None; rows_ = [[("Undo", "unwrite:" + k)]]
        if ask: i = ids[id(ask)]; t.state["ask"] = "what:" + i; rows_ = [[(NAMES[x], f"kind:{i}:{x}") for x in ("food", "move", "bills")], [(NAMES[x], f"kind:{i}:{x}") for x in ("family", "looks", "other")]] + rows_
        t.say("\n".join(map(line, said)) + "\n\n" + (standing(g, t.today) if not split else f"That's {show(spent(g, *month_of(t.today)), m)} spent this month.") + ("\n\nWhat was it for?" if ask else ""), rows_)
    if split:
        t.on = date.fromisoformat(ins[0]["t"]) if ins[0]["t"] != t.today.isoformat() else None; t.src = ", ".join(dict.fromkeys(x["what"] for x in ins if x["what"]))[:40]; t.paid = ins[0]["paid"] if len(ins) == 1 else None
        if t.paid: t.about = f"{show(t.paid['amount'] * 100, t.paid['code'])} is about {show(ins[0]['cents'], m)}.\n\n"
        t.landed(sum(x["cents"] for x in ins))
def unwrite(t, k):
    """Takes back everything one message wrote down."""
    g, m = t.plan, A.code_of(t.plan); rows = [x for x in g["log"] + outs(g) if x.get("b") == k]
    if not rows: return t.say("That one is already gone.")
    def go(g):
        g["out"] = [x for x in outs(g) if x.get("b") != k]; gone = {x.get("life") for x in g["log"] if x.get("b") == k} - {None}
        if gone: g["lives"] = [l for l in g.get("lives") or [] if l["id"] not in gone]
        for x in [x for x in g["log"] if x.get("b") == k]: strike(g, x)
    t.edit(go); gone = {x.get("id") for x in rows}; t.state.pop("choice", None); t.state["wait"] = [w for w in t.state.get("wait", []) if w["id"] not in gone]
    if (t.state.get("ask") or "").partition(":")[2] in gone: t.state.pop("ask")
    rows = [x for x in rows if x["amount"]]; t.say("Undone: " + ", ".join(show(x["amount"], m) for x in rows) + (" is" if len(rows) == 1 else " are") + f" out of the book. {standing(t.plan, t.today)}")
def unset(t):
    """Takes back 'I have 80k left', when that was the last thing they told us. Says whether it was."""
    w = t.state.pop("was", None)
    if not w or any(x.get("at", 0) > w[0] for x in t.plan["log"] + outs(t.plan)): return False
    g = t.edit(lambda g: g.update(base=w[1])); t.say(f"Undone. By my count you have {show(left(g), A.code_of(g))} left again."); return True
def strike(g, x):
    """Removes one line of what came in, and keeps everything that counts lines pointing at the right one."""
    i = g["log"].index(x); g["log"].pop(i)
    if g.get("since", 0) > i: g["since"] -= 1
    for h in [g, *(g.get("next") or [])]:
        for l in h.get("lives") or []: l["n"] = min(l["n"] - (l["n"] > i), len(g["log"]))
def last(g):
    """The last thing written down on the spending side, when it is newer than the last thing that came in."""
    o = max(reversed(outs(g)), key=lambda x: x.get("at", 0), default=None); return o if o and o.get("at", 0) >= max((x.get("at", 0) for x in g["log"]), default=0) and (o.get("at") or not g["log"]) else None
def sort(t, i, kind=None, what=None):
    """What it was for, said afterwards."""
    x = next((x for x in outs(t.plan) if x.get("id") == i), None); t.state.pop("ask", None)
    if not x: return t.say("That one isn't in the book any more.")
    k = kind if kind in NAMES else kind_of(what)
    def go(g):
        for y in g["out"]:
            if y.get("id") == i: y.update(kind=k, **({"what": what} if what else {}))
    t.edit(go); a, b = month_of(t.today); n = spent(t.plan, a, b, k); m = A.code_of(t.plan)
    t.say(f"Got it, {what or NAMES[k].lower()}." + (f" That's {show(n, m)} on {NAMES[k].lower()} this month." if k != "other" and n > x["amount"] else ""))

# ---- Answers
MONTHS = r"(today|yesterday|this week|last week|this month|last month|this year|last year|week|month|year)"
CAN = R(r"\b(can|could|may|should|allowed|free|left to|afford)\b"); SPENT = R(r"\bhow much\b.*\b(spend|spent|spending|gone|went|goes|blow[n]?|blew|cost me)\b|\bwhat\b.*\b(spend|spent|spending)\b|\bwhere\b.*\bmoney\b.*\b(go|gone|going|went)\b|\b(my|show|list|total)\b.*\b(expenses?|spending)\b|\bhow (is|was) my spending\b|\bam i spending\b")
BOTH = R(r"\b(earn\w*|made|make|got|income|came in|come in|receiv\w+)\b.*\b(spen[dt]\w*|went out|expens\w+)\b|\b(spen[dt]\w*|went out|expens\w+)\b.*\b(earn\w*|made|income|came in)\b|\b(summary|report|recap|breakdown)\b"); EARNED = R(r"\bhow much\b.*\b(earn\w*|get|made|make|receiv\w+|came in|come in|got|paid me)\b|\b(my|show|total)\b.*\b(earnings|income)\b|\bwhat (did|have) i (earn|earned|make|made)\b")
MOSTLY = R(r"\b(most|biggest|largest|highest|top)\b"); WHO = R(r"\bwho\b.*\b(pays?|paid|sends?|sent|gives?|gave)\b|\bwhere (does|did|is) my (money|income) (come|coming|came) from\b")
LEFT = R(r"\bhow much (money )?(do|did|have|'ve) (i|we) (still |now )?(have|got)( left| now| right now| remaining| at hand| on me| with me| in (total|my account|hand))*\W*$|\b(what'?s|what is|show|check|tell me) (my|the) (balance|money)\b|^\W*(my )?balance\W*$|\bhow much (money )?(is|'s) left( with me| in my account)?\W*$|\bhow much (money )?(is left|do i have) (with|on) me\b|\bwhat do i have left\b")
RUNOUT = R(r"\b(how long|when)\b.*\b(money|it|this|cash)\b.*\b(last|run out|finish|be gone)\b|\b(run out of money|money (run|runs) out|last me|money (will )?finish)\b"); RING = R(r"\b(call|ring|phone)\b.{0,30}\b(end of (the )?month|month'?s? end|next month|run out|money)\b")
_END = r"(?:left|now|right now|at hand|in hand|remaining|with me|on me|to my name|in cash|in total|altogether|(?:in|on) (?:my|the) (?:\w+ )?(?:account|pocket|wallet|bank|card|phone))"
HAVE = R(rf"^\W*(?:(?:right now|now|currently|actually|okay|ok|so|as of now|today|no)\W+)*(?:(?:(?:i|we)(?: (?:still|only|just|now|currently))*(?:'ve got| have|'m left with| am left with)|my balance is|(?:there'?s|there is))(?: (?:still|only|just|now|currently|got))*\s+(?P<x>[^a-z]*\d\S*(?: \w+)?|[^\d]{{1,4}}\d\S*)|(?:i|we)(?: (?:still|only|just))* got (?P<y>\S*\d\S*(?: \w+)?) left)(?: {_END})*\W*$")
def period(text, today): return B.between(text, today) or (today.replace(day=1), today, "This month")
said_when = lambda s: s if s.startswith("In ") else s[0].lower() + s[1:]
def about(g, text):
    """What they are asking about: (its name, a test for a line). A word from their own book wins over a kind."""
    t = re.sub(rf"\b({MONTHS}|on|spent|spend|spending|money|how much|did|have|i|the|my|in|for)\b", " ", text, flags=re.I)
    own = sorted({x["what"].lower() for x in outs(g) if x["what"] and words.said(x["what"], text)}, key=len)
    if own and kind_of(own[-1]) != own[-1] and own[-1] not in ("food", "transport", "data", "bills", "fun", "health", "school", "family", "work", "rent"): return own[-1], lambda x: x["what"].lower() == own[-1]
    k = next((k for k, n in NAMES.items() if re.search(rf"\b{re.escape(n.split(' and ')[0])}\b", text, re.I)), None) or kind_of(t)
    return (NAMES[k].lower(), lambda x: x["kind"] == k) if k != "other" else None
def told(t, span):
    """Earned, spent and left, for one stretch of time."""
    g, m = t.plan, A.code_of(t.plan); a, b, name = span[0].isoformat(), span[1].isoformat(), span[2]; i, o = earned(g, a, b), spent(g, a, b); k = by_kind(g, a, b); l = left(g)
    if not i and not o: return t.say(f"Nothing is written down for {said_when(name)} yet. Tell me like you'd tell a friend: \"I got 50k\", or \"I spent 3k on food\".".replace("for In ", "for "))
    t.say(f"{name} you earned {show(i, m)} and spent {show(o, m)}." + (f" Most of it went on {NAMES[k[0][0]].lower()}, {show(k[0][1], m)}." if len(k) > 1 and k[0][0] != "other" else "") + (f"\n\nYou have {show(l, m)} left" + (f", and {show(aside(g), m)} of that is put aside for {A.the(g)}." if aside(g) and l >= aside(g) else ".") if l >= 0 else ""))
def went(t, text):
    g, m = t.plan, A.code_of(t.plan); span = period(text, t.today); a, b, name = span[0].isoformat(), span[1].isoformat(), span[2]; rows = [x for x in outs(g) if a <= x["t"] <= b]; k = by_kind(g, a, b); one = None if MOSTLY.search(text) else about(g, text)
    if not outs(g): return t.say("You haven't told me about any spending yet. Say something like \"I spent 3k on food\" and I'll keep count.")
    if one:
        hit = [x for x in rows if one[1](x)]; return t.say(f"{name} you spent {show(sum(x['amount'] for x in hit), m)} on {one[0]}" + (f", {len(hit)} times" if len(hit) > 2 else "") + "." + (f" That's {round(sum(x['amount'] for x in hit) / max(1, sum(x['amount'] for x in rows)) * 100)}% of everything you spent." if hit and len(rows) > len(hit) else "") if hit else f"I have nothing on {one[0]} for {said_when(name)}.".replace("for In ", "for "))
    if not rows: return t.say(f"I have no spending written down for {said_when(name)}.".replace("for In ", "for "))
    big = max(rows, key=lambda x: x["amount"]); t.say(f"{name} you spent {show(sum(x['amount'] for x in rows), m)}." + ("\n\n" + "\n".join(f"{NAMES[x]}: {show(c, m)}" for x, c in k[:5]) if len(k) > 1 else f" All of it went on {NAMES[k[0][0]].lower()}." if k[0][0] != "other" else "") + (f"\n\nThe biggest single one was {show(big['amount'], m)}" + (f" on {label(big)}" if label(big) else "") + f", on {A.long(big['t'])}." if len(rows) > 2 else ""))
def came(t, text):
    g, m = t.plan, A.code_of(t.plan); span = period(text, t.today); a, b, name = span[0].isoformat(), span[1].isoformat(), span[2]; src = sorted({x["from"] for x in g["log"] if x.get("from") and words.said(x["from"], text)}, key=len); rows = [x for x in g["log"] if a <= x["t"] <= b and x["amount"] > 0 and (not src or x.get("from") == src[-1])]; total = sum(x["amount"] for x in rows); y = A.made(g, t.today.year)[0]
    if not rows: return t.say(f"I have nothing coming in{' from ' + src[-1] if src else ''} for {said_when(name)}.".replace("for In ", "for ") + (f" This year you've earned {show(y, m)}." if y and not src else ""))
    t.say(f"{name} you earned {show(y if name == 'This year' and not src else total, m)}" + (f" from {src[-1]}" if src else "") + (f", in {len(rows)} payments" if len(rows) > 1 else "") + "." + (f" This year so far it's {show(y, m)}." if y > total and name != "This year" and not src else ""))
def payers(t, text):
    g, m = t.plan, A.code_of(t.plan); by = {}
    for x in g["log"]:
        if x["amount"] > 0 and (n := x.get("from") or x.get("via")): by[n] = by.get(n, 0) + x["amount"]
    if not by: return t.say("I don't know who paid you yet. Say \"I got 50k from Tunde\" and I'll keep count by name.")
    top = sorted(by.items(), key=lambda x: -x[1])[:4]; t.say(f"{top[0][0][0].upper() + top[0][0][1:]} has paid you the most: {show(top[0][1], m)}." + ("\n\n" + "\n".join(f"{n[0].upper() + n[1:]}: {show(c, m)}" for n, c in top[1:]) if len(top) > 1 else ""))
def have(t):
    g, m = t.plan, A.code_of(t.plan); l, a, d = left(g), aside(g), runs(g, t.today)
    if not g["log"] and not outs(g) and not base(g): return t.say("Nothing is written down yet. How much do you have right now? Say it like \"I have 20k left\".")
    if l < 0: return t.say(f"You've spent {show(-l, m)} more than you've told me you earned, so something is missing. How much do you have right now? Say it like \"I have 20k left\".")
    t.say(f"You have {show(l, m)} left" + (f". {show(a, m)} of that is put aside for {A.the(g)}, so {show(l - a, m)} is for everything else." if a and l >= a else ".") + (f"\n\nYou've been spending about {show(B.near(pace(g, t.today)), m)} a day. If nothing else comes in, that lasts until {A.long(d)}." if d else ""))
def lasts(t):
    g, m = t.plan, A.code_of(t.plan); p, d = pace(g, t.today), runs(g, t.today)
    if not p: return t.say("I need at least three days of spending over four days or more before I can say. Tell me what you spend each day and I'll work out the date.")
    t.say(f"You've been spending about {show(B.near(p), m)} a day. " + (f"With {show(left(g) - aside(g), m)} to live on and nothing else coming in, it's gone on {A.long(d)}." if d and left(g) > aside(g) else "By my count there's nothing left to live on now. If that's wrong, tell me how much you have." if d else "At that pace you're fine for more than a year."))
def holds(s):
    """The one amount in 'I have 80k left', or nothing."""
    m = HAVE.match(s); x = m and re.sub(rf" {_END}$", "", (m["x"] or m["y"]).strip(), flags=re.I); return words.amounts(x) if x and A.mind._amount(x) else []
def set_have(t, c):
    t.state["was"] = [round(time.time()), base(t.plan)]; g = t.edit(lambda g: g.update(base=c - (left(g) - base(g)))); t.state.pop("ask", None); t.say(f"Okay, you have {show(c, A.code_of(g))} right now. I'll count from there." + (f" I'm leaving the {show(aside(g), A.code_of(g))} you put aside in that." if aside(g) and c >= aside(g) else ""))
def room(t):
    """How much can I spend?, for someone who isn't saving for anything, or who has told us what they spend."""
    g, m, today = t.plan, A.code_of(t.plan), t.today; f = free(g, today); n = calendar.monthrange(today.year, today.month)[1] - today.day + 1; p = pace(g, today)
    if left(g) < 0 or not (g["log"] or base(g)): return have(t)
    if f <= 0: return t.say(f"Nothing, going by what you've told me. You have {show(left(g), m)}, and {'what you put aside and this month' + chr(39) + 's must-pays need all of it.' if not g.get('none') else 'that is all.'}")
    t.say(f"You have {show(f, m)} you can spend" + (f", after the {show(aside(g), m)} you put aside and what your must-pays still need" if not g.get("none") else "") + ". " + (f"There are {n} days left this month, so that's about {show(B.near(f / n), m)} a day." if n > 1 else "It's the last day of the month.") + (f" Lately you've been spending about {show(B.near(p), m)} a day." if p else ""))
def buy(t, c, what):
    """Before they buy something, when they aren't saving for anything: what it leaves them with."""
    g, m = t.plan, A.code_of(t.plan); it = "the " + what if what else "it"; l = left(g)
    if not (g["log"] or base(g)): return t.say("I don't know how much you have yet. Tell me first, like \"I have 20k left\", and then ask me again.")
    if c > l: return t.say(f"You have {show(max(0, l), m)} left, so you'd need {show(c - max(0, l), m)} more for {it}.")
    a, b = runs(g, t.today), runs(g, t.today, c); t.say(f"You'd have {show(l - c, m)} left. " + (f"At the rate you spend, that lasts until {A.long(b)}, instead of {A.long(a)}." if a and b else "Tell me what you spend for a few days and I can also say how long that lasts."))
    k = uuid.uuid4().hex[:8]
    if ring := C.purse(g, what, c, t.today, k): t.state["choice"] = dict(id=k, what=what, cost=c); t.out[-1]["buttons"] = ring["ask"]; t.ring(ring)
def decide(t, x, took):
    """They made up their mind about it."""
    c = t.state.get("choice")
    if not c or c["id"] != x: return t.say("You've already answered that one.")
    t.state.pop("choice"); it = "the " + c["what"] if c["what"] else "it"
    if took: return write(t, [dict(way="out", amount=c["cost"] / 100, code=None, what=c["what"], kind=kind_of(c["what"]), t=t.today.isoformat())])
    t.say(f"Okay, you left {it}. You still have {show(left(t.plan), A.code_of(t.plan))}.")

NO_GOAL = "You aren't saving for anything right now, so I just keep count. If you want to, use \"Save for something\" further down the page and I'll work out what to put aside."
def hear(t, text, kind, found):
    """Anything about what came in, what went out and what is left. Says whether it was that."""
    g, s, today, ask = t.plan, text.strip(), t.today, t.state.get("ask") or ""; none = g.get("none")
    if kind in ("undo", "forget", "help", "mute", "wake", "new", "web", "wallet"): return False
    rows = parse(s, today)
    if ask in ("also", "must", "price"): return False
    if ask.startswith("what:") and not rows:
        if not found and not ASKS.search(s) and len(s.split()) <= 6 and (w := tidy_name(LEAD.sub("", s))): sort(t, ask[5:], what=w); return True
        t.state.pop("ask")
    if ask == "spent" and found and not rows: rows = [dict(way="out", amount=found[0][0], code=found[0][1], what=(w := t.state.pop("want", "")), kind=kind_of(w), t=today.isoformat())]
    if ask.startswith(("part:", "swap:")): return False
    if rows and ask.startswith(("spent", "what:")): t.state.pop("ask", None); t.state.pop("want", None)
    if rows:
        if all(x["way"] == "in" for x in rows) and not none:
            t.src = rows[0]["what"] if len(rows) == 1 else ""; return False   # the split comes first there
        write(t, rows); return True
    def go(f, *a): t.state.pop("ask", None); t.state.pop("topic", None); f(t, *a); return True
    if (a := holds(s)) and not B.DATES.search(s) and not re.fullmatch(r".*\b(aside|saved|savings|for|to|costs?|months?|days?)\b.*", s, re.I) and ask not in ("landed", "buy", "saved", "took", "must", "price", "also"):
        c = cents(t, *a[0]); return go(set_have, c[0]) if c else True
    if not found:
        if RING.search(s): return ring(t)
        if BOTH.search(s) and (ASKS.search(s) or len(s.split()) <= 5) and not CAN.search(s): return go(told, period(s, today))
        if SPENT.search(s) and not CAN.search(s): return go(went, s)
        if WHO.search(s): return go(payers, s)
        if RUNOUT.search(s): return go(lasts)
        if LEFT.search(s): return go(have)
        if B.SPEND.search(s) and (none or outs(g)): return go(room)
        if (none or any(x.get("from") and words.said(x["from"], s) for x in g["log"])) and EARNED.search(s) and not CAN.search(s) and not B.BIG.search(s): return go(came, s)
    if kind == "spent" and not re.search(r"\b(from|out of)\b.*\b(savings?|put aside|pot)\b", s, re.I) and not ASKS.search(s) and not UNSURE.search(s):
        if not found: t.state["ask"] = "spent"; t.state["want"] = tidy_name(VERB.split(s)[-1] or "") if VERB.search(s) else ""; t.say("How much was it?"); return True
        if len(found) == 1: write(t, [dict(way="out", amount=found[0][0], code=found[0][1], what="", kind="other", t=(B.landed_on(s, today) or today).isoformat())]); return True
    return without(t, s, kind, found, go) if none else False
def sure(g, text, today):
    """Whether these rules can be trusted with this message, so no model is needed."""
    s = text.strip()
    if parse(s, today) or holds(s): return True
    return not words.amounts(B.DATES.sub(" ", s)) and len(s.split()) <= 14 and (any(r.search(s) for r in (SPENT, WHO, RUNOUT, LEFT, RING)) and not CAN.search(s) or bool(BOTH.search(s) and ASKS.search(s)) or bool(B.SPEND.search(s)))
def ring(t):
    c = C.monthend(t.plan, t.today)
    if not c: t.say("There's nothing to ring you about yet. Tell me what you earned or spent first."); return True
    t.state.pop("ask", None); t.say("Ringing you now."); t.ring(c); return True
def without(t, s, kind, found, go):
    """Everything else, for someone who isn't saving for anything. The goal rules must never see this plan. Says whether it was answered."""
    g, m, ask = t.plan, A.code_of(t.plan), t.state.get("ask")
    if B.SMALL.fullmatch(s) and not found: return go(lambda t: t.say("Anytime. Tell me when you earn or spend something." if re.search("than|thx", s, re.I) else "Good! Tell me when you earn or spend something."))
    if B.RISKY.search(s) and B.ASKING.search(s): return go(lambda t: t.say("I can't tell you whether that's a good idea. I only keep count of your money. Whatever you do, keep what you need for food, rent and bills out of anything you could lose."))
    if kind == "buy" or ask == "buy" and found:
        if len(found) != 1: t.state["ask"] = "buy"; t.state["want"] = A.lives.thing(s) or t.state.get("want", ""); t.say("How much does it cost?"); return True
        c = cents(t, *found[0]); w = A.lives.thing(s) or t.state.pop("want", ""); return go(buy, c[0], w) if c else True
    if kind == "whatif" and len(found) == 1:
        c = cents(t, *found[0]); return go(lambda t: t.say(f"Then you'd have {show(left(g) + c[0], m)}." if left(g) + c[0] >= 0 else f"That still wouldn't cover what you've spent, by what you've told me. You'd be {show(-left(g) - c[0], m)} short.")) if c else True
    if found and (kind == "landed" or ask == "landed") and not ASKS.search(s) and not UNSURE.search(s): t.state.pop("ask", None); write(t, [dict(way="in", amount=v, code=c, what="", kind="", t=(B.landed_on(s, t.today) or t.today).isoformat()) for v, c in found[:6]]); return True
    if kind == "landed" and not found and not ASKS.search(s): t.state["ask"] = "landed"; t.say("Nice! How much came in?"); return True
    if kind == "amount":
        c = cents(t, *found[0]); c and t.say(f"{show(c[0], m)}. What is it?", which(c[0])); return True
    if kind == "later": return go(lambda t: t.say("Okay. Tell me when it's really in your hands. I only count money that has landed."))
    if not found:
        if B.LOST.search(s): return go(lambda t: t.say("I'm sorry. " + (f"You have {show(left(g), m)} left, by what you've told me." if left(g) > 0 else "Tell me how much you have right now and we'll work out how long it can last.") + (f" At the rate you've been spending, that lasts until {A.long(d)}." if (d := runs(g, t.today)) and left(g) > 0 else "")))
        if B.BIG.search(s): return go(B.biggest, bool(re.search(r"\bmonth\b", s, re.I)))
        if B.NEXT.search(s): return go(B.usual)
        if B.TRACK.search(s) or kind == "status" and not re.search(r"\bwhen\b", s, re.I) or B.ADVICE.search(s):
            told(t, period(s, t.today)); n = notes(g, t.today)
            if n: t.out and t.out[-1].update(text=t.out[-1]["text"] + "\n\n" + n[0]["text"])
            t.state.pop("ask", None); return True
        if (span := B.between(s, t.today)) and B.FOLLOW.search(s): return go(told, span)
    if re.search(r"\b(sav(e|ing) (up )?(for|to)|want|need|new goal)\b", s, re.I) and A.opening.GOAL.search(s) and not ASKS.search(s) and not re.search(r"\b(know|see|track|check|understand|record|keep|stop|help|talk)\b", s, re.I):
        t.state.pop("ask", None); t.say("I can work out what to put aside for that. A few numbers are needed, so I've opened the boxes under \"Save for something\" and filled in what you said."); t.out and t.out[-1].update(goal=s[:500]); return True
    if kind in ("must", "slow", "good", "price", "by", "took", "saved", "status") or re.search(r"\b(sav(e|ing) (up )?for|goal|put aside|faster|sooner)\b", s, re.I): return go(lambda t: t.say(NO_GOAL))
    return False
which = lambda c: [[("I earned it", f"land:{c}"), ("I spent it", f"spent:{c}")], [("Something I want to buy", f"buy:{c}")]]
def tap(t, what, x):
    """The buttons that belong to the book. Says whether it was one."""
    if what == "unwrite": unwrite(t, x)
    elif what == "kind": i, _, k = x.partition(":"); sort(t, i, kind=k)
    elif what == "spent" and x.isdecimal(): write(t, [dict(way="out", amount=int(x) / 100, code=None, what="", kind="other", t=t.today.isoformat())])
    elif what == "land" and x.isdecimal() and t.plan.get("none"): write(t, [dict(way="in", amount=int(x) / 100, code=None, what="", kind="", t=t.today.isoformat())])
    elif what == "buy" and x.isdecimal() and t.plan.get("none"): buy(t, int(x), "")
    elif what in ("bought", "leave"): decide(t, x, what == "bought")
    elif what == "ring": ring(t)
    elif t.plan.get("none") and what in ("did", "part", "skip", "swap", "set", "also", "order", "next", "drop"): t.say(NO_GOAL)
    else: return False
    return True

def notes(g, today):
    """Worth knowing without being asked, the most useful first."""
    m = A.code_of(g); out = []; a, b = month_of(today); d, p = runs(g, today), pace(g, today)
    if d and (d - today).days <= 60 and left(g) > aside(g): out.append(dict(k="runs", text=f"You've been spending about {show(B.near(p), m)} a day. If nothing else comes in, your money lasts until {A.long(d)}.", do=dict(t="Ring me from that day", d="ring:month")))
    rows = [x for x in outs(g) if a <= x["t"] <= b]; k = by_kind(g, a, b); total = sum(c for _, c in k)
    if len(rows) >= 4 and k[0][0] != "other" and k[0][1] / total >= .3 and len(k) > 1: out.append(dict(k="kind", text=f"{NAMES[k[0][0]]} took {round(k[0][1] / total * 100)}% of what you spent this month, {show(k[0][1], m)}."))
    mon = today - timedelta(days=today.weekday()); w = timedelta(days=7); now, was = spent(g, mon.isoformat(), b), spent(g, (mon - w).isoformat(), (today - w).isoformat())
    if was and now and abs(now - was) >= .25 * was: out.append(dict(k="week", text=f"You've spent {show(now, m)} this week. By this day last week it was {show(was, m)}."))
    if (r := B.rhythm(g, today)) and g.get("none") and (today - r["last"]).days <= 3 * r["every"]: out.append(dict(k="rhythm", text=f"Money has been reaching you about every {B.gap(r['every']) if r['every'] > 1 else 'day'}. The last one was on {A.long(r['last'])}."))
    return out[:3]
def facts(g, today, talk=""):
    """The book in plain sentences, for the model."""
    m = A.code_of(g); a, b = month_of(today); first = today.replace(day=1); c, d = words._on(first, -1).isoformat(), (first - timedelta(days=1)).isoformat(); mon = (today - timedelta(days=today.weekday())).isoformat(); out = []
    if not g["log"] and not outs(g): return ["Nothing they earned or spent is written down yet."]
    for name, x, y in (("This week", mon, b), ("This month", a, b), ("Last month", c, d)):
        i, o, k = earned(g, x, y), spent(g, x, y), by_kind(g, x, y)[:5]
        if i or o: out.append(f"{name} they earned {show(i, m)} and spent {show(o, m)}" + (": " + ", ".join(f"{show(v, m)} on {NAMES[n].lower()}" for n, v in k) if k else "") + ".")
    if left(g) >= 0: out.append(f"They have {show(left(g), m)} left right now.")
    if (p := pace(g, today)) and (r := runs(g, today)) and left(g) > aside(g): out.append(f"They have been spending about {show(B.near(p), m)} a day. If nothing else comes in, the money lasts until {A.long(r)}.")
    rows = sorted([(x["t"], x.get("at", 0), f"earned {show(x['amount'], m)}" + (f" from {x['from']}" if x.get("from") else "")) for x in g["log"] if x["amount"] > 0] + [(x["t"], x.get("at", 0), f"spent {show(x['amount'], m)}" + (f" on {label(x)}" if label(x) else "")) for x in outs(g)])[-6:]
    out.append("Last things written down: " + "; ".join(f"{w} on {A.long(t)}" for t, _, w in reversed(rows)) + "."); return out
def meanings(g, today):
    m = A.code_of(g); out = {}; a, b = month_of(today); first = today.replace(day=1); mon = (today - timedelta(days=today.weekday())).isoformat()
    def put(c, about):
        if c: k = show(c, m); out[k] = out[k] + "|" + about if k in out else about
    for x, y in ((mon, b), (a, b), (words._on(first, -1).isoformat(), (first - timedelta(days=1)).isoformat())):
        put(earned(g, x, y), "earn|came|made|got|received|income|brought|paid you"); put(spent(g, x, y), "spen|went|gone|used|cost|out")
        for k, v in by_kind(g, x, y): put(v, "spen|went|gone|cost|on|for|" + re.escape(NAMES[k].split()[0]))
    put(max(0, left(g)), "left|have|remain|now|got")
    if p := pace(g, today): put(B.near(p), "day|spend")
    return out
def tidy(g):
    """The book can come from a browser, so none of it is trusted. Raises ValueError if it isn't one we made."""
    n = lambda x, low=0: isinstance(x, (int, float)) and not isinstance(x, bool) and low <= x <= 10**15; word = lambda x, most=60: isinstance(x, str) and len(x) <= most; key = lambda x: x is None or isinstance(x, str) and bool(re.fullmatch("[0-9a-f]{8}", x))
    if not isinstance(g.get("out") or [], list) or len(outs(g)) > MOST or g.get("base") is not None and not n(g["base"], -10**15) or g.get("none") not in (None, False, True): raise ValueError("not a book")
    for x in outs(g):
        date.fromisoformat(x["t"])
        if not (n(x["amount"]) and word(x["what"]) and x["kind"] in NAMES and key(x.get("id")) and key(x.get("b")) and n(x.get("at", 0)) and len(x["t"]) == 10): raise ValueError("not a line")
        if x.get("paid") is not None and not (re.fullmatch("[A-Z]{3,4}", x["paid"]["code"]) and n(x["paid"]["amount"])): raise ValueError("not a payment")
    for x in g["log"]:
        if not (key(x.get("id")) and key(x.get("b")) and n(x.get("at", 0)) and word(x.get("from", "")) and word(x.get("mv", ""), 250)): raise ValueError("not a line")
def book(code, today): return dict(none=True, what="goal", price=100, by=words._on(today, 12).isoformat(), have=0, log=[], out=[], base=0, slow=0, good=100, must=0, keep=None, code=code, pic=None)
