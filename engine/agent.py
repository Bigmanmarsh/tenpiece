"""The savings agent that lives in Telegram. It listens for money landing, does the split, keeps the picture and speaks up when you forget.
All the numbers come from planner.py. Nothing here moves money."""
import base64, io, json, os, re, sys, threading, time, urllib.error, urllib.request, uuid, zlib
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import accounts, brain, calls, goals, ledger, opening, cloud, mind, lives, picture, planner, push, rates, records, wallets, words
from accounts import setting
from words import show

# ---- Telegram. On a Sprite, TELEGRAM_URL is the connector's address, so the bot's key never reaches this code.
def reach(kind="URL"):
    if setting("TELEGRAM_" + kind): return setting("TELEGRAM_" + kind).rstrip("/")
    key = setting("TELEGRAM_BOT_TOKEN"); return key and "https://api.telegram.org/" + ("file/" if kind == "FILES" else "") + "bot" + key
on = lambda: bool(reach())
class Blocked(Exception): pass
class Failed(Exception): pass

def call(method, data=None, photo=None, wait=20):
    if photo:
        edge = uuid.uuid4().hex; body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v if isinstance(v, (str, int)) else json.dumps(v)}\r\n'.encode() for k, v in data.items())
        body += f'--{edge}\r\nContent-Disposition: form-data; name="photo"; filename="plan.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + photo + f"\r\n--{edge}--\r\n".encode(); kind = "multipart/form-data; boundary=" + edge
    else: body, kind = json.dumps(data or {}).encode(), "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{reach()}/{method}", data=body, headers={"Content-Type": kind, "User-Agent": "savings-planner/1.0"}), timeout=wait) as r: return json.loads(r.read())["result"]
    except urllib.error.HTTPError as e:
        if e.code == 403: raise Blocked from None
        raise Failed(f"{method} {e.code}") from None      # never the address: it can hold the key
    except (OSError, ValueError, KeyError) as e: raise Failed(f"{method} {type(e).__name__}") from None

def keys(rows): return {"reply_markup": {"inline_keyboard": [[{"text": t, **({"url": d} if d.startswith("https://") else {"callback_data": d})} for t, d in row] for row in rows]}} if rows else {}
def say(chat, text, rows=None): call("sendMessage", dict(chat_id=chat, text=text, link_preview_options={"is_disabled": True}, **keys(rows)))
def say_with_picture(chat, plan, text, rows=None, more=0):
    try: call("sendPhoto", dict(chat_id=chat, caption=text, **keys(rows)), picture.draw(bare(plan), plan.get("pic"), bool(re.search(r"\b(car|suv|jeep|sedan)\b", plan["what"], re.I)), saved(plan) / plan["price"], more / plan["price"]))
    except Failed as e: print("picture not sent:", e, flush=True); say(chat, text, rows)

# ---- The plan, in the same shape the website uses
saved = lambda g: g["have"] + sum(x["car"] for x in g["log"])
bare = lambda g: re.sub(r"^(a|an|my|the|some)\s+", "", g["what"].strip(), flags=re.I) or "goal"
the = lambda g: "the " + bare(g)
code_of = lambda g: g.get("code") or "NGN"
long = lambda d: (d := d if isinstance(d, date) else date.fromisoformat(d)) and f"{d.day} {d:%B %Y}"
zone = records.zone
HOME = {"NGN": "Africa/Lagos", "GHS": "Africa/Accra", "KES": "Africa/Nairobi", "ZAR": "Africa/Johannesburg", "GBP": "Europe/London", "EUR": "Europe/Paris", "INR": "Asia/Kolkata", "USD": "America/New_York"}
def sums(g, today, landed=0, extra=0):
    by = max(date.fromisoformat(g["by"]), today + timedelta(days=30)); p = planner.make(g["slow"], g["good"], g["must"], g["price"], saved(g), by, today, g.get("keep"), extra, goals.line(g, today))
    return p, planner.split(landed, p)
def outlook(g, today):
    p, _ = sums(g, today)
    if not p["need"]: return f"You have all the money for {the(g)}. You did it!"
    if not p["date"]: return f"At this pace {the(g)} is more than four years away. A later date or a smaller price would help."
    return f"Put aside {round(p['keep'] * 100)}% of every payment and {the(g)} is yours by {long(p['date'])}." + then(g, p)
def then(g, p):
    """The goals waiting behind the first one, each with its day."""
    return "".join(f" {'Then' if not i else 'After that,'} {goals.the(n)} " + (f"by {long(d)}." if d else "is more than four years away.") for i, (n, d) in enumerate(zip(g.get("next") or [], p["behind"])))
def progress(g): return f"{show(saved(g), code_of(g))} of {show(g['price'], code_of(g))} put aside, {int(max(0, saved(g)) / g['price'] * 100)}% of {the(g)}."
def paid_for(g, today):
    """The goal on top is bought, so its price is money spent, and the next one steps up."""
    x = dict(t=today.isoformat(), amount=g["price"], what=words.clean(bare(g)), kind=ledger.kind_of(g["what"]), id=uuid.uuid4().hex[:8], at=round(time.time())); b = ledger.base(g)
    if goals.on(g, today): g["base"] = b; g["out"] = ledger.outs(g) + [x]
def made(g, year):
    """Everything that came in this year: (total, how much of it their wallets reported)."""
    log, e = [x for x in g["log"] if x["t"].startswith(str(year))], g.get("earlier") or {}
    return sum(x["amount"] for x in log) + (e.get("amount", 0) if e.get("year") == year else 0), sum(x["amount"] for x in log if x.get("via"))
brain.A = calls.A = mind.A = ledger.A = sys.modules[__name__]; calls.B = mind.B = ledger.B = brain; calls.L = mind.L = ledger; ledger.C = calls
# 'I also want to save for a laptop', 'another goal: a laptop', 'I'm saving for a laptop too'
ALSO = re.compile(r"\b(also|as well|at the same time|on top of (that|it))\b.*\b(sav(e|ing)|goal)\b|\b(sav(e|ing)|goal)\b.*\b(also|as well|too(?!\s+(?:much|many|hard|little|long|high|low|big|small|late|soon|far|slow|fast))|at the same time)\b|\balso (want|need|would like)\b(?!\W*to (?!save|get|have|own|go|travel|build|start|visit)\w)(?!\D{0,4}\d)(?!.*\b(to )?(buy|spend|order)\b)|\b(add|another|second|extra|more|other|multiple|several|two|three) (savings? )?goals?\b|\b(save|saving) for (something|another thing|other things|two|more things)\b", re.I)
ALSO_WORDS = re.compile(r"\b(also|as well|too|at the same time|please)\b|\b(can i |i want to |i'd like to )?(add|set|have|start|make)?\s*(another|a second|second|an extra|extra|a new|more|multiple|several|two|three|other) (savings? )?goals?\b\s*[:,-]?\s*(is|of|for|to)?|\b(save|saving) for (something|another thing|other things|more things)( else)?\b", re.I)
MORE = re.compile(r"\b(add|have|set|save for|make)\b.{0,20}\b(another|more|second|multiple|several|two|other)\b.{0,12}\b(goals?|things?)\b", re.I)
ASKED = re.compile(r"^\W*(how (much|do|long|many)|what|when|why|who)\b|\b(got|received|landed|came in|took)\b", re.I)

INSTEAD = re.compile(r"\b(?:want|get|buy|save for|saving for)\s+(?:to (?:buy|get|save for)\s+)?((?:(?!\b(?:but|because|instead)\b).){2,40}?)\s+instead\b", re.I)
OTHERS = re.compile(r"\b(lend|lent|borrow\w*|loans?|giv\w+|gift|fees?|rent|bills?|hospital|medicine|owe\w*|debts?|fine|invest\w*|instead|friend|cheaper|or)\b", re.I)
AGAIN = re.compile(r"\b(repeat (that|it|yourself)|say (that|it) again|come again|what did you (just )?say)\b|^\W*(pardon|sorry what|repeat)\W*$", re.I)
FUTURE_ME = re.compile(r"\b(talk|speak|call|ring|phone|hear|connect)\b.{0,12}\b(the )?(future|older) (me|self|version)\b|\b(talk|speak) to myself\b|\bme from the future\b|\b(call|ring|phone) me\b", re.I)
WHO = re.compile(r"\bwho (are|r) (you|u)\b|\bwhat are you\W*$|\bwhat can you (do|help)\b|\bwhat('s| is) (tenpiece|this app)\b", re.I)
mark = lambda n: f"{zlib.crc32(n['what'].encode()) & 0xffff:04x}"   # so an old button never removes a different goal
HELP = """Text me the way you'd text a friend:

"I got 200k" and I'll split it for you
"Can I buy shoes for 45k?" and I'll tell you what it does to your goal
"I took 20k from my savings" if you had to
"I also want to save for a laptop" to add another goal
"How am I doing?" for your progress
"Undo" to take back the last one

You can also send me a photo of what you're saving for. Say "stop" to end my reminders, or "new goal" to start again."""

