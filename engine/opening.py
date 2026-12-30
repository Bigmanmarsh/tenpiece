"""Reads the first thing someone says: 'I want a car for 4.5m by December. Slow months 400k, good ones 1.6m, bills 250k.'
Plain rules, no AI. It gives back what it understood and what it still has to ask."""
import re
import words
AMOUNT = words.MONEY
CUT = re.compile(r"[;\n]+|[.!?]+(?=\s|$)|,(?!\d{3}\b)\s*|\s+(?:and|but|then|while|plus|though)\s+(?!a half|\d+\s*(?:/|days?))", re.I)
KINDS = [("must", r"\b(rent|bills?|must|expenses?|family|feeding|upkeep|dependants|living costs?|cost of living|need to live|food|transport|to live on|have to pay|needs? to pay)\b"),
    ("have", r"\b(saved|already have|have already|i have|i'?ve got|put (it )?aside|set aside|in savings|so far|to start with)\b"),
    ("slow", r"\b(slow|bad|worst|low|lowest|lean|dry|quiet|poor|least|minimum|weak|rough)\b"), ("good", r"\b(good|best|great|high|highest|busy|strong|big|up to|most|maximum)\b"),
    ("income", r"\b(make|earn|making|earning|income|salary|get paid|paid|bring in|comes? in|a month|per month|monthly|every month|each month|month)\b"), ("price", r"\b(costs?|price|priced|worth|goes for|sells for|for|at)\b")]
GOAL = re.compile(r"\b(?:i(?:'d| would)? (?:really )?(?:want|wanna|need|like)|i'?m saving|i am saving|saving|save|trying|hoping|planning|dreaming)\b(?: up)?(?: to| for| of)?(?: (?:buy|get|own|save|pay|have|build|afford|do|go)(?: up)?(?: for| on| to)?)?\s+(.+)", re.I)
def goal(part):
    m = GOAL.search(part); t = m[1] if m else part; t = re.sub(r"^(?:to )?(?:buy|get|own|pay for)\s+", "", t, flags=re.I)
    t = re.split(r"\s+(?:for|at|by|before|in|within|costing|that(?:'s| is| costs?)|which|worth|until|on|from|with|around|about)\s+(?=[^a-z]{0,4}\d|the end|next|\d|" + words._mon + r"|around|about|a year|a month|(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve) )|\s+(?:costs?|goes for|is worth)\b", t, maxsplit=1, flags=re.I)[0]
    for a in reversed([a for a in AMOUNT.finditer(t) if a["sign"] or a["times"] or a["before"] or a["after"] or len(re.sub(r"\D", "", a["num"])) > 3]): t = t[:a.start()] + " " + t[a.end():]
    return re.sub(r"\s+(for|at|by|of|on|in)$", "", words.clean(t, 200), flags=re.I)[:40].strip()
def day(text, today):
    """Only dates that are said as a deadline: 'a month' in '400k a month' isn't one."""
    for m in sorted(re.finditer(r"\b(?:by|before|in|within|until|next|this)\s+[^,.;\n]{2,30}", text, re.I), key=lambda m: not re.match(r"by|before|until", m[0], re.I)):   # "a trip in June by May" is wanted by May
        bit = AMOUNT.sub(lambda a: " " if a["times"] or a["sign"] else a[0], m[0])
        if re.match(r"in (?:a|the|my|each|every) (?:\w+ )?months?\b", bit, re.I) and not re.match(r"in a months?\b", bit, re.I): continue
        if re.match(r"this (?:month|week)\b", bit, re.I): continue
        if d := words.when(bit, today):
            return words._on(d, 12) if (d - today).days < 21 and not re.search(r"\d|day|week", bit) else d   # "by December", said at the end of December
    return None
