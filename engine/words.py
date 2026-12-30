"""Turns a text message into something the planner can use. Plain rules, so the same words always mean the same thing."""
import calendar, re
from datetime import date, timedelta

SIGNS = {"₦": "NGN", "#": "NGN", "$": "USD", "£": "GBP", "€": "EUR", "₹": "INR", "¥": "JPY", "GH₵": "GHS", "₵": "GHS", "₩": "KRW", "₱": "PHP", "₫": "VND", "₺": "TRY", "₪": "ILS"}
NAMES = {"naira": "NGN", "dollar": "USD", "dollars": "USD", "bucks": "USD", "pound": "GBP", "pounds": "GBP", "quid": "GBP", "euro": "EUR", "euros": "EUR", "cedi": "GHS", "cedis": "GHS", "rand": "ZAR", "rupee": "INR", "rupees": "INR", "yen": "JPY", "ksh": "KES", "tether": "USDT", "usdt": "USDT", "usdc": "USDC"}
CODES = set("NGN USD GBP EUR GHS KES ZAR INR JPY CNY CAD AUD NZD CHF SEK NOK DKK PLN CZK HUF RON UAH TRY ILS AED SAR QAR KWD EGP MAD UGX TZS RWF ETB ZMW XAF XOF BRL MXN ARS CLP COP PEN IDR PHP PKR BDT LKR VND THB MYR SGD HKD KRW TWD".split()) | {"USDT", "USDC"}
SHOW = {"NGN": "₦", "USD": "$", "GBP": "£", "EUR": "€", "INR": "₹", "JPY": "¥", "GHS": "GH₵", "KRW": "₩", "PHP": "₱", "VND": "₫", "TRY": "₺", "ILS": "₪", "ZAR": "R ", "BRL": "R$", "CAD": "$", "AUD": "$", "NZD": "$", "IDR": "Rp "}
TIMES = {"k": 1e3, "thousand": 1e3, "grand": 1e3, "m": 1e6, "mil": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}
_word = "|".join(sorted(list(NAMES) + [c.lower() for c in CODES], key=len, reverse=True))
MONEY = re.compile(rf"(?<![\w.,])(?:(?P<sign>GH₵|[₦#$£€₹¥₵₩₱₫₺₪])\s*|(?P<n>n)(?=\d)|(?P<before>{_word})\s*)?(?P<num>\d{{1,3}}(?:[ ,.]\d{{3}})+(?:[.,]\d{{1,2}})?|\d+(?:[.,]\d+)?)\s*(?P<times>thousand|million|billion|grand|mil|bn|k|m|b)?(?![\w%])(?:\s*(?P<after>{_word})\b)?", re.I)

