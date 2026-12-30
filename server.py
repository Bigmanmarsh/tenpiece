"""Serves the planner. Without signing in, nothing is kept here: the plan lives in the visitor's own browser.
People who sign in with Google get their plan saved, so it opens on any device."""
import contextlib, hmac, json, os, re, sys, threading
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
ROOT = Path(__file__).resolve().parent; sys.path.insert(0, str(ROOT / "engine"))
import accounts, cloud, goals, ledger, lives, opening, planner, rates
VERSION = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "local"
try: import agent
except ImportError as e: agent = None; print("The chat is off:", e, "- run: pip install -r requirements.txt", flush=True)

class Told(ValueError): pass  # a problem worth explaining to the visitor

def number(v, hi=10**14):
    try: return min(hi, max(0, float(v)))
    except (TypeError, ValueError): return 0

def signed(v): return round(number(v) - number(-v if isinstance(v, (int, float)) else 0))
def dated(d, low="2000"): return isinstance(d, str) and bool(re.fullmatch(r"\d{4}-\d\d-\d\d", d)) and low <= d < "2100" and bool(date.fromisoformat(d))
def plan(b):
    whole = lambda k: round(number(b.get(k))); slow, good = whole("slow"), whole("good")
    if not slow + good: raise Told("Type roughly what you make in a month.")
    today, by = date.fromisoformat(str(b["today"])), date.fromisoformat(str(b["by"]))
    if not 0 < (by - today).days < 365 * 30: raise Told("Pick a date in the future.")
    p = planner.make(slow, good, whole("must"), whole("price"), whole("saved"), by, today, None if b.get("keep") is None else number(b["keep"], 1), whole("extra"), goals.waiting(line := [dict(price=round(number(n["price"])), have=signed(n["have"]), by=str(n["by"])) for n in (b.get("next") or [])[:goals.MOST + 1]], past := signed(b.get("past")), today))
    return dict(p, split=planner.split(whole("landed"), p), held=goals.held(line, past))

def opened(text, today):
    """The first sentence. When they give no date, it picks the first one that leaves them something to live on."""
    out, miss = opening.read(text, today)
    if "by" not in out and not miss:
        for n in (3, 6, 9, 12, 18, 24, 36, 48):
            by = opening.words._on(today, n); p = planner.make(out["slow"], out["good"], out["must"], out["price"], out.get("have", 0), by, today)
            if p["fits"] and p["free"] >= .15: break
        out["by"] = by.isoformat()
    return dict(got=out, missing=miss)
def wants(text, today):
    """Whether the first thing they said is about something to save for, not about what they earned or spent."""
    return bool(agent and not ledger.parse(agent.brain.quick(text), today) and opening.GOAL.search(text) and not ledger.ASKS.search(text) and (opening.words.amounts(text) or len(text.split()) <= 9) and not re.search(r"\b(know|see|track|tracking|check|understand|record|recording|stop|help|talk|spend|spending|budget)\b", text, re.I))
def started(b, today):
    """A new, empty book in the currency they named, or the one the page guessed."""
    said = next((c for _, c in opening.words.amounts(str(b.get("text", ""))[:500]) if c), None); c = said or str(b.get("code") or "")
    return ledger.book(c if re.fullmatch("[A-Z]{3,4}", c) else "USD", today)

def zone_of(b): z = b.get("zone"); return z if isinstance(z, str) and re.fullmatch(r"[\w+\-/]{1,50}", z) else "UTC"

def good(g):
    """A plan the agent can also work with, whoever sent it."""
    n = lambda v, low=0: isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= 10**15
    try:
        goals.tidy(g); ledger.tidy(g)
        if g.get("lives") is not None: g["lives"] = lives.tidy(g["lives"], len(g["log"]))
        return bool(dated(g["by"]) and all(dated(n["by"]) for n in g.get("next") or []) and isinstance(g["what"], str) and 0 < len(g["what"]) <= 60 and n(g["price"], 1) and n(g["have"], -10**15 if g.get("since") else 0) and n(g["slow"]) and n(g["good"], 1) and n(g["must"]) and (g.get("keep") is None or 0 <= g["keep"] <= 1)
        and re.fullmatch("[A-Z]{3,4}", g.get("code", "NGN")) and (g.get("earlier") is None or n(g["earlier"]["amount"]) and isinstance(g["earlier"]["year"], int)) and (g.get("pic") is None or isinstance(g["pic"], dict)) and len(g["log"]) <= 5000 and all(dated(x["t"]) and n(x["car"], -10**15) and n(x["amount"]) for x in g["log"]))
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError): return False