class Talk:
    """One chat, one message at a time."""
    lost = deep = False   # lost: nothing here could read the message
    on = None         # the day money landed, when that was not today
    via = mv = None   # the wallet a payment came through, and its line in the records
    src = ""          # who a payment came from
    def week(self): return ""
    def __init__(self, chat, name=""):
        with accounts.db() as c: r = c.execute("select person,zone,state,muted from chats where chat=?", (chat,)).fetchone()
        self.chat, self.name = chat, name[:40]; self.paid, self.about = None, ""; self.who, self.zone, self.muted = (r[0], r[1], r[3]) if r else (None, "UTC", 0); self.state = json.loads(r[2]) if r else {}
        p = self.who and accounts.by_id(self.who); self.plan = p and p["plan"]
    @property
    def today(self): return datetime.now(zone(self.zone)).date()
    def join(self, who, tz):
        old = self.who; self.who = who; self.zone = tz or self.zone
        with accounts.db() as c, c:
            c.execute("insert into chats(chat,person,zone) values(?,?,?) on conflict(chat) do update set person=excluded.person, zone=excluded.zone, muted=0", (self.chat, who, self.zone))
            if self.name: c.execute("update people set name=? where id=? and name=''", (self.name, who))
            if old and old != who and accounts.guest(old) and not c.execute("select 1 from chats where person=?", (old,)).fetchone(): c.execute("delete from people where id=?", (old,))
        self.plan = accounts.by_id(who)["plan"]; self.muted = 0
    def keep(self):
        with accounts.db() as c, c: c.execute("update chats set state=?, muted=?, zone=? where chat=?", (json.dumps(self.state, ensure_ascii=False), self.muted, self.zone, self.chat))
    def edit(self, how):
        def go(g):
            g = json.loads(json.dumps(g)); how(g); return g
        self.plan = accounts.change(self.who, go); return self.plan
    def add(self, car, amount=0, paid=None, k=None):
        """Writes down money that came in and what was put aside from it. What the top goal doesn't need goes to the next one.
        k is a payment that is already in the book: then only what was put aside is added to it."""
        car, more = goals.share(self.plan, round(car)); old = next((i for i, x in enumerate(self.plan["log"]) if k and x.get("id") == k), None)
        if old is not None and old >= self.plan.get("since", 0): return self.edit(lambda g: g["log"][old].update(car=car, **({"more": more} if more else {})))
        if old is not None: amount, paid = 0, None
        return self.edit(lambda g: g["log"].append(dict(id=uuid.uuid4().hex[:8] if old is not None or not k else k, at=round(time.time()), **({"from": self.src[:60]} if self.src and amount else {}), **({"mv": self.mv} if self.mv else {}), t=(self.on or self.today).isoformat(), amount=round(amount), car=car, **({"more": more} if more else {}), **({"paid": paid} if paid else {}), **({"via": self.via} if self.via else {}))))
    def say(self, text, rows=None): say(self.chat, text, rows)
    def show(self, text, rows=None, more=0): say_with_picture(self.chat, self.plan, text, rows, more)

    # -- starting a plan in the chat
    STEPS = ["what", "price", "by", "slow", "good", "must", "have"]
    ASK = dict(what="What are you saving for? For example: a Toyota Corolla", price="What does it cost? Add the currency, like ₦4.5m or $900.", by="When do you want it? For example: December 2027, or in 8 months.",
        slow="How much do you make in a slow month? A rough guess is fine.", good="And in a good month?", must="How much must you pay every month? Think rent, food at home, bills, transport and family.", have="Last one. How much have you already put aside for it? Say 0 if you're just starting.")
    def begin(self, hello=True):
        self.state = {**self.state, "ask": "what", "draft": {}}
        self.say((f"Hi{' ' + self.name if self.name else ''}! I'm Tenpiece. I help you save for something big when your money comes in bits. Each time you get paid, I'll tell you what to put aside, what your must-pays need and what's free to spend.\n\nSeven quick questions. " if hello else "") + self.ASK["what"])
    def answer(self, text):
        step, d = self.state["ask"], self.state["draft"]
        if step == "what":
            if not text.strip() or words.amounts(text) and len(text) < 4: return self.say(self.ASK["what"])
            d["what"] = re.sub(r"^(i want|i'm saving for|im saving for|saving for|for)\s+(to (buy|get)\s+)?", "", text.strip(), flags=re.I)[:40]
        elif step == "by":
            w = words.when(text, self.today)
            if not w: return self.say("I couldn't read that as a date in the future. Try something like December 2027, or in 8 months.")
            d["by"] = w.isoformat()
        elif step == "code":
            c = next((c for c in re.findall(r"[A-Z]{3,4}", text.upper()) if c in words.CODES), None) or words.SIGNS.get(text.strip()) or words.NAMES.get(text.strip().lower())
            if not c: return self.say("Type the three-letter code, like NGN, USD, GBP or KES.")
            d["code"] = c
        else:
            a = words.amounts(text); zero = re.search(r"\b(0|zero|none|nothing|no|nil)\b", text, re.I) and step in ("must", "have")
            if not a and not zero or a and a[0][0] <= 0: return self.say("I need a number for that one. " + self.ASK[step])
            v, cur = a[0] if a else (0, None)
            d[step] = round(v * 100)
            if step != "price" and cur and cur != d["code"]:
                r = rates.rate(cur, d["code"])
                if not r: d.pop(step); return self.say(f"Your goal is in {d['code']} and I can't get today's rate, so please give me that in {d['code']}.")
                d[step] = rates.swap(v, r); self.about = f"That's about {show(d[step], d['code'])}. "
            if step == "price" and cur: d["code"] = cur
        if "price" in d and "code" not in d:
            self.state["ask"] = "code"; return self.say("Which currency is that?", [[("₦ Naira", "cur:NGN"), ("$ Dollar", "cur:USD"), ("£ Pound", "cur:GBP")], [("€ Euro", "cur:EUR"), ("GH₵ Cedi", "cur:GHS"), ("KES Shilling", "cur:KES")], [("USDT", "cur:USDT"), ("Another one", "cur:other")]])
        left = [s for s in self.STEPS if s not in d]
        if left: self.state["ask"] = left[0]; return self.say(self.about + self.ASK[left[0]])
        if d["slow"] > d["good"]: d["slow"], d["good"] = d["good"], d["slow"]
        g = dict(what=d["what"], price=d["price"], by=d["by"], have=d["have"], log=[], pic=None, keep=None, slow=d["slow"], good=d["good"], must=d["must"], code=d["code"])
        if self.zone == "UTC": self.zone = HOME.get(g["code"], "UTC")
        self.plan = accounts.change(self.who, lambda _: g); self.state = {"heard": time.time()}
        self.show(outlook(g, self.today) + "\n\nWhen money lands, just text me the amount, like \"I got 200k\". You can also send me a photo of " + the(g) + " and I'll use it.", self.door())
    def door(self):
        """A button that opens the same plan on the website. Telegram only allows public addresses."""
        if not accounts.site().startswith("https://"): return []
        with accounts.db() as c, c: k = accounts.code(c, self.who, "web", minutes=60)
        return [[("Open it on the website", accounts.site() + "/?chat=" + k)]]

    # -- money
    def one(self, found, ask):
        """A single amount in the plan's own currency, as hundredths. Otherwise says what is missing and gives None."""
        mine = code_of(self.plan); found = list(dict.fromkeys(found))
        if len(found) > 1: self.say("I see more than one amount there. Send them to me one at a time."); return None
        if not found or found[0][0] <= 0: self.state["ask"] = ask; self.say({"landed": "Nice! How much came in?", "buy": "How much does it cost?"}.get(ask, "How much was it?")); return None
        v, cur = found[0]
        if cur and cur != mine:
            r = rates.rate(cur, mine)
            if not r: self.state["ask"] = ask; self.say(f"Your plan is in {mine}, and I can't get today's rate. How much is that in {mine}?"); return None
            c = rates.swap(v, r); self.paid = dict(code=cur, amount=v); each = rates.swap(1, r)
            self.about = f"{show(v * 100, cur)} is about {show(c, mine)}" + (f" (1 {cur} is about {show(each, mine)}, rate from {long(r['day'])})" if each >= 1 else "") + ".\n\n"; return c
        return round(v * 100)
    def landed(self, cents, only_asking=False):
        g, m = self.plan, code_of(self.plan); p, s = sums(g, self.today, cents); more = s.get("more", 0); aside = s["car"] + more; k = uuid.uuid4().hex[:8]; n = len(g["log"])
        if not only_asking: self.add(0, cents, self.paid, k)   # it is earned the moment it lands, whatever they put aside
        if not p["need"] and not p["past"]: return self.say(self.about + f"You already have all the money for {the(g)}, so this one is yours. Say \"new goal\" when you want to save for the next thing.")
        if p["tight"] and p["must"] + p["keep"] > 1: note = "\n\nThis is tight. Pay your must-pays first."
        else: note = ""
        text = self.about + f"{'If ' if only_asking else ''}{show(cents, m)} {'lands' if only_asking else 'landed' + (f' on {long(self.on)}' if self.on else '')}{', here is' if only_asking else '. Here is'} the split:\n\n" + (f"{show(s['car'], m)} for {the(g)}\n" if s["car"] or not more else "") + (f"{show(more, m)} for {goals.the(self.behind())}, which is next\n" if more else "") + f"{show(s['must'], m)} for must-pays\n{show(s['free'], m)} free to spend{note}" + ("" if only_asking else f"\n\nThat makes {show(ledger.earned(self.plan, *ledger.month_of(self.today)), m)} earned this month." if ledger.earned(self.plan, *ledger.month_of(self.today)) > cents else "")
        if only_asking: return self.show(text, more=s["car"])
        if not aside: return self.say(text + "\n\nYour must-pays need all of it, so there's nothing to put aside this time.")
        self.state["wait"] = (self.state.get("wait", []) + [dict(id=k, amount=cents, car=aside, at=time.time(), paid=self.paid, n=n, log=True, **({"via": self.via} if self.via else {}), **({"mv": self.mv} if self.mv else {}), **({"on": self.on.isoformat()} if self.on else {}))])[-8:]; self.state["heard"] = time.time()
        self.show(text + f"\n\nMove the {show(aside, m)} before anything else, then tap the button. The yellow part is what it adds.", [[(f"I've moved {show(aside, m)}", "did:" + k)], [("I moved a different amount", "part:" + k), ("Not this time", "skip:" + k)]] + ([[(f"I got a different amount in {m}", "swap:" + k)]] if self.paid else []), s["car"])
    def put(self, car, amount=0, paid=None, k=None):
        before = saved(self.plan); g = self.add(car, amount, paid, k); now = saved(g); self.state["last"] = time.time()
        if now >= g["price"]:
            if not g.get("next"): return self.show(f"That's it. You have the whole {show(g['price'], code_of(g))} for {the(g)}.\n\nIt came in bits and you kept every one of them. Go and get it!")
            n = self.behind(); has = goals.held(g["next"], goals.past(g))[g["next"].index(n)]
            return self.show((f"That's it. You have the whole {show(g['price'], code_of(g))} for {the(g)}.\n\nIt came in bits and you kept every one of them. Go and get it!" if before < g["price"] else "Done.") + f"\n\n{goals.the(n)[0].upper() + goals.the(n)[1:]} is next" + (f", and {show(has, code_of(g))} is already there for it." if has > 0 else "."), [[(f"Start on {goals.the(g['next'][0])}", "next:go")]])
        steps = [q for q in (75, 50, 25) if before / g["price"] * 100 < q <= now / g["price"] * 100]
        self.show((f"You just passed {steps[0]}%! " if steps else "Done. ") + progress(g) + "\n\n" + outlook(g, self.today))
    def buy(self, cents):
        g, m = self.plan, code_of(self.plan); p, _ = sums(g, self.today, extra=cents); t = the(g); spare = p["month"] * p["free"]
        if not p["need"]: return self.say(f"You already have the money for {t}, so that's up to you.")
        d = p["delay"]; hit = f"it pushes {t} more than four years away" if d is None else f"{t} still comes on time" if d < 1 else f"{t} comes {d:,} day{'s' * (d != 1)} later, on {long(p['later'])}"
        room = f"An average month leaves you about {show(spare, m)} free to spend, so it fits if you haven't used that yet. " if cents <= spare else f"That's more than the {show(spare, m)} an average month leaves you free to spend. " if spare > 0 else "Your plan leaves nothing free to spend right now. "
        self.say(f"{self.about}{room.strip()}\n\nIf it comes out of your savings instead, {hit}.")
    def took(self, cents):
        if cents > goals.pot(self.plan): return self.say(f"You have {show(goals.pot(self.plan), code_of(self.plan))} put aside, so I can't take out more than that.")
        if (left := max(0, saved(self.plan))) < cents and left < goals.pot(self.plan): self.about = f" {show(cents - left, code_of(self.plan))} of it came from what you had for the goals after {the(self.plan)}."
        g = self.add(-cents); self.show(f"Okay, I took {show(cents, code_of(g))} out. It happens.{self.about if self.about.startswith(" ") else ""} " + progress(g) + "\n\n" + outlook(g, self.today))
    def undo(self):
        if ledger.unset(self): return
        if x := ledger.last(self.plan) or (self.plan["log"][-1] if self.plan.get("none") and self.plan["log"] else None):
            if x.get("b"): return ledger.unwrite(self, x["b"])
        if len(self.plan["log"]) <= self.plan.get("since", 0): return self.say("There's nothing to undo." if not self.plan["log"] else f"The last payment was before {the(self.plan)} came to the front, so I can't undo it now.")
        x = self.plan["log"][-1]
        def back(g): g["log"].pop(); g.get("lives") and g.update(lives=[l for l in g["lives"] if l["id"] != x.get("life")]); [l.update(n=min(l["n"], len(g["log"]))) for h in [g, *(g.get("next") or [])] for l in h.get("lives") or []]
        g = self.edit(back); m = code_of(g)
        self.state["wait"] = [w for w in self.state.get("wait", []) if w["id"] != x.get("id")]; x = dict(x, car=goals.kept(x))
        if not x["car"]: return self.say(f"Undone: {show(x['amount'], m)} that came in on {long(x['t'])} is no longer counted.")
        self.show(f"Undone: {show(abs(x['car']), m)} {'put aside' if x['car'] >= 0 else 'taken out'} on {long(x['t'])}. " + progress(g))
    def alter(self, field, cents):
        def go(g):
            g[field] = cents; g["keep"] = None
            if g["slow"] > g["good"]: g["slow"] = g["good"] = cents
        g = self.edit(go); label = dict(must="Your must-pays are now {} a month.", slow="A slow month is now {}.", good="A good month is now {}.", price="The price is now {}.")[field]; self.show(label.format(show(cents, code_of(g))) + " " + outlook(g, self.today))

    # -- more than one goal. They share the same money, so the question is which one comes first
    def behind(self):
        """The goal the next bit of spare saving goes to."""
        g = self.plan; line = g["next"]; return next((n for n, h in zip(line, goals.held(line, goals.past(g))) if h < n["price"]), line[-1])
    def ring(self, call): pass   # only the website can ring
    def also(self, text, again=False):
        """'I also want to save for a laptop for 600k by March.' Asks for whatever is missing."""
        d = self.state.pop("also", None) or {} if again else {}
        if len(self.plan.get("next") or []) >= goals.MOST: return self.say(f"You already have {goals.MOST + 1} goals going. Finish or remove one first.")
        want = d.pop("ask", None); got = {} if not text else opening.read(ALSO_WORDS.sub(" ", text), self.today)[0]
        if want == "what" and text and "what" not in got: got["what"] = text.strip(" .!?")[:40]
        if again and want != "what": got.pop("what", None)   # 'about 600k' is not the name of anything
        if want == "by" and "by" not in got and (w := words.when(text, self.today)): got["by"] = w.isoformat()
        if want == "by" and "by" not in got and re.search(r"\b(no|any|don'?t|whenever|not sure)\b", text, re.I): got["by"] = words._on(self.today, 12).isoformat()
        price, code = got.get("price"), got.get("code")
        if price and code and code != code_of(self.plan): self.about = ""; price = self.one([(price / 100, code)], "also"); lost = not price
        else: lost = False
        for k, v in dict(what=got.get("what"), price=price, by=got.get("by")).items():
            if v: d.setdefault(k, v)
        for k, q in (("what", "Good. What else are you saving for?"), ("price", f"What does {goals.the(d) if d.get('what') else 'it'} cost?"), ("by", f"When do you want {goals.the(d) if d.get('what') else 'it'}? For example: June, or in 8 months.")):
            if not d.get(k): self.state["also"] = dict(d, ask=k); self.state["ask"] = "also"; return None if lost else self.say(q)
        self.wish(d)
    def wish(self, d):
        """Everything about the new goal is known: what, price and by."""
        if len(self.plan.get("next") or []) >= goals.MOST: return self.say(f"You already have {goals.MOST + 1} goals going. Finish or remove one first.")
        if goals.bare(d["what"]).lower() in [bare(self.plan).lower()] + [goals.bare(n["what"]).lower() for n in self.plan.get("next") or []]: return self.say(f"{goals.the(d)[0].upper() + goals.the(d)[1:]} is already in your plan.")
        if not sums(self.plan, self.today)[0]["need"] and not self.plan.get("next"):
            def go(g): goals.add(g, d["what"], d["price"], d["by"]); paid_for(g, self.today)
            return self.show(self.about + f"{goals.the(d)[0].upper() + goals.the(d)[1:]} is next. " + outlook(self.edit(go), self.today))
        self.order(dict(what=d["what"], price=d["price"], by=d["by"]))
    def order(self, new=None, i=None):
        """Puts both ways round on the line: the you who kept things as they are, and the you who put this one first."""
        a = goals.copied(self.plan); k = uuid.uuid4().hex[:8]
        if new: goals.add(a, **new); i = len(a["next"]) - 1
        n = a["next"][i]; b = goals.copied(a); goals.first(b, i); p, q = sums(a, self.today)[0], sums(b, self.today)[0]; t, u = the(a), goals.the(n); self.state["order"] = dict(id=k, new=new, what=n["what"])
        way = lambda one, x, two, y: f"{one[0].upper() + one[1:]} first: {long(x) if x else 'more than four years away'}, then {two} " + (f"on {long(y)}" if y else "more than four years away")
        end = p["behind"][-1]; last = "\n\nEither way you finish on the same day, because it all comes out of the same money." if end and end == q["behind"][-1] else ""
        rows = [[(f"{u[0].upper() + u[1:]} first", "order:first:" + k)], [(f"{t[0].upper() + t[1:]} first", "order:stay:" + k)]] + ([[(f"Don't add {u}", "order:no:" + k)]] if new else [])
        self.say(f"{self.about}{way(t, p['date'], u, p['behind'][i])}.\n\n{way(u, q['date'], t, q['behind'][0])}.{last}", rows); self.ring(calls.order(a, b, i, p, q, self.today, rows))
    def pick_order(self, x):
        side, _, k = x.partition(":"); c = self.state.get("order")
        if not c or c["id"] != k: return self.say("You've already answered that one.")
        self.state.pop("order"); i = next((i for i, n in enumerate(self.plan.get("next") or []) if n["what"] == c["what"]), None)
        if side == "no" or (not c["new"] and i is None): return self.say("Okay, nothing changed.")
        def go(g):
            if c["new"]: goals.add(g, **c["new"])
            if side == "first": goals.first(g, len(g["next"]) - 1 if c["new"] else i)
        old = the(self.plan); g = self.edit(go); had = saved(g) if side != "first" else goals.held(g["next"], 0)[0]
        self.show(("Done. " if c["new"] or side == "first" else "Okay, it stays as it is. ") + outlook(g, self.today) + (f"\n\nThe {show(had, code_of(g))} you put aside for {old} stays with it." if side == "first" and had > 0 else ""))
    def step(self):
        """The top goal is paid for, so the next one moves up."""
        done = the(self.plan)
        if not self.plan.get("next") or saved(self.plan) < self.plan["price"]: return self.say("You've already answered that one.")
        g = self.edit(lambda g: paid_for(g, self.today)); self.show(f"{done[0].upper() + done[1:]} is done. " + progress(g) + "\n\n" + outlook(g, self.today))
    def drop(self, i, sure=False):
        line = self.plan.get("next") or []
        if not 0 <= i < len(line): return self.say("That one isn't in your plan.")
        n = line[i]; has = goals.held(line, goals.past(self.plan))[i]
        g = self.edit(lambda g: goals.drop(g, i)); self.show(f"Okay, {goals.the(n)} is out of your plan. " + (f"The {show(has, code_of(g))} you had for it goes to {the(g)}. " if has > 0 else "") + outlook(g, self.today))
    def many(self, text, kind, found):
        """Anything about having more than one goal. Says whether it was that."""
        if self.state.get("ask") == "also":
            if ASKED.search(text) or kind in ("took", "saved") and found: self.state.pop("also", None); self.state.pop("ask"); return False   # they moved on to something else
            if kind in ("undo", "help", "new") or re.fullmatch(r"\W*(no|never ?mind|cancel|forget it|stop)\W*", text, re.I): self.state.pop("also", None); self.state.pop("ask"); self.say("Okay, nothing changed."); return True
            self.state.pop("ask"); self.also(text, True); return True
        if self.state.get("ask"): return False
        i = goals.find(self.plan, text)
        if i is not None and not words.said(bare(self.plan), text) and self.named(i, text, found): return True
        if i is not None and re.search(r"\bfirst\b|\b(switch|swap|move) (to|over)\b|\bto the (top|front)\b", text, re.I) and not found: self.order(i=i); return True
        if i is not None and re.search(r"\b(remove|drop|delete|forget|cancel|don'?t want)\b", text, re.I) and not re.search(r"\b(don'?t|do not|never|didn'?t|not) (forget|remove|drop|delete|cancel)", text, re.I) and not found:
            n = self.plan["next"][i]; self.say(f"Take {goals.the(n)} out of your plan? Anything you put aside for it goes to {the(self.plan)}.", [[(f"Remove {goals.the(n)}", f"drop:{i}:{mark(n)}")], [("Keep it", "drop:no")]]); return True
        if MORE.search(text) and not found: self.also(""); return True
        if ALSO.search(text) and not ASKED.search(text): self.also(text); return True
        return False

    def named(self, i, text, found):
        """Something about one of the waiting goals, by its name: its price, its date, or how it is doing. Says whether it was that."""
        n = self.plan["next"][i]; m = code_of(self.plan); it = goals.the(n); found = words.amounts(brain.DATES.sub(" ", text)) if found else found; d = None if found else words.when(text, self.today); asks = text.strip().endswith("?") or re.match(r"\W*(can|could|will|would|when|how|is|am|do|does|what)\b", text, re.I)
        if len(found) == 1 and re.search(r"\b(costs?|price)\b", text, re.I) and not asks:
            c = self.one(found, "landed")
            if c: g = self.edit(lambda g: g["next"][i].update(price=c)); self.show(f"{it[0].upper() + it[1:]} is {show(c, m)} now. " + outlook(g, self.today))
            return True
        if d and not asks and re.search(r"\b(want|need|move|change|date|by)\b", text, re.I): g = self.edit(lambda g: g["next"][i].update(by=d.isoformat())); self.show(f"New date for {it}: {long(d)}. " + outlook(g, self.today)); return True
        if found or not asks or not (d or re.search(r"\b(when|how (much|far|is|long)|left|on track|doing)\b", text, re.I)): return False
        p, _ = sums(self.plan, self.today); day = p["behind"][i]; has = goals.held(self.plan["next"], goals.past(self.plan))[i]
        self.say(("" if not d else "Yes. " if day and day <= d.isoformat() else "Not the way things stand. ") + f"{it[0].upper() + it[1:]} comes after {the(self.plan) if not i else goals.the(self.plan['next'][i - 1])}, " + (f"on {long(day)}" if day else "and it's more than four years away") + f". You have {show(has, m)} of {show(n['price'], m)} for it.", [[(f"What if {it} came first?", f"order:{i}")]]); return True

    # -- reading what they said
    def hear(self, text):
        text = text if self.state.get("draft") is not None else brain.quick(text); kind, found = words.read(text); ask = self.state.get("ask"); self.state["heard"] = time.time()
        if kind == "forget" and self.who: return self.say("This deletes your plan and everything I know about you, here and on the website. It can't be undone.", [[("Delete everything", "forget:yes")], [("Keep it", "forget:no")]])
        if kind == "help" and (self.plan or ask): return self.say(HELP if self.plan else "I'm setting up your plan. " + self.ASK.get(ask, "Pick a currency above, or type its code."))
        if not self.who:
            with accounts.db() as c, c: who = accounts.new_guest(c, self.name)
            self.join(who, None); return self.begin()
        if self.state.get("draft") is not None and ask in self.STEPS + ["code"]: return self.say("Let's finish your plan first. " + self.ASK.get(ask, "Pick a currency above, or type its code.")) if text.startswith("/") else self.answer(text)
        if not self.plan: return self.begin(kind != "new")
        if ledger.hear(self, text, kind, found): return
        if self.plan.get("none") and kind not in ("undo", "mute", "wake", "new", "web"):
            fixed = kind == "unsure" and brain.closer(text)
            if fixed and ledger.hear(self, fixed, *words.read(fixed)): return
            self.lost = True; return self.puzzled(text)
        if self.many(text, kind, found): return
        if brain.hear(self, text, kind, found): return
        ask, topic = self.state.get("ask"), self.state.pop("topic", None)
        if kind == "unsure" and not ask and (fixed := brain.closer(text)):   # typed in a hurry
            k, f = words.read(fixed)
            if brain.hear(self, fixed, k, f): return
            if k in ("landed", "buy", "whatif", "status", "later", "spent", "made"): text, kind, found = fixed, k, f
        if kind in ("buy", "whatif") and found: self.state["topic"] = kind
        if ask:
            self.state.pop("ask")
            if ask == "must" and not found and re.search(r"\b(0|zero|none|nothing)\b", text, re.I): return self.alter("must", 0)
            if ask in ("must", "price") and found: c = self.one(found, ask); return self.alter(ask, c) if c else None
            if kind in ("amount", "landed", "buy", "saved", "took") and found:
                c = self.one(found, ask)
                if c is None: return
                if ask.startswith("part:"): w = self.pick(ask[5:]); return self.put(c, w["amount"], w.get("paid"), w["id"]) if w else self.put(c)
                if ask.startswith("swap:"): w = self.pick(ask[5:]); w and self.lift(w["id"]); self.paid = w and w.get("paid"); return self.landed(c)
                return dict(landed=self.landed, buy=self.buy, saved=self.put, took=self.took)[ask](c)
        if kind in ("landed", "whatif", "buy", "took", "saved"):
            c = self.one(found, "landed" if kind == "whatif" else kind)
            if c is None: return
            if self.about and kind in ("took", "saved"): self.say(self.about.strip())
            return self.landed(c, True) if kind == "whatif" else dict(landed=self.landed, buy=self.buy, saved=self.put, took=self.took)[kind](c)
        if kind == "made":
            y = self.today.year; total, w = made(self.plan, y); m = code_of(self.plan)
            return self.say(f"You've made {show(total, m)} in {y} that I know about." + (f" {show(w, m)} of it came through your wallets." if w else "") if total else f"I haven't counted any money in {y} yet. Tell me when some lands.")
        if kind in ("must", "slow", "good", "price"):
            if kind == "must" and not found and re.search(r"\b(0|zero|none|nothing)\b", text, re.I): return self.alter("must", 0)
            c = self.one(found, "landed") if found else self.say("Tell me the new amount too, like \"my must-pays are now 120k\".")
            return self.alter(kind, c) if c else None
        if kind == "by" and (w := words.when(text, self.today)): g = self.edit(lambda g: g.update(by=w.isoformat(), keep=None)); return self.show(f"New date: {long(w)}. " + outlook(g, self.today))
        if kind == "amount":
            c = self.one(found, "landed")
            if c: self.say(f"{show(c, code_of(self.plan))}. What is it?", ledger.which(c))
            return
        if kind == "later": return self.say("Okay. Text me when it's really in your hands and I'll split it. I only count money that has landed.")
        if kind == "status": return self.show(progress(self.plan) + "\n\n" + outlook(self.plan, self.today), self.door())
        if kind == "undo": return self.undo()
        if kind == "mute": self.muted = 1; return self.say("Okay, no more reminders. You can still text me anytime. Say \"remind me\" to turn them back on.")
        if kind == "wake": self.muted = 0; return self.say("Reminders are on. I'll only message you in the daytime, once a day at most.")
        if kind == "web": d = self.door(); return self.say("Here's your plan on the website. The button works once, for an hour." if d else "The website isn't online yet.", d)
        if kind == "new" and self.plan.get("none"): return self.say("Start a new book? Everything you've written down here goes.", [[("Yes, start again", "new:yes")], [("Keep it", "new:no")]])
        if kind == "new": return self.say(f"You can save for something else as well as {the(self.plan)}. Or start from nothing, which removes your plan and the record of {show(saved(self.plan), code_of(self.plan))} put aside.", [[("Add another goal", "also:new")], [("Start from nothing", "new:yes")], [("Keep my plan", "new:no")]])
        if (x := INSTEAD.search(text)) and not found: return self.rename(x[1])
        self.lost = True
        if len(found) == 1 and (c := self.one(found, "landed")): return self.say(f"I'm not sure what you mean by {show(c, code_of(self.plan))}. What is it?", ledger.which(c))
        self.puzzled(text)
    def puzzled(self, text): self.say("I didn't get that. Try \"I got 200k\", \"Can I buy shoes for 45k?\", \"How can I get it sooner?\" or \"How much can I spend?\"")
    def rename(self, what):
        what = words.clean(re.sub(r"^(to (buy|get|save for) )", "", what, flags=re.I)); old = the(self.plan)
        if not what: return self.puzzled(what)
        g = self.edit(lambda g: g.update(what=what, pic=None)); self.state["ask"] = "price"; self.say(f"You're saving for {the(g)} now, not {old}. What you put aside stays. What does {the(g)} cost?")
    def lift(self, k):
        """Takes one payment back out of the book."""
        def go(g):
            for x in [x for x in g["log"] if x.get("id") == k]: ledger.strike(g, x)
        self.edit(go)
    def pick(self, k):
        w = next((w for w in self.state.get("wait", []) if w["id"] == k), None); self.state["wait"] = [x for x in self.state.get("wait", []) if x["id"] != k]; self.via, self.mv = w and w.get("via"), w and w.get("mv"); self.on = date.fromisoformat(w["on"]) if w and w.get("on") else None; return w
    def tap(self, data):
        what, _, x = data.partition(":"); self.state["heard"] = time.time()
        if what == "cur":
            if self.state.get("ask") != "code": return
            return self.say("Type its three-letter code, like ZAR or INR.") if x == "other" else self.answer(x)
        if what == "join": return self.link(x, sure=True) if x != "no" else self.say("Okay, nothing changed.")
        if what == "forget" and self.who:
            if x != "yes": return self.say("Okay, nothing was deleted.")
            try: accounts.forget(self.who)
            except accounts.Refused: return self.say("I couldn't delete it just now, so nothing was removed. Try again in a minute.")
            self.who = None; return self.say("Everything is deleted. Say hello if you ever want to start again.")
        if not self.plan: return self.say("Say hello and we'll set up a plan first.")
        if what == "new":
            if x != "yes": return self.say("Okay, your plan is still here.")
            accounts.change(self.who, lambda _: None); self.plan = None; self.state = {}; return self.begin(False)
        if ledger.tap(self, what, x): return
        if what == "set": return brain.change(self, x)
        if what == "also": return self.also("")
        if what == "order": return self.pick_order(x) if ":" in x else self.order(i=int(x)) if x.isdecimal() and int(x) < len(self.plan.get("next") or []) else None
        if what == "next": return self.step()
        if what == "drop":
            i, _, k = x.partition(":")
            if not i.isdecimal(): return self.say("Okay, nothing changed.")
            return self.drop(int(i)) if not k or int(i) < len(self.plan.get("next") or []) and mark(self.plan["next"][int(i)]) == k else self.say("You've already answered that one.")
        if what in ("land", "buy") and x.isdecimal(): return (self.landed if what == "land" else self.buy)(int(x))
        if what == "quiet": return self.say("Nice! How much?") or self.state.update(ask="landed") if x == "yes" else self.say("No problem. It comes in bits. I'm here when it does.")
        if what in ("did", "part", "skip", "swap"):
            w = next((w for w in self.state.get("wait", []) if w["id"] == x), None)
            if not w: return self.say("You've already answered that one.")
            if what == "part": self.state["ask"] = "part:" + x; return self.say("How much did you move?")
            if what == "swap": self.state["ask"] = "swap:" + x; return self.say(f"How much did you get in {code_of(self.plan)}?")
            self.pick(x)
            if w.get("log") and not any(x.get("id") == w["id"] for x in self.plan["log"]): return self.say("That payment isn't in your book any more, so there's nothing to do.")
            if what == "did": return self.put(w["car"], w["amount"], w.get("paid"), w["id"])
            w.get("log") or self.add(0, w["amount"], w.get("paid")); return self.say(f"Okay, nothing put aside this time. {outlook(self.plan, self.today)}")
    def link(self, k, sure=False):
        """Someone came from the website with their plan."""
        with accounts.db() as c, c: r = accounts.spend(c, k, "chat")
        if not r: return self.say("That link has already been used or is too old. Go back to the website and tap Connect Telegram again.")
        if self.plan and self.who != r[0] and not sure:
            new = accounts.by_id(r[0])["plan"]
            with accounts.db() as c, c: k = accounts.code(c, *r[:1], "chat", r[1])
            return self.say(f"This chat already has a plan for {the(self.plan)}, with {show(saved(self.plan), code_of(self.plan))} put aside. Use the website's plan for {the(new)} instead?", [[(f"Use {the(new)}", "join:" + k)], [(f"Keep {the(self.plan)}", "join:no")]])
        self.join(*r); self.state = {"heard": time.time()}
        if not self.plan: return self.begin()
        self.show(f"Hi{' ' + self.name if self.name else ''}! I've got your plan. {outlook(self.plan, self.today)}\n\nWhen money lands, text me something like \"I got 200k\" and I'll split it. If you forget to move your savings, I'll remind you. Changes here show on the website too.")
    def photo(self, sizes):
        if not self.plan: return self.say("Nice! Let's set up the plan first, then send it again.") or (self.begin(False) if not self.state.get("ask") else None)
        best = max((s for s in sizes if s.get("file_size", 0) < picture.BIGGEST), key=lambda s: s["width"], default=None)
        try:
            path = call("getFile", dict(file_id=best["file_id"]))["file_path"]
            with urllib.request.urlopen(urllib.request.Request(f"{reach('FILES')}/{path}", headers={"User-Agent": "savings-planner/1.0"}), timeout=20) as r: i = picture.Image.open(io.BytesIO(r.read(picture.BIGGEST)))
            i = picture.ImageOps.exif_transpose(i).convert("RGB"); i.thumbnail((1100, 1100)); b = io.BytesIO(); i.save(b, "JPEG", quality=82)
        except Exception as e: print("photo failed:", type(e).__name__, flush=True); return self.say("I couldn't open that photo. Try sending it again.")
        self.edit(lambda g: g.update(pic=dict(own=True, title="Your photo", src="data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode(), ar=round(i.width / i.height, 3)))); self.show("I'll use this one from now on. It fills with colour as you save.")

# ---- The same agent inside the website
WEB_HELP = """Tell me things the way you'd tell a friend:

"I got {0} from Ada and spent {1} on food" and I'll write both down
"How much did I spend this week?" or "How much did I spend on food last month?"
"How much did I earn this month?" or "Who pays me the most?"
"How much do I have left?" and "How long will my money last?"
"I have {0} left" if my count is wrong
"Can I buy shoes for {1}?" and I'll tell you what it leaves you with
"Call me from the end of the month" and you'll ring yourself
"Undo" to take back the last one"""
GOAL_HELP = """

And for {0}:
"I took {1} from my savings" if you had to
"How can I get it sooner?" for ways to speed it up
"What if I save 40%?" or "What if no money comes for 2 months?\""""
def like(g, part):
    """An amount this person might really type, in their own kind of money."""
    n = max(1, dict(NGN=50000, KES=8000, INR=8000, GHS=800, ZAR=2000).get(code_of(g), 200) * 8 / part if g.get("none") else (g["slow"] + g["good"]) / part / 100); p = 10 ** (len(str(int(n))) - 1); n = max(1, int(n / p + .5)) * p
    return f"{n / 10**6:g}m" if n >= 10**6 else f"{n / 1000:g}k" if n >= 1000 else str(n)
def day_ok(d):
    try: return isinstance(d, str) and date(2000, 1, 1) <= date.fromisoformat(d) <= date.today() + timedelta(days=1)
    except ValueError: return False
def tidy_state(s):
    """The browser keeps this for people without an account, so none of it is trusted."""
    s = s if isinstance(s, dict) else {}; num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 10**15
    out = {k: s[k] for k in ("heard", "spoke", "asked", "last") if num(s.get(k))}
    if isinstance(s.get("ask"), str) and re.fullmatch(r"landed|buy|took|saved|spent|must|price|also|(part|swap|what):[0-9a-f]{8}", s["ask"]): out["ask"] = s["ask"]
    if isinstance(w := s.get("was"), list) and len(w) == 2 and num(w[0]) and isinstance(w[1], (int, float)) and not isinstance(w[1], bool) and abs(w[1]) < 10**15: out["was"] = w
    if s.get("topic") in ("buy", "whatif", "by", "pct", "tally"): out["topic"] = s["topic"]
    if isinstance(s.get("talk"), list): out["talk"] = [dict(me=bool(x.get("me")), text=re.sub(r"\s+", " ", x["text"])[:260]) for x in s["talk"][-8:] if isinstance(x, dict) and isinstance(x.get("text"), str)]
    if isinstance(s.get("maybe"), str) and mind.filled(s["maybe"]): out["maybe"] = s["maybe"][:200]
    if isinstance(s.get("want"), str): out["want"] = words.clean(s["want"], 32)
    if isinstance(c := s.get("choice"), dict) and re.fullmatch("[0-9a-f]{8}", str(c.get("id"))) and isinstance(c.get("what"), str) and num(c.get("cost")) and c["cost"] > 0: out["choice"] = dict(id=c["id"], what=words.clean(c["what"], 32), cost=round(c["cost"]))
    clean = words.clean
    def goal(v):
        """The parts of a new goal that make sense, however many there are."""
        d = {}
        if isinstance(v.get("what"), str) and clean(v["what"]): d["what"] = clean(v["what"])
        if num(v.get("price")) and v["price"] >= 1: d["price"] = round(v["price"])
        if isinstance(v.get("by"), str) and re.fullmatch(r"20\d\d-\d\d-\d\d", v["by"]):
            try: d["by"] = date.fromisoformat(v["by"]).isoformat()
            except ValueError: pass
        return d
    if isinstance(c := s.get("also"), dict): out["also"] = dict(goal(c), **({"ask": c["ask"]} if c.get("ask") in ("what", "price", "by") else {}))
    if isinstance(c := s.get("order"), dict) and re.fullmatch("[0-9a-f]{8}", str(c.get("id"))) and isinstance(c.get("what"), str):
        new = goal(c["new"]) if isinstance(c.get("new"), dict) else None
        if new is None or len(new) == 3: out["order"] = dict(id=c["id"], new=new, what=new["what"] if new else c["what"][:60])
    paid = lambda p: dict(code=p["code"], amount=p["amount"]) if isinstance(p, dict) and re.fullmatch("[A-Z]{3,4}", str(p.get("code"))) and num(p.get("amount")) else None
    out["wait"] = [dict(id=w["id"], amount=round(w["amount"]), car=round(w["car"]), at=w["at"], paid=paid(w.get("paid")), **({"told": True} if w.get("told") else {}), **({"log": True} if w.get("log") else {}), **({"n": w["n"]} if num(w.get("n")) else {}), **({"via": w["via"][:24]} if isinstance(w.get("via"), str) and w["via"] else {}), **({"mv": w["mv"]} if isinstance(w.get("mv"), str) and re.fullmatch(r"[\w:.-]{1,250}", w["mv"]) else {}), **({"on": w["on"]} if day_ok(w.get("on")) else {})) for w in (s.get("wait") if isinstance(s.get("wait"), list) else [])[-8:]
        if isinstance(w, dict) and re.fullmatch("[0-9a-f]{8}", str(w.get("id"))) and all(num(w.get(k)) for k in ("amount", "car", "at"))]
    return out

class WebTalk(Talk):
    """Nothing is sent anywhere: replies are collected for the page. Only people with an account have their side remembered here."""
    def __init__(self, plan, state, tz, who=None, muted=0):
        self.chat, self.name, self.paid, self.about, self.out, self.said = None, "", None, "", [], ""; self.plan, self.state, self.zone, self.muted, self.who, self.account = plan, tidy_state(state), tz, muted, who or "here", who
    def say(self, text, rows=None, more=None):
        if self.plan: text = text.replace("I got 200k", "I got " + like(self.plan, 8)).replace("shoes for 45k", "shoes for " + like(self.plan, 40))
        self.out.append(dict(text=text, buttons=[[dict(t=t, d=d) for t, d in r] for r in rows or []], **({} if more is None else {"more": more})))
    def show(self, text, rows=None, more=0): self.say(text, rows, more)
    def edit(self, how): g = json.loads(json.dumps(self.plan)); how(g); self.plan = g; return g
    def landed(self, cents, only_asking=False):
        super().landed(cents, only_asking); l = (self.plan.get("lives") or [None])[-1]
        if l and not only_asking and self.out and self.out[-1]["buttons"] and not self.mv: self.out[-1]["text"] += f"\n\n{lives.title(l)} got it too, and has already moved theirs."
    def door(self): return []
    # -- the phone call. Asking about something to buy puts both of you on the line
    def ring(self, call):
        if call: self.out[-1]["call"] = call
    def buy(self, cents):
        what = lives.thing(self.said) or self.state.pop("want", ""); super().buy(cents); k = uuid.uuid4().hex[:8]; c = calls.choice(self.plan, what, cents, self.today, k)
        if not c: return
        self.state["choice"] = dict(id=k, what=what, cost=cents); self.out[-1]["call"] = c; self.out[-1]["buttons"] = c["ask"]
    def one(self, found, ask):
        c = super().one(found, ask)
        if c is None and ask == "buy" and (w := lives.thing(self.said)): self.state["want"] = w
        return c
    def pick_road(self, x):
        """They decided. They go one way, and the other life starts from today."""
        side, _, k = x.partition(":"); c = self.state.get("choice")
        if not c or c["id"] != k: return self.say("You've already answered that one.")
        self.state.pop("choice"); g, m = self.plan, code_of(self.plan); p, _ = sums(g, self.today); before = saved(g); it = lives.named(c["what"]); took = side == "yes"
        if took and c["cost"] > before: return self.say(f"You have {show(before, m)} put aside for {the(g)}, so I can't take out more than that.")
        life = lives.start(g, c["what"], c["cost"], "without" if took else "with", self.today, p["keep"], before)
        def go(g):
            if took: g["log"].append(dict(t=self.today.isoformat(), amount=0, car=-c["cost"], life=life["id"], id=uuid.uuid4().hex[:8], b=k, at=round(time.time()), **({"on": c["what"]} if c["what"] else {}))); g["out"] = ledger.outs(g) + [dict(t=self.today.isoformat(), amount=c["cost"], what=c["what"], kind=ledger.kind_of(c["what"]), id=uuid.uuid4().hex[:8], b=k, at=round(time.time()))]
            g["lives"] = (g.get("lives") or [])[1 - lives.MOST:] + [dict(life, n=len(g["log"]))]
        g = self.edit(go); q, _ = sums(g, self.today); when = f"{the(g)[0].upper() + the(g)[1:]} is now {long(q['date'])}. " if q["date"] and took else ""
        self.show((f"Done, I took {show(c['cost'], m)} out for {it}. " if took else f"Good. Pay for {it} from your free money and {the(g)} doesn't move. " if side == "free" else f"Okay, you left {it}. ") + when + f"\n\n{lives.title(life)} is still out there. The same payments will reach {'both' if len(g['lives']) == 1 else 'all'} of you, and you can ring them any time to see who gets {the(g)} first.")
    def bye(self, k): self.edit(lambda g: g.update(lives=[l for l in g.get("lives") or [] if l["id"] != k])); self.say("Okay, that one is gone.")
    def week(self, last=False):
        """What moved through their wallets, in a few lines."""
        b = records.book(self.account, code_of(self.plan)) if self.account else None
        if not b or not b["weeks"]: return ""
        m = code_of(self.plan); w = b["weeks"][-2] if last and len(b["weeks"]) > 1 else b["weeks"][-1]
        if last and len(b["weeks"]) < 2: return f"I started watching on {long(b['since'])}, so I don't have last week."
        if not b["rated"]: return "I can't get today's rate just now, so I can't add it up. The records on the page still have every payment."
        return f"Your wallets, {long(w['start'])} to {long(w['end'])}:\n\n{show(w['came'], m)} came in\n{show(w['went'], m)} went out" + (f"\n{show(w['left'] if last else b['total'], m)} {'was left at the end' if last else 'is there now'}" if (w["left"] if last else b["total"]) is not None else "")
    def keep(self): self.account and accounts.keep_talk(self.account, self.zone, self.state, self.muted)
    def hear(self, text):
        """Remembers both sides, so 'and in March?' and 'say that again' mean something."""
        old = self.state.get("talk", []); n = len(self.out); self.answer_to(text)
        if self.plan: self.state["talk"] = (old + [dict(me=True, text=text[:260])] + [dict(me=False, text=re.sub(r"\s+", " ", o["text"])[:260]) for o in self.out[n:]])[-8:]
    def puzzled(self, text): self.say(f"I heard \u201c{self.said.strip()[:120]}\u201d, but I'm not sure what you'd like me to do. Say it another way, or tap one of these.", [[("How am I doing?", "q:how"), ("Where did my money go?", "q:went")], [("How much do I have left?", "q:left"), ("What can you do?", "q:help")]])
    def rename(self, what):
        if self.deep: return super().rename(what)
        what = words.clean(re.sub(r"^(to (buy|get|save for) )", "", what, flags=re.I)); do = f"I want {what} instead"
        if not what or not mind.filled(do): return self.puzzled(what)
        self.state["maybe"] = do; self.say(f"Save for {goals.the(dict(what=what))} instead of {the(self.plan)}? Everything you've put aside stays.", [[("Yes, change it", "maybe:yes")], [("No, keep it", "maybe:no")]])
    def answer_to(self, text):
        self.said = text; text = brain.quick(text); kind = words.read(text)[0]
        if AGAIN.search(text) and (last := next((x["text"] for x in reversed(self.state.get("talk", [])) if not x["me"]), "")): return self.say(last)
        if FUTURE_ME.search(text) and self.plan.get("none"): return ledger.ring(self)
        if FUTURE_ME.search(text) and not ledger.RING.search(text) and (c := calls.first(self.plan, self.today)): self.say("Ringing you now."); return self.ring(c)
        if WHO.search(text): return self.say("I'm Tenpiece. Tell me what you earn and what you spend, the way you'd tell a friend, and I keep count: how much came in, where it went and what's left. Ask me anything about it, and the you from later on will ring to say how it turns out." + ("" if self.plan.get("none") else " I'm also helping you save for " + the(self.plan) + "."))
        if kind == "help": return self.say(WEB_HELP.format(like(self.plan, 8), like(self.plan, 40)) + ("" if self.plan.get("none") else GOAL_HELP.format(the(self.plan), like(self.plan, 40))))
        if kind == "forget": return self.say("You can delete everything with the button at the bottom of this page." if self.account else "Everything you've written down is only in this browser. Tap \"Start again\" at the top of the page to remove it.")
        if kind == "web": return self.say("You're looking at it.")
        if kind == "wallet": return self.say(self.week("last week" in text.lower()) or "I'm not watching any wallets yet. Add one under \"Your crypto wallets\" and I'll keep the records.")
        if kind == "wake" and not (self.account and accounts.browsers(self.account)): self.muted = 0; return self.say("Tap \"Remind me\" above this chat, and I'll send you a notification when it matters.")
        if not self.deep and not self.simple(text, kind) and self.understood(text): return
        super().hear(text)
    def simple(self, text, kind):
        """Whether our own rules are sure what this is: a clear sentence, an order, or the answer to a question we just asked."""
        if ledger.sure(self.plan, text, self.today): return True
        if mind.clear(text) or kind in ("undo", "forget", "mute", "wake", "new", "web", "wallet") and len(text.split()) <= 6: return True
        found = words.amounts(brain.DATES.sub(" ", text)); size = len(text.split())
        if len(found) == 1 and not text.strip().endswith("?") and (size <= 16 and ALSO.search(text) or size <= 9 and kind in ("must", "slow", "good", "price", "took")): return True   # a new goal, or a change, said outright
        if len(found) == 1 and kind == "buy" and size <= 24 and not OTHERS.search(text): return True   # something they want, with a price: both of you ring
        if len(found) == 1 and kind == "landed" and size <= 16 and not OTHERS.search(text) and not re.search(r"\b(for|if|not|n't|but|lost|or)\b", text, re.I): return True
        if size <= 14 and (brain.WHY.search(text) and not found and re.search(r"%|\bnumber|\bso much\b|\bdate\b|\bwork (it|that|this) out", text) or brain.BILL.search(text) and found): return True
        if size <= 6 and not found and goals.find(self.plan, text) is not None and re.search(r"\bfirst\b|\bremove\b", text, re.I): return True
        ask = self.state.get("ask"); return bool(ask) and not text.strip().endswith("?") and (len(text.split()) <= 4 or ask != "also" and bool(words.amounts(text)) and len(text.split()) <= 7)
    def understood(self, text):
        """Lets the model work out what they meant. It can lead to one of our own answers or say something checked, never change the plan. Says whether it worked."""
        got = mind.read(self.plan, self.state, text, self.today)
        if not got or not any(got): return False
        do, lead = got
        if not do: self.state.pop("ask", None); self.state["heard"] = time.time(); self.say(lead); return True
        t = WebTalk(json.loads(json.dumps(self.plan)), json.loads(json.dumps(self.state)), self.zone, self.account, self.muted); t.deep = True; t.state.pop("ask", None); t.hear(do)
        if t.lost or not t.out or t.muted != self.muted: return bool(lead) and (self.say(lead) or True)
        if t.plan != self.plan:
            self.state["maybe"] = do; self.say((lead + "\n\n" if lead else "") + f"Shall I write this down: \u201c{do.rstrip('.')}\u201d?", [[("Yes, write it down", "maybe:yes")], [("No, leave it", "maybe:no")]]); return True
        self.out += t.out; self.state = t.state
        if lead: self.out[-len(t.out)]["text"] = lead + "\n\n" + self.out[-len(t.out)]["text"]
        return True
    def arrived(self, e, cents):
        """A payment one of their wallets just received. Gives the short version for a notification."""
        m, x = code_of(self.plan), f"{e['amount']:,.2f}".replace(".00", "") if e["amount"] >= 100 or e["coin"] in ("USDT", "USDC") else f"{e['amount']:.4g}"
        x += " " + e["coin"]; self.via, self.mv = e["name"], e["id"]; self.paid = None if m == e["coin"] else dict(code=e["coin"], amount=round(e["amount"], 8)); self.about = f"{x} landed in {e['name']} on {e['net']}" + ("" if m == e["coin"] else f". That's about {show(cents, m)}") + ".\n\n"
        if self.plan.get("none"):
            k = uuid.uuid4().hex[:8]; self.add(0, cents, self.paid, k); self.say(self.about + ledger.standing(self.plan, self.today), [[("This isn't new money", "own:" + k)]]); return self.about.strip()
        self.landed(cents); o = self.out[-1]; o["text"] = o["text"].replace(f"\n\n{show(cents, m)} landed. Here is the split", "\n\nHere is the split", 1)
        if not o["buttons"]: return o["text"].split("\n\n")[0]
        if ring := calls.payday(self.plan, cents, self.today, self.plan.get("lives") or (), self.state["wait"]): o["call"] = ring
        w = self.state["wait"][-1]; o["buttons"].append([dict(t="This isn't new money", d="own:" + w["id"])]); return f"{x} landed in {e['name']}. Put aside {show(w['car'], m)} for {the(self.plan) if saved(self.plan) < self.plan['price'] else goals.the(self.behind())}."
    def tap(self, data):
        if data.startswith("own:"):
            w = self.pick(data[4:]); x = next((x for x in self.plan["log"] if x.get("id") == data[4:]), None); mv = (w or {}).get("mv") or (x or {}).get("mv"); x and self.lift(data[4:])
            if mv and self.account: records.not_new(self.account, mv)
            return self.say("Okay, I won't count that one." if w or x else "You've already answered that one.")
        if data == "new:yes": self.plan, self.state = None, {}; return
        if data.startswith("pick:"): return self.pick_road(data[5:])
        if data.startswith("maybe:"):
            do = self.state.pop("maybe", None)
            if not do: return self.say("You've already answered that one.")
            if data != "maybe:yes": return self.say("Okay, I left it as it was.")
            self.deep = True; return self.hear(do)
        if data.startswith("q:"): return self.hear(dict(how="How am I doing?", went="Where did my money go this month?", left="How much do I have left?", free="How much can I spend?", fast="How can I get it sooner?").get(data[2:], "help"))
        if data.startswith("bye:"): return self.bye(data[4:])
        if data.partition(":")[0] in ("new", "land", "buy", "quiet", "did", "part", "skip", "swap", "set", "also", "order", "next", "drop", "unwrite", "kind", "spent", "ring", "bought", "leave"): return super().tap(data)

# ---- Messages coming in
locks, guard = {}, threading.Lock()
def lock(chat):
    with guard: return locks.setdefault(chat, threading.Lock())
def handle(update):
    """One update from Telegram. Telegram may send the same one twice, so each number is only used once."""
    with accounts.db() as c, c:
        if not c.execute("insert or ignore into updates values(?)", (int(update["update_id"]),)).rowcount: return
        c.execute("delete from updates where id<?", (int(update["update_id"]) - 5000,))
    tap = update.get("callback_query"); msg = (tap or {}).get("message") or update.get("message")
    if not msg or msg["chat"].get("type") != "private": return
    chat = int(msg["chat"]["id"]); sender = (tap or msg).get("from", {})
    with lock(chat):
        try:
            if tap:
                try: call("answerCallbackQuery", dict(callback_query_id=tap["id"])); call("editMessageReplyMarkup", dict(chat_id=chat, message_id=msg["message_id"])) if not tap.get("data", "").startswith(("part:", "swap:", "cur:other")) else None
                except Failed: pass  # an old button; the answer still counts
            else: call("sendChatAction", dict(chat_id=chat, action="typing"))
            t = Talk(chat, str(sender.get("first_name") or "")); text = str(msg.get("text") or msg.get("caption") or "")[:500]
            if tap: t.tap(str(tap.get("data", "")))
            elif m := re.fullmatch(r"/start\s+([\w-]{20,64})", text): t.link(m[1])
            elif msg.get("photo"): t.photo(msg["photo"])
            elif not text: t.say("I can read text and photos for now. Try \"I got 200k\".")
            elif text.startswith("/start"): t.say(f"Welcome back! {outlook(t.plan, t.today)}\n\n{HELP}") if t.plan else t.hear("hello") if not t.state.get("ask") else t.hear("help")
            else: t.hear(text)
            if t.who: t.keep()
        except Blocked: pass
        except Exception as e:
            print("message failed:", type(e).__name__, e if isinstance(e, Failed) else "", flush=True)
            try: say(chat, "Something went wrong on my side. Please send that again.")
            except (Failed, Blocked): pass

# ---- Speaking first
HOUR = 3600
def due(t, now):
    """The one thing worth saying right now, or None. At most one a day, only between 9am and 8pm where they live."""
    s, local = t.state, datetime.fromtimestamp(now, zone(t.zone))
    if t.muted or not t.plan or not 9 <= local.hour < 20 or now - s.get("spoke", 0) < 20 * HOUR: return None
    g, m = t.plan, code_of(t.plan); today = local.date(); lately = (today - timedelta(days=14)).isoformat(); used = [x for x in ledger.outs(g) if x["t"] >= lately]
    if today.day == 1 and any(x["t"][:7] == (today - timedelta(days=1)).isoformat()[:7] for x in ledger.outs(g)): b = (today - timedelta(days=1)); a = b.replace(day=1); k = ledger.by_kind(g, a.isoformat(), b.isoformat()); return f"{b:%B} is over. You earned {show(ledger.earned(g, a.isoformat(), b.isoformat()), m)} and spent {show(ledger.spent(g, a.isoformat(), b.isoformat()), m)}" + (f", most of it on {ledger.NAMES[k[0][0]].lower()}" if len(k) > 1 and k[0][0] != "other" else "") + (f". You start {today:%B} with {show(ledger.left(g), m)}." if ledger.left(g) >= 0 else "."), [[("Ring me from later on", "ring:month")]]
    if local.hour >= 18 and local.weekday() != 6 and used and now - s.get("heard", 0) < 72 * HOUR and not any(x["t"] == today.isoformat() for x in ledger.outs(g)): return "Did you spend anything today? Tell me now, while you remember, and I'll write it down.", None
    if g.get("none"):
        week = (today - timedelta(days=6)).isoformat(); i, o = ledger.earned(g, week, today.isoformat()), ledger.spent(g, week, today.isoformat())
        if today.weekday() == 6 and local.hour >= 17 and (i or o): return f"Your week: you earned {show(i, m)} and spent {show(o, m)}." + "".join("\n\n" + x["text"] for x in ledger.notes(g, today)[:1]), None
        if now - max(s.get("heard", 0), s.get("asked", 0)) > 7 * 24 * HOUR and (g["log"] or ledger.outs(g)): s["asked"] = now; return "It's been a week. What have you earned and spent since then? A rough guess is fine.", None
        return None
    if saved(g) >= g["price"] and not g.get("next"): return None
    for w in s.get("wait", []):
        if w.get("log") and not any(x.get("id") == w["id"] and not goals.kept(x) for x in g["log"]) or "n" in w and any(x["amount"] == w["amount"] and x.get("id") != w["id"] and goals.kept(x) for x in g["log"][int(w["n"]):]): continue
        if not w.get("told") and 3 * HOUR <= now - w["at"] < 72 * HOUR:
            w["told"] = True; return f"Did you move the {show(w['car'], m)} for {the(g) if saved(g) < g['price'] else goals.the(t.behind())} yet? It's the easiest one to spend by accident.", [[(f"I've moved {show(w['car'], m)}", "did:" + w["id"])], [("I moved a different amount", "part:" + w["id"]), ("Not this time", "skip:" + w["id"])]]
    week = (local.date() - timedelta(days=6)).isoformat(); got = [x for x in g["log"] if x["t"] >= week]
    if local.weekday() == 6 and local.hour >= 17 and got:
        kept, came = sum(map(goals.kept, got)), sum(x["amount"] for x in got)
        return f"Your week: {show(came, m) + ' came in and you' if came else 'You'} put aside {show(max(0, kept), m)}.\n\n{progress(g)} {outlook(g, local.date())}" + (f"\n\n{x}" if (x := t.week()) else "") + "".join(f"\n\n{x['text']}" for x in brain.notes(g, local.date()) if x["k"] in ("real", "rate"))[:400], None
    if local.weekday() == 6 and local.hour >= 17 and (x := t.week()): return x, None
    r = brain.rhythm(g, local.date()); quiet = min(30, max(7, round(r["every"] * 1.5))) if r else 7   # their own rhythm: someone paid monthly is not asked every week
    if now - max(s.get("heard", 0), s.get("asked", 0), *(datetime.fromisoformat(x["t"]).timestamp() for x in g["log"][-3:])) > quiet * 24 * HOUR: s["asked"] = now; return f"It's been {'a week' if quiet == 7 else f'{quiet} days'}. Did any money land?", [[("Yes", "quiet:yes"), ("Not yet", "quiet:no")]]
def tick(now=None):
    """Look at every chat once. Run hourly: by the server at home, by a scheduled wake-up on a Sprite."""
    now, sent = now or time.time(), 0
    with accounts.db() as c: chats = [r[0] for r in c.execute("select chat from chats where muted=0")]
    for chat in chats:
        with lock(chat):
            try:
                t = Talk(chat); say_now = due(t, now)
                if not say_now: continue
                t.state["spoke"] = now; t.keep(); t.say(*say_now); sent += 1
            except Blocked: t.muted = 1; t.keep()
            except Exception as e: print("reminder failed:", type(e).__name__, flush=True)
    with accounts.db() as c: people = [r[0] for r in c.execute("select person from talks where muted=0 and person in (select person from pushes)")]
    for who in people:
        with lock(who):
            try:
                p, k = accounts.by_id(who), accounts.talk(who); t = WebTalk(p["plan"], k["state"], k["zone"], who, k["muted"]); t.state["inbox"] = k["state"].get("inbox", []); say_now = due(t, now)
                if not say_now: continue
                text, rows = say_now; t.state["spoke"] = now; got = False
                for b in accounts.browsers(who):
                    r = push.send(b, dict(title="Tenpiece", body=text)); got |= bool(r)
                    if r is None: accounts.drop_browser(b["endpoint"])
                if got: t.say(text, rows); t.state["inbox"] = (t.state["inbox"] + t.out)[-5:]; t.keep(); sent += 1   # it is waiting in the chat when they open it
            except Exception as e: print("reminder failed:", type(e).__name__, flush=True)
    return sent
def caller(t, other):
    """The name on a notification: you, on the day you get there."""
    if t.plan.get("none"): return other
    p, _ = sums(t.plan, t.today); return f"You, {long(p['date'])}, calling" if p["need"] and p["date"] else other
def arrivals(who=None):
    """Tells people about payments their wallets received."""
    n = 0
    for e in wallets.untold(who):
        with lock(e["person"]):
            try:
                p, k = accounts.by_id(e["person"]), accounts.talk(e["person"]) or dict(state={}, zone="UTC", muted=0); code = p["plan"] and code_of(p["plan"]); r, usd = code and rates.rate(e["coin"], code), dict(rate=1) if e["coin"] in ("USDT", "USDC") else rates.rate(e["coin"], "USD")
                if usd and e["amount"] * usd["rate"] < wallets.SMALLEST or not r and time.time() - e["at"] > 72 * HOUR: wallets.told(e); continue
                if not r: continue   # no trustworthy rate yet: try again on the next look
                t = WebTalk(p["plan"], k["state"], k["zone"], e["person"], k["muted"]); short = t.arrived(e, rates.swap(e["amount"], r)); new = t.plan["log"][len(p["plan"]["log"]):]
                if not wallets.told(e): continue
                if new: accounts.change(e["person"], lambda g: g and {**g, "log": g["log"] + new})
                t.state["inbox"] = (k["state"].get("inbox", []) + t.out)[-8:]; t.keep(); n += 1; hour = datetime.now(zone(t.zone)).hour
                for b in [] if t.muted else accounts.browsers(e["person"]):
                    if push.send(b, dict(title=caller(t, "Money landed"), body=short, silent=not 8 <= hour < 22, tag=e["id"][-24:])) is None: accounts.drop_browser(b["endpoint"])
            except Exception as x: print("arrival failed:", type(x).__name__, x, flush=True)
    return n
def notice(who=None):
    wallets.look(who); n = arrivals(who)   # telling people comes first; a problem with the books must never hold it up
    try: records.fill(); records.snap(who)
    except Exception as e: print("records:", type(e).__name__, e, flush=True)
    return n
def watch():
    while True:
        time.sleep(60)
        try: wallets.rows() and notice()
        except Exception as e: print("wallets:", type(e).__name__, e, flush=True)
def clock():
    while True: time.sleep(600); accounts.claim("tick", 300) and tick()

# ---- Joining up with the website
_me = {}
def username():
    if not on(): return ""
    if reach() not in _me:
        try: _me[reach()] = call("getMe", wait=6)["username"]
        except (Failed, Blocked): return ""
    return _me[reach()]
secret = lambda: accounts.note("telegram", lambda: accounts.secrets.token_urlsafe(32))
def invite(who, plan, tz):
    """A Telegram link that carries this plan. Without an account yet, one is made. Gives (link, who)."""
    zone_ok = tz if isinstance(tz, str) and re.fullmatch(r"[\w+\-/]{1,50}", tz) else None
    with accounts.db() as c, c: who = who or accounts.new_guest(c, plan=plan); k = accounts.code(c, who, "chat", zone_ok)
    return f"https://t.me/{username()}?start={k}", who

def dress():
    """Gives the bot its name and descriptions, once for each wording."""
    for method, wording in (("setMyName", dict(name="Tenpiece")), ("setMyShortDescription", dict(short_description="Save for something big when your money comes in bits.")),
            ("setMyDescription", dict(description="Text me when money lands. I'll tell you what to put aside, what your must-pays need and what's free to spend. Your goal is a picture in ten pieces that join up as you save.\n\nI never see your bank account or move your money.")),
            ("setMyCommands", dict(commands=[dict(command=c, description=d) for c, d in (("status", "How am I doing?"), ("undo", "Take back the last one"), ("help", "What I can do"), ("web", "Open my plan on the website"), ("stop", "Stop reminders"), ("delete", "Delete everything"))]))):
        name, want = method + " " + accounts.sha(reach())[:12], accounts.sha(json.dumps(wording))
        with accounts.db() as c: old = c.execute("select value from notes where name=?", (name,)).fetchone()
        if old and old[0] == want: continue
        try: call(method, wording)
        except (Failed, Blocked) as e: print("telegram:", e, flush=True); continue
        with accounts.db() as c, c: c.execute("insert or replace into notes values(?,?)", (name, want))

def listen():
    """Online, Telegram calls us, which also wakes a sleeping Sprite. At home, we ask Telegram for new messages."""
    if accounts.site().startswith("https://"):
        try: call("setWebhook", dict(url=accounts.site() + "/telegram", secret_token=secret(), allowed_updates=["message", "callback_query"])); dress(); print("telegram: listening online", flush=True)
        except (Failed, Blocked) as e: print("telegram: could not switch on:", e, flush=True)
        return
    after, checked = 0, False
    while True:
        if not on(): time.sleep(3); continue
        try:
            if not checked:
                if call("getWebhookInfo").get("url"): print("telegram: this bot already works online, so it is left alone here", flush=True); return
                checked = True; dress(); print("telegram: listening as", username(), flush=True)
            for u in call("getUpdates", dict(offset=after, timeout=25, allowed_updates=["message", "callback_query"]), wait=40): after = u["update_id"] + 1; handle(u)
        except (Failed, Blocked) as e: print("telegram:", e, flush=True); time.sleep(5)