def clean(text, most=40):
    """A name someone gave a thing, in any language, without the signs that would confuse a sentence."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>{}\[\]()\"\u201c\u201d;|\\/*=~`^!?.,:]", " ", text)).strip(" -")[:most].strip()
def said(name, text):
    """Whether this name is in the text, as whole words."""
    return bool(name) and bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I))
def _value(s, times):
    if times and re.fullmatch(r"\d+[.,]\d+", s): return float(s.replace(",", "."))   # 1.25m
    last = max(s.rfind("."), s.rfind(",")); tail = len(s) - last - 1
    if last >= 0 and 0 < tail < 3: return float(re.sub(r"\D", "", s[:last]) + "." + s[last + 1:])
    return float(re.sub(r"\D", "", s))

def amounts(text):
    """Every amount in the text: (whole units, currency or None). Things like 'iPhone 17' only count when nothing clearer is there."""
    sure, maybe = [], []
    for m in MONEY.finditer(text):
        t = (m["times"] or "").lower(); v = _value(m["num"], t) * TIMES.get(t, 1)
        word = (m["before"] or m["after"] or "").lower(); cur = SIGNS.get((m["sign"] or "").upper()) or ("NGN" if m["n"] else None) or NAMES.get(word) or (word.upper() if word.upper() in CODES else None)
        year = not cur and not t and re.fullmatch(r"(19|20)\d\d", m["num"])
        if 0 < v < 1e13: (sure if cur or t or (v >= 1000 and not year) else maybe).append((v, cur))
    return sure or maybe

SMALL = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())} | {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if i > 1}
_num = "|".join(sorted(SMALL, key=len, reverse=True))
SPOKEN = re.compile(rf"\b(?:half a million|(?:(?:{_num}|a|hundred|thousand|million|billion|point)[\s-]+(?:and\s+(?=(?:{_num}|hundred)\b))?)*(?:hundred|thousand|million|billion)(?:[\s-]+(?:and\s+)?(?:{_num}|hundred|thousand)\b)*)\b", re.I)
def digits(text):
    """'two hundred and fifty thousand' becomes 250000. Only when a hundred, thousand or million is said."""
    def go(m):
        t = m[0].lower()
        if t == "half a million": return "500000"
        total, now, after = 0, 0, 0
        for w in re.findall(r"[a-z]+", t):
            if w == "a": now = now or 1
            elif w == "and": continue
            elif w == "point": after = .1
            elif w in SMALL: now, after = (now + SMALL[w] * after, after / 10) if after else (now + SMALL[w], 0)
            elif w == "hundred": now = (now or 1) * 100
            else: total += (now or 1) * TIMES[w]; now, after = 0, 0
        n = total + now; return f"{n:.0f}" if n == int(n) else str(n)
    text = re.sub(rf"\b((?:{_num})(?:[\s-](?:{_num}))?)\s?(k|grand)\b", lambda m: f"{sum(SMALL[w] for w in re.findall('[a-z]+', m[1].lower()))}k", text, flags=re.I)   # 'fifty k'
    return SPOKEN.sub(lambda m: m[0] if re.search(r"\d\s*$", text[:m.start()]) else go(m), text)

def show(cents, code):
    """₦1,500 or $87.50"""
    n = round(cents) if abs(cents) < 1e4 else round(cents / 100) * 100
    return ("-" if n < 0 else "") + SHOW.get(code, code + " ") + (f"{abs(n) // 100:,}" if n % 100 == 0 else f"{abs(n) / 100:,.2f}")

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m} | {"sept": 9}
_mon = "|".join(sorted(MONTHS, key=len, reverse=True))
def _on(d, months):
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12); return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))
def _end(y, m): return date(y, m, calendar.monthrange(y, m)[1])

def when(text, today):
    """A future date from words like 'December 2027', '25 Dec', 'in 8 months' or '2027-12-25'. None if there isn't one."""
    t, d = text.lower(), None
    try:
        if m := re.search(r"\b(\d{4})-(\d\d?)-(\d\d?)\b", t): d = date(int(m[1]), int(m[2]), int(m[3]))
        elif m := re.search(r"\b(\d\d?)[/.](\d\d?)[/.](\d{4})\b", t): a, b = int(m[1]), int(m[2]); d = date(int(m[3]), a, b) if b > 12 else date(int(m[3]), b, a)
        elif m := re.search(rf"\b(\d\d?)(?:st|nd|rd|th)?\s+(?:of\s+)?({_mon})\b(?:,?\s+(\d{{4}}))?", t) or re.search(rf"\b(?P<mo>{_mon})\s+(?P<da>\d\d?)(?:st|nd|rd|th)?\b(?!\d)(?:,?\s+(?P<ye>\d{{4}}))?", t):
            g = m.groupdict(); da, mo, ye = (g["da"], g["mo"], g["ye"]) if g else (m[1], m[2], m[3]); d = date(int(ye or today.year), MONTHS[mo], int(da)); d = d if ye or d > today else d.replace(year=d.year + 1)
        elif m := re.search(rf"\b({_mon})\b(?:\s+(\d{{4}}|next year))?", t):
            y = int(m[2]) if m[2] and m[2].isdigit() else today.year + bool(m[2]); d = _end(y, MONTHS[m[1]]); d = d if m[2] or d > today + timedelta(days=60 if f"next {m[1]}" in t else 0) else _end(y + 1, MONTHS[m[1]])
        elif m := re.search(r"\b(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s+(day|week|month|year)s?\b", t):
            n = int(m[1]) if m[1].isdigit() else {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12}[m[1]]
            d = None if n > 400 else today + timedelta(days=n * (7 if m[2] == "week" else 1)) if m[2] in ("day", "week") else _on(today, n * (12 if m[2] == "year" else 1))
        elif m := re.search(r"\b(christmas|xmas|new year'?s?( day| eve)?)\b(.*\bnext year\b)?", t): x = (12, 25) if m[1][0] in "cx" else (12, 31); y = today.year + bool(m[3]); d = date(y, *x); d = d if d > today else d.replace(year=y + 1)
        elif "next month" in t: d = _on(today, 1)
        elif re.search(r"end of (the |this )?year", t): d = date(today.year, 12, 31)
        elif "next year" in t: d = _on(today, 12)
        elif m := re.fullmatch(r"\s*(?:by |in )?(20\d\d)\s*", t): d = date(int(m[1]), 12, 31)
    except ValueError: return None
    return d if d and today < d < today + timedelta(days=365 * 30) else None