def read(text, today):
    """{what, price, by, slow, good, must, have, code} as far as it was said (amounts in hundredths), and the names of what is missing."""
    text = words.digits(re.sub(r"\s+", " ", text.replace("\u2019", "'").replace("\n", ". "))).strip()[:500]; out, codes, last = {}, [], None
    d = day(text, today)
    if d: out["by"] = d.isoformat()
    joined = re.sub(rf"({AMOUNT.pattern})\s*(?:to|-|\u2013|and|or)\s*(?=[^\w\s]?\s?\d)", lambda m: m[0] if not (m["times"] or m["sign"] or m["num"]) else re.sub(r"\s*(to|-|\u2013|and|or)\s*$", " ~ ", m[0], flags=re.I), text, flags=re.I) if re.search(r"\bbetween\b|\d\s*[kmKM]?\s*(?:to|-|\u2013)\s*[^\w\s]?\d", text) else text
    joined = re.sub(rf"({GOAL.pattern[:-4]}[^,.;\d]{{2,40}}?)\s+and\s+(?!i\b|i'|my\b|we\b|make|earn|get\b|need|have|put|save)(?=[^,.;\d]{{2,30}}?\s(?:for|at|costs?|by)\s)", r"\1 & ", joined, flags=re.I)   # 'a fridge and a freezer for 900k' is one goal
    parts = [p.strip() for p in CUT.split(joined) if p and p.strip()]
    carry = ""
    for part in parts:
        found = [a for a in AMOUNT.finditer(part) if a["sign"] or a["times"] or a["before"] or a["after"] or (words._value(a["num"], "") >= 1000 and not re.fullmatch(r"(19|20)\d\d", a["num"]))]
        if not found: carry = "" if GOAL.search(part) else carry + " " + part; continue
        at, lead, carry = 0, carry, ""; name = goal(part) if GOAL.search(part) else ""
        for i, a in enumerate(found):
            end = found[i + 1].start() if i + 1 < len(found) else len(part); before, behind = (lead + " " if not i else "") + part[at:a.start()], part[a.end():end]; at = a.end()
            if part[:a.start()].rstrip().endswith("~") and last in ("slow", "income"): kind = "good"
            else:
                if behind.strip() == "~": behind = part[found[i + 1].end():found[i + 2].start() if i + 2 < len(found) else len(part)]
                near = behind if i + 1 < len(found) and not before.strip() else before + " | " + behind
                if len(found) > 1 and re.search(r"\b(a|per|every|each) month\b|\bmonthly\b", behind, re.I) and not re.search(r"\b(rent|bills?|expenses?)\b", before, re.I): near = behind
                if name: near = near.replace(name, " ")   # 'a good bike' says nothing about a good month
                kind = next((k for k, rule in KINDS if re.search(rule, near, re.I)), None)
            if kind == "income": kind = "slow" if "slow" not in out else "good" if "good" not in out else None
            if kind == "price" and "price" in out: kind = None
            if kind is None: kind = "good" if last in ("slow", "income") and "good" not in out else "price" if "price" not in out else None
            last = kind
            if not kind: continue
            t = (a["times"] or "").lower(); v = words._value(a["num"], t) * words.TIMES.get(t, 1)
            if v >= 1e13 or not v and kind == "price": continue
            out.setdefault(kind, round(v * 100)); cur = words.amounts(a[0]); cur and cur[0][1] and codes.append(cur[0][1])
    first = next((p for p in parts if GOAL.search(p)), parts[0] if parts else ""); w = goal(first) if parts and (GOAL.search(first) or not AMOUNT.match(first)) else ""
    if w and not re.fullmatch(r"(?:i|my|a|the|for|it|money|to)?", w, re.I): out["what"] = w
    if re.search(r"\b(no|zero|nothing|haven'?t)\b[^,.]{0,20}\b(saved|savings|put aside)\b|\bfrom (scratch|zero)\b", text, re.I): out.setdefault("have", 0)
    if re.search(r"\bno (bills|rent|expenses)\b|\bnothing to pay\b", text, re.I): out.setdefault("must", 0)
    if "slow" in out or "good" in out: a, b = out.get("slow", out.get("good")), out.get("good", out.get("slow")); out["slow"], out["good"] = min(a, b), max(a, b)
    if "slow" in out and not out["good"]: del out["slow"], out["good"]   # nobody can plan with no money at all
    if codes: out["code"] = max(set(codes), key=codes.count)
    return out, [k for k in ("what", "price", "slow", "must") if k not in out]