class App(SimpleHTTPRequestHandler):
    timeout = 60   # someone who goes quiet halfway does not hold a place for ever
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT / "web"), **k)
    def log_message(self, *a): pass
    def handle(self):
        try: super().handle()
        except ConnectionError: pass   # they hung up
    def do_POST(self):
        try: self.answer()
        except ConnectionError: raise
        except Exception as e:   # ours to fix, but they still get an answer
            print("a request failed:", self.path[:40], type(e).__name__, e, flush=True); self.close_connection = True; self.reply(dict(error="Something went wrong on my side. Try that again."), 500)
    def end_headers(self): self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store"); super().end_headers()
    def cookie(self, name):
        try: c = SimpleCookie(self.headers.get("Cookie", "")).get(name)
        except CookieError: return ""
        return c.value if c else ""
    def give(self, name, value, seconds):
        self.send_header("Set-Cookie", f"{name}={value}; Path=/; Max-Age={seconds}; HttpOnly; SameSite=Lax" + ("; Secure" if accounts.site().startswith("https") else ""))
    def go(self, where, *cookies):
        self.send_response(303); self.send_header("Location", where); self.send_header("Content-Length", "0")
        for c in cookies: self.give(*c)
        self.end_headers()
    def reply(self, out, code=200, *cookies):
        out = json.dumps(out).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out)))
        for c in cookies: self.give(*c)
        self.end_headers(); self.wfile.write(out)

    def road(self):
        """This Sprite is one of the two roads. It has a page of its own, answers its home, and does nothing else."""
        bought = accounts.setting("SIDE") == "with"; n, pays = lives.count(); one = lambda k, w: f"{k:,} {w}{'' if k == 1 else 's'}"
        page = (ROOT / "web" / "road.html").read_text(encoding="utf-8")
        for k, v in dict(TITLE="You bought it." if bought else "You left it.", WHAT="bought the thing they were asking about" if bought else "left it on the shelf", LIVES=one(n, "life").replace("lifes", "lives"), PAYS=one(pays, "payment"), HOME=accounts.setting("HOME_SITE"), OTHER="left it" if bought else "bought it").items(): page = page.replace("{{" + k + "}}", v)
        page = page.encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(page))); self.end_headers(); self.wfile.write(page)
    def do_GET(self):
        url = urlsplit(self.path)
        if accounts.setting("SIDE"):
            if url.path == "/api/health": return self.reply(dict(ok=True, app="Tenpiece road", side=accounts.setting("SIDE"), version=VERSION))
            return self.road() if url.path == "/" else super().do_GET() if url.path in ("/icon.svg", "/logo.svg") else self.send_error(404)
        if url.path in ("/", "/index.html"):
            page = (ROOT / "web" / "index.html").read_text(encoding="utf-8").replace("{{SITE}}", accounts.site()).encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(page))); self.end_headers(); return self.wfile.write(page)
        if url.path == "/api/health": return self.reply(dict(ok=True, app="Tenpiece", version=VERSION, on_a_sprite=accounts.setting("SPRITES") == "on", connectors=dict(deepgram=bool(cloud.door("deepgram")), groq=bool(cloud.door("groq")), openrouter=bool(cloud.door("openrouter"))), roads=[s for s in lives.SIDES if lives.road(s)], last_scheduled_look=accounts.when("look")))
        if url.path == "/api/me":
            lives.wake()
            p = accounts.person(self.cookie("visit"))
            return self.reply(dict(ready=accounts.ready(), erases=accounts.keyed(), user=p and dict(id=p["id"], name=p["name"], google=not accounts.guest(p["id"]), chat=accounts.has_chat(p["id"]), remind=bool(accounts.browsers(p["id"]))),
                plan=p and p["plan"], version=p["version"] if p else 0, telegram=bool(agent and agent.username()), push=agent and agent.push.public(), voice=bool(cloud.door("deepgram")), ai=bool(cloud.door("groq") or cloud.door("openrouter")), wallets=agent.wallets.shown(p["id"]) if agent and p else []))
        if url.path == "/api/records":
            p = accounts.person(self.cookie("visit")); return self.reply(agent.records.book(p["id"], (p["plan"] or {}).get("code", "NGN")) if agent and p else dict(wallets=[], weeks=[], moves=[]))
        if url.path == "/api/rate":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}; r = rates.rate(q.get("from"), q.get("to")); return self.reply(r) if r else self.reply(dict(error="No rate for that just now."), 404)
        if url.path == "/auth/google":
            if not accounts.ready(): return self.go("/?signin=off")
            if self.headers.get("Host") != urlsplit(accounts.site()).netloc: return self.go(accounts.site() + "/auth/google")  # cookies must match the address Google returns to
            where, secret = accounts.begin(); return self.go(where, ("signin", secret, 600))
        if url.path == "/auth/callback":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}; state, _, proof = self.cookie("signin").partition("."); done = ("signin", "", 0)
            if not state or not hmac.compare_digest(state.encode(), q.get("state", "").encode()): return self.go("/?signin=failed", done)
            if not q.get("code"): return self.go("/?signin=" + ("cancelled" if q.get("error") == "access_denied" else "failed"), done)
            try: token = accounts.finish(q["code"], proof, accounts.person(self.cookie("visit")))
            except accounts.Refused as e: print("sign-in refused:", e, flush=True); return self.go("/?signin=failed", done)
            return self.go("/", ("visit", token, accounts.DAYS * 86400), done)
        super().do_GET()

    def answer(self):
        try: size = int(self.headers.get("Content-Length", 0))
        except ValueError: size = -1
        limit = {"/api/plan": 10000, "/api/voice": 3_000_000, "/api/speak": 4000, "/api/notes": 3_000_000, "/api/call": 3_000_000, "/api/open": 4000, "/api/live": 200_000, "/api/save": accounts.BIGGEST, "/auth/signout": 100, "/api/forget": 100, "/auth/chat": 200, "/api/telegram": accounts.BIGGEST, "/telegram": 1_000_000, "/api/chat": 3_000_000, "/api/remind": accounts.BIGGEST, "/api/inbox": 100, "/api/wallet": accounts.BIGGEST}.get(self.path)
        if limit is None or accounts.setting("SIDE") and self.path != "/api/live": return self.send_error(404)
        if not 0 <= size <= limit:
            self.close_connection = True; left = min(max(size, 0), 30_000_000)
            while left > 0 and (bit := self.rfile.read(min(left, 65536))): left -= len(bit)   # let the browser finish, or it never sees the reason
            return self.reply(dict(error="That is too big to save. Try a smaller photo."), 413)
        raw = self.rfile.read(size) or b"{}"
        try:
            if self.path == "/api/notes":
                b = json.loads(raw); g = b.get("plan")
                if not agent or not good(g): return self.reply(dict(error="That plan can't be read."), 400)
                today, others = agent.datetime.now(agent.zone(zone_of(b))).date(), g.get("lives") or []; wait = agent.tidy_state(dict(wait=b.get("wait")))["wait"]
                return self.reply(dict(notes=ledger.notes(g, today) if g.get("none") else (ledger.notes(g, today)[:1] + agent.brain.notes(g, today))[:3], others=[agent.calls.card(g, l, d, today) for l, d in zip(others, lives.visit(g, others, today, wait))]))
            if self.path == "/api/live":  # another Sprite of ours, proved by the key they share
                d = lives.answer(raw, self.headers.get("X-Road")); return self.reply(d) if d else self.reply({}, 403)
            if self.path == "/api/open":
                b = json.loads(raw); text, today = str(b.get("text", ""))[:500], agent.datetime.now(agent.zone(zone_of(b))).date() if agent else date.today(); return self.reply(dict(opened(text, today), goal=wants(text, today)))
            if self.path == "/api/call":
                b = json.loads(raw); g = b.get("plan")
                if not agent or not good(g): return self.reply(dict(error="That plan can't be read."), 400)
                today, others = agent.datetime.now(agent.zone(zone_of(b))).date(), g.get("lives") or []; wait = agent.tidy_state(dict(wait=b.get("wait")))["wait"]
                if b.get("id"): l = next((l for l in others if l["id"] == b["id"]), None); return self.reply(dict(call=l and agent.calls.other(g, l, today, wait)))
                return self.reply(dict(call=(agent.calls.monthend if g.get("none") else agent.calls.first)(g, today)))
            if self.path == "/api/plan": return self.reply(plan(json.loads(raw)))
            if self.path == "/telegram":  # Telegram itself, proved by the secret we gave it
                if not agent or not hmac.compare_digest(self.headers.get("X-Telegram-Bot-Api-Secret-Token", "").encode(), agent.secret().encode()): return self.reply({}, 403)
                agent.handle(json.loads(raw)); return self.reply({})
            if self.headers.get("Origin") != accounts.site(): return self.reply(dict(error="This request came from another site."), 403)
            if self.path == "/api/voice":
                kind = self.headers.get("Content-Type", "")
                if not re.fullmatch(r"(audio|video)/(webm|ogg|mp4|mpeg|wav|x-wav|aac)(; ?codecs=[\w.,\"]+)?", kind) or size < 200: raise ValueError("not a recording")
                said = cloud.listen(raw, kind); return self.reply(dict(text=said)) if said else self.reply(dict(error="I couldn't make that out. Try again, a little closer to the phone."), 422)
            if self.path == "/api/speak":
                b = json.loads(raw); sound = cloud.speak(str(b["text"])[:900], "low" if b.get("voice") == "low" else "high"); self.send_response(200); self.send_header("Content-Type", "audio/mpeg"); self.send_header("Content-Length", str(len(sound))); self.end_headers(); return self.wfile.write(sound)
            token = self.cookie("visit"); p = accounts.person(token)
            if self.path == "/auth/signout": accounts.leave(token); return self.reply({}, 200, ("visit", "", 0))
            if self.path == "/auth/chat":
                token = accounts.enter(str(json.loads(raw)["code"])); return self.reply({}, 200, ("visit", token, accounts.DAYS * 86400)) if token else self.reply(dict(error="That link has already been used or is too old. Send /web in Telegram for a new one."), 400)
            if self.path == "/api/telegram":
                b = json.loads(raw)
                if not (agent and agent.username()): return self.reply(dict(error="Telegram is not switched on yet."), 503)
                if not p and not good(b["plan"]): raise ValueError("not a plan")
                url, who = agent.invite(p and p["id"], b["plan"], b.get("zone")); return self.reply(dict(url=url), 200, *([] if p else [("visit", accounts.visit_for(who), accounts.DAYS * 86400)]))
            if self.path in ("/api/chat", "/api/remind", "/api/wallet") and not agent: return self.reply(dict(error="The chat is not switched on here."), 503)
            if self.path == "/api/chat":
                b = json.loads(raw); tz = zone_of(b)
                if b["plan"] is None and "text" in b: b["plan"] = started(b, agent.datetime.now(agent.zone(tz)).date())
                if not good(b["plan"]): raise ValueError("not a plan")
                with agent.lock(p["id"]) if p else contextlib.nullcontext():
                    k = p and accounts.talk(p["id"]) or {}; t = agent.WebTalk(b["plan"], k.get("state", b.get("state")), tz, p and p["id"], k.get("muted", 0))
                    if b.get("write"):   # typed into the boxes on the page
                        w = b["write"]; cost = round(number(w["amount"])); way = "in" if w.get("way") == "in" else "out"; what = opening.words.clean(str(w.get("what") or ""), 60); code = str(w.get("code") or "")
                        if cost < 1: raise Told("Type how much it was.")
                        if not dated(w["t"]) or w["t"] > t.today.isoformat(): raise Told("Pick today or a day before it.")
                        ledger.write(t, [dict(way=way, amount=cost / 100, code=code if re.fullmatch("[A-Z]{3,4}", code) else None, what=what, kind="" if way == "in" else w.get("kind") if w.get("kind") in ledger.NAMES else ledger.kind_of(what), t=w["t"])])
                    elif b.get("goal"):   # filled in on the page, so nothing has to be read out of a sentence
                        w = dict(what=opening.words.clean(str(b["goal"]["what"])), price=round(number(b["goal"]["price"])), by=str(b["goal"]["by"]))
                        if not w["what"] or w["price"] < 1 or not dated(w["by"], t.today.isoformat()): raise Told("Type what it is, what it costs and a date in the future.")
                        t.wish(w)
                    elif b.get("buy"):
                        cost = round(number(b["buy"]["cost"]))
                        if cost < 1: raise Told("Type what it costs.")
                        t.state["want"] = opening.words.clean(str(b["buy"].get("what") or ""), 32); t.buy(cost)
                    else: t.tap(str(b["tap"])[:40]) if b.get("tap") else t.hear(str(b["text"])[:500])
                    if t.plan is not None and not good(json.loads(json.dumps(t.plan))): raise Told("That number is too big for me. Check it and try again.")
                    if k.get("state", {}).get("inbox"): t.state["inbox"] = k["state"]["inbox"]   # a reminder that arrived while they were typing
                    t.keep(); t.state.pop("inbox", None)
                return self.reply(dict(replies=t.out, plan=t.plan, state=t.state))
            if self.path == "/api/remind":
                b = json.loads(raw); tz = zone_of(b)
                if b.get("off"):
                    if p: accounts.drop_browser(str(b["off"]), p["id"])
                    return self.reply({})
                if not good(b["plan"]) or not agent.push.good(b.get("sub")): raise ValueError("not a browser")
                who = p and p["id"]
                if not who:
                    with accounts.db() as c, c: who = accounts.new_guest(c, plan=b["plan"])
                k = accounts.talk(who) or {}; accounts.keep_talk(who, tz, {**(k.get("state") or agent.tidy_state(b.get("state"))), "heard": agent.time.time()}); accounts.add_browser(who, b["sub"])
                return self.reply({}, 200, *([] if p else [("visit", accounts.visit_for(who), accounts.DAYS * 86400)]))
            if self.path == "/api/wallet":
                b = json.loads(raw)
                if b.get("remove"): p and agent.wallets.remove(p["id"], str(b["remove"])[:100]); return self.reply({})
                if not good(b["plan"]): raise ValueError("not a plan")
                tz = zone_of(b); agent.wallets.sort_of(str(b["add"])[:400]); who = p and p["id"]
                if not who:
                    with accounts.db() as c, c: who = accounts.new_guest(c, plan=b["plan"])
                agent.wallets.add(who, str(b["add"]), b.get("name"))
                if not accounts.talk(who): accounts.keep_talk(who, tz, agent.tidy_state(b.get("state")))
                threading.Thread(target=agent.notice, args=(who,), daemon=True).start()   # remember what is there now, so only new money counts
                return self.reply({}, 200, *([] if p else [("visit", accounts.visit_for(who), accounts.DAYS * 86400)]))
            if not p: return self.reply(dict(error="You have been signed out."), 401)
            if self.path == "/api/inbox":
                with agent.lock(p["id"]):
                    k = accounts.talk(p["id"]); new = k["state"].pop("inbox", []) if k else []
                    if new: accounts.keep_talk(p["id"], k["zone"], k["state"], k["muted"])
                return self.reply(dict(replies=new))
            if self.path == "/api/forget": accounts.forget(p["id"]); return self.reply({}, 200, ("visit", "", 0))
            b = json.loads(raw); mine = b["plan"]
            if mine is not None and not good(mine): raise ValueError("not a plan")
            return self.reply(dict(version=accounts.save(p["id"], mine, int(b["seen"]))))
        except cloud.Down as e: print("connector:", e, flush=True); return self.reply(dict(error="Voice has reached its limit for today. You can still type." if str(e) == "limit" else "Voice isn't working just now. You can still type."), 503)
        except accounts.Moved: p = accounts.person(token); return self.reply(dict(plan=p["plan"], version=p["version"]), 409)
        except accounts.Refused: return self.reply(dict(error="Your account could not be deleted just now. Nothing was removed. Try again in a minute."), 502)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as e: return self.reply(dict(error=str(e) if isinstance(e, Told) or agent and isinstance(e, agent.wallets.Bad) else "Something in there could not be read."), 400)

if __name__ == "__main__":
    if "tick" in sys.argv and accounts.setting("SIDE"): sys.exit("a road has nothing to look for: its payments come from home")
    if "tick" in sys.argv: accounts.claim("look", 0); print(agent.notice(), "payments,", agent.tick() if accounts.claim("tick", 300) else 0, "reminders sent"); sys.exit()  # the scheduled wake-up on a Sprite runs this
    if agent and not accounts.setting("SIDE"): [threading.Thread(target=f, daemon=True).start() for f in (agent.listen, agent.clock, agent.watch)]
    threading.Thread(target=planner.draws, daemon=True).start()   # the first sum is the slow one, so do it before anyone asks
    port = int(os.environ.get("PORT", 8130)); print("open http://localhost:%d" % port, flush=True)
    ThreadingHTTPServer.request_queue_size = 256   # one page asks for ten files at once; the usual queue of five turned people away
    ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), port), App).serve_forever()