RULES = [(k, re.compile(p, re.I)) for k, p in [
    ("help", r"^/?(help|menu|commands?|hi|hello|hey|what can you do)\b[\s!?.]*$"), ("undo", r"^/?(undo|cancel that|remove that|that was wrong)\b"), ("forget", r"^/?(delete|forget) (me|my (account|plan|data)|everything)\b|^/(delete|forget)\b"),
    ("mute", r"^/?(stop|pause|mute|quiet)( (it|please|now|reminders?|the reminders|messages|notifications|messaging|reminding|texting|me))*\W*$|stop (messaging|reminding|texting)"), ("wake", r"^/?(resume|unmute|remind me)\b|(start|turn on|resume) (the |my )?remind"), ("new", r"^/?new( plan| goal)?[\s.!]*$|start (again|over)|change (my|the) goal"), ("web", r"^/?(web|website|site|open (my )?plan)\b"),
    ("wallet", r"^(?!.*\d).*\b(how much|what|what'?s|show|stats|statistics|records?|history|balance|left|summary|report)\b.*\bwallets?\b|^/?wallets?[\s?.!]*$|^(?!.*\d).*\bwallets?\b.*\b(this week|last week|balance|stats|statistics|records?|report)\b"),
    ("made", r"\bhow much (money )?(have|did|do) i (made|make|earn(ed)?|got|gotten|received?)\b|^(?!.*\d).*\b(made|earned|income|total)\b.*\bthis year\b"),
    ("must", r"\bmust[- ]?pays?\b.*\d|\b(rent|bills)\b.*\b(is|are) now\b"), ("slow", r"\b(slow|bad|worst|low) month"), ("good", r"\b(good|best|great|high) month"), ("price", r"\b(it|car|price|goal|that)\b.*\b(now costs?|costs? .*now|price is|is now|went up|went down)\b|^(new )?price\b|\b(change|set|make|update) (the |its |my )?price\b"),
    ("by", r"^(i want it|get it|move it|change (the|my) date|new date|deadline)\b"),
    ("whatif", r"\b(what if|if i (get|got|make|made|receive|earn)|how much (should|do|must|can) i (save|put|keep|move|spend).*(from|of|out of))\b"),
    ("buy", r"\b(can|could|should|may) i\b.*\b(buy|get|afford|spend|order|pay for|go for)\b|\b(want|wanna|need|like|thinking (of|about)|planning) (to |a |of |about )?(buy|buying|getting|get|order|ordering)\b|\b(afford|worth buying)\b|\bis it (ok|okay|fine)\b|\b(good|bad|smart|stupid) idea\b(?=.*\d)|\bthinking (of|about) \w+ing\b(?=.*\d)"),
    ("took", r"\b(took|take|taken|removed?|withdrew|withdraw|used|spent|borrowed)\b.*\b(from|out of)\b.*\b(savings?|saved|pot|goal|car|put aside|it)\b"),
    ("status", r"\bwhen (will|do|can) i\b"),
    ("spent", r"\b(spent|used up|blew) (some|all|most|part) of\b"),
    ("later", r"(?=.*\b(paid|pay|payment|money|salary|client|customer|boss|transfer|alert|send|sent|land|come|arrive|receiv\w*|get|got|expect\w*|\d)\b)(?!.*\b(fees?|rent|bills?|school|costs?|save|saving|think|feel|if)\b).*\b(will|'ll|gonna|going to|expect(ing)?|hop(e|ing)|might|supposed to|should be|tomorrow|next (week|month)|soon|have ?n[o']t|didn'?t|not yet|no money|nothing|never)\b"),
    ("saved", r"^(?!\W*(how|what|when|have i)\b.*).*\b(saved|put aside|set aside|moved|kept aside|added)\b"), ("spent", r"\b(bought|spent|paid for|purchased|ordered)\b"),
    ("landed", r"\b(got|gotten|received?|recieved|landed|came in|come in|entered|earned|made|credited?|paid|alert|income|salary|sent me|just in|cashed|won|collected)\b"),
    ("status", r"\b(how am i|how far|progress|status|balance|how('s| is) (it|my|the)|how much (have|is|do i have|left|more|remains?)|where am i|when (will|do) i|on track|summary|show me|progress|how much have i (saved|put aside)( so far| already| now)?\W*$|how (long|soon) (until|till|before)|(which|what) (day|date|month) (am i|will i|do i|is)|how much more)\b|^/?(plan|status)\b")]]

def read(text):
    """What the message is about, and the amounts in it."""
    found = amounts(text)
    for kind, rule in RULES:
        if rule.search(text):
            if kind == "later" and re.search(r"\b(just|finally) (got|received|landed)\b", text, re.I): continue
            return kind, found
    rest = MONEY.sub("", text).strip(" .!?")
    return ("amount" if found and len(rest) < 3 else "unsure"), found
