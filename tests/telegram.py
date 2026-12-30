"""Talks to the agent through a stand-in for Telegram on this computer. No real message is sent.
python tests/telegram.py          runs the checks
python tests/telegram.py serve    opens a practice site on http://localhost:8150 with a pretend bot"""
import io, json, os, re, subprocess, sys, tempfile, threading, time, http.client
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT, APP, FAKE = Path(__file__).resolve().parent.parent, 8150, 8151
sent, queue, trouble, bad, n = [], [], set(), [], [0]

class Pretend(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, result, code=200):
        b = result if isinstance(result, bytes) else json.dumps(dict(ok=code == 200, result=result)).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.out(PHOTO)
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"])); what = self.path.split("/")[-1]
        if what in trouble: return self.out({}, 403 if "blocked" in trouble else 500)
        if what == "getMe": return self.out(dict(username="practice_bot"))
        if what == "getWebhookInfo": return self.out(dict(url=""))
        if what == "getUpdates":
            time.sleep(.2); q = list(queue); queue.clear(); return self.out(q)
        if what == "getFile": return self.out(dict(file_path="photos/a.jpg"))
        if "multipart" in self.headers["Content-Type"]:
            parts = dict(re.findall(rb'name="(\w+)"\r\n\r\n(.*?)\r\n--', raw, re.S)); b = dict(text=parts[b"caption"].decode(), chat_id=int(parts[b"chat_id"]), photo=raw[raw.index(b"image/jpeg\r\n\r\n") + 14:raw.rindex(b"\r\n--")]); b["reply_markup"] = json.loads(parts[b"reply_markup"]) if b"reply_markup" in parts else None
        else: b = json.loads(raw)
        if what in ("sendMessage", "sendPhoto"): sent.append(b)
        self.out(True)
def ok(what, good, seen=None): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", repr(seen if seen is not None else sent[-1:] and sent[-1]["text"])[:600]))

if __name__ == "__main__":
    folder = tempfile.mkdtemp(); os.environ.update(DATA=folder, SITE=f"http://localhost:{APP}", PORT=str(APP), TELEGRAM_URL=f"http://127.0.0.1:{FAKE}/bot", TELEGRAM_FILES=f"http://127.0.0.1:{FAKE}/file", WORKOS_API_KEY="", WORKOS_CLIENT_ID="")
    os.environ["RATES"] = "off"
    def table(ngn=1400, check=1398, day=None): Path(folder, "rates.json").write_text(json.dumps(dict(at=time.time(), day=day or datetime.now().date().isoformat(), main=dict(USD=1, USDT=1, USDC=1, NGN=ngn, KES=130), check=dict(USD=1, USDT=1, NGN=check, KES=130))))
    sys.path.insert(0, str(ROOT / "engine")); import accounts, agent, planner, rates; from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (900, 1200), "#2288cc").save(b, "JPEG"); PHOTO = b.getvalue()
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", FAKE), Pretend).serve_forever, daemon=True).start()
    app = subprocess.Popen([sys.executable, str(ROOT / "server.py")]) if True else None
    try:
        if "serve" in sys.argv: app.wait(); sys.exit()
        num = [100]
        def tell(text=None, chat=7, name="Ada", **extra):
            num[0] += 1; before = len(sent); agent.handle(dict(update_id=num[0], message=dict(chat=dict(id=chat, type="private"), **{"from": dict(first_name=name)}, **({"text": text} if text else {}), **extra))); return " // ".join(m["text"] for m in sent[before:])
        def buttons(): return [b for row in ((sent[-1].get("reply_markup") or {}).get("inline_keyboard") or []) for b in row]
        def press(label, chat=7):
            d = next(b["callback_data"] for b in buttons() if label in b["text"]); num[0] += 1; before = len(sent); agent.handle(dict(update_id=num[0], callback_query=dict(id="1", data=d, **{"from": dict(first_name="Ada")}, message=dict(message_id=1, chat=dict(id=chat, type="private"))))); return " // ".join(m["text"] for m in sent[before:]), d
        plan = lambda chat=7: agent.Talk(chat).plan
        # starting from nothing
        r = tell("/start"); ok("says hello and asks the first question", "Hi Ada" in r and "saving for" in r)
        r = tell("I'm saving for a Toyota Corolla"); ok("asks the price", "cost" in r); r = tell("4.5m"); ok("asks the currency when it is missing", "currency" in r and len(buttons()) == 8)
        r, _ = press("Naira"); ok("then the date", "When" in r); r = tell("soonish"); ok("does not guess a date", "couldn't read" in r); r = tell("December 2027"); ok("then a slow month", "slow month" in r)
        r = tell("a bit"); ok("needs a number", "need a number" in r); tell("300k"); r = tell("1.5m"); ok("then must-pays", "must you pay" in r); r = tell("$350"); ok("notices another currency when there is no rate", "NGN" in r); table(); r = tell("$250"); ok("turns a monthly amount into the plan's currency", "about ₦350,000" in r); r = tell("0")
        g = plan(); ok("makes the plan", g and (g["what"], g["price"], g["slow"], g["good"], g["must"], g["have"], g["by"], g["code"]) == ("a Toyota Corolla", 45e7, 3e7, 15e7, 35e6, 0, "2027-12-31", "NGN") and "yours by" in r and "photo" in sent[-1], g)
        # money landing
        r = tell("I got 400k"); p = planner.make(3e7, 15e7, 35e6, 45e7, 0, agent.date(2027, 12, 31), agent.Talk(7).today); s = planner.split(40000000, p); ok("splits a payment exactly as the planner does", all(agent.show(s[k], "NGN") in r for k in s) and "photo" in sent[-1] and Image.open(io.BytesIO(sent[-1]["photo"])).format == "JPEG")
        ok("earned at once, nothing put aside until you say so", len(plan()["log"]) == 1 and plan()["log"][0]["car"] == 0); r, d = press("I've moved"); ok("counts it once confirmed", plan()["log"][0]["car"] == s["car"] and "put aside" in r)
        num[0] += 1; agent.handle(dict(update_id=num[0], callback_query=dict(id="1", data=d, message=dict(message_id=1, chat=dict(id=7, type="private"))))); ok("a second tap does not count twice", len(plan()["log"]) == 1 and "already answered" in sent[-1]["text"])
        k = len(sent); agent.handle(dict(update_id=num[0], message=dict(chat=dict(id=7, type="private"), text="I got 1m"))); ok("the same message sent twice is ignored", len(sent) == k)
        tell("got 100k"); r, _ = press("different"); r = tell("20k"); ok("a different amount is counted instead", plan()["log"][-1]["car"] == 2000000 and plan()["log"][-1]["amount"] == 10000000); tell("got 50k"); press("Not this time"); ok("not this time: nothing saved, still money they made", len(plan()["log"]) == 3 and plan()["log"][-1]["car"] == 0 and plan()["log"][-1]["amount"] == 5000000)
        r = tell("I got 200 usdt from a client"); ok("splits a payment in USDT", "USDT 200 is about ₦280,000 (1 USDT is about ₦1,400" in r and "₦280,000 landed" in r); r, _ = press("different amount in NGN"); ok("asks what you really got", "How much did you get in NGN" in r)
        r = tell("275k"); ok("and uses that instead", "₦275,000 landed" in r and len([w for w in agent.Talk(7).state["wait"] if w["amount"] == 28000000]) == 0); press("I've moved"); x = plan()["log"][-1]; ok("remembers it was USDT", x["paid"] == dict(code="USDT", amount=200) and x["amount"] == 27500000, x); tell("undo")
        r = tell("can I buy a $30 game?"); ok("prices in dollars too", "$30 is about ₦42,000" in r and "Corolla" in r); r = tell("what if I get 1,000 usdt"); ok("and what-ifs", "If ₦1,400,000 lands" in r)
        table(check=1200); r = tell("I got 50 usdt"); ok("asks you when the two sources disagree", "can't get today's rate" in r); tell("70k"); press("Not this time"); table(day="2026-01-01"); ok("never uses an old rate", rates.rate("USDT", "NGN") is None); Path(folder, "rates.json").unlink()
        r = tell("I got $200"); ok("does not mix currencies", "in NGN" in r); r = tell("300,000"); ok("then takes the converted amount", "₦300,000 landed" in r); press("Not this time")
        r = tell("I got 200k and 50k"); ok("adds up two amounts", "₦250,000 landed" in r); press("Not this time"); r = tell("money landed!"); ok("asks how much", "How much" in r); r = tell("60k"); ok("and uses the answer", "₦60,000 landed" in r); press("Not this time")
        k = len(plan()["log"]); r = tell("I will get 500k tomorrow"); ok("does not count money that has not come", "really in your hands" in r and len(plan()["log"]) == k)
        r = tell("what if I get 1m"); ok("shows a what-if without buttons", "If ₦1,000,000 lands" in r and not buttons())
        # buying, taking out, undoing
        r = tell("can I buy shoes for 45k?"); ok("says what a purchase does", re.search(r"\d+ days? later, on|still comes on time", r) and "free to spend" in r); before = agent.saved(plan())
        r = tell("I took 50k from my savings"); ok("takes money out honestly", agent.saved(plan()) == before - 5000000 and "took ₦50,000 out" in r); r = tell("undo"); ok("undo puts it back", agent.saved(plan()) == before)
        r = tell("I took 90m from my savings"); ok("cannot take out more than there is", "can't take out more" in r and agent.saved(plan()) == before); r = tell("75k"); ok("asks what a bare amount is", len(buttons()) == 3); r, _ = press("want to buy"); ok("and follows the answer", "savings" in r)
        r = tell("my must-pays are now 200k"); ok("changes must-pays", plan()["must"] == 2e7); r = tell("the car now costs 5m"); ok("changes the price", plan()["price"] == 5e8); r = tell("change the date to March 2028"); ok("changes the date", plan()["by"] == "2028-03-31")
        r = tell("how am I doing?"); ok("gives progress", "% of the Toyota Corolla" in r and "photo" in sent[-1]); r = tell("I like football"); ok("admits when it does not understand", "didn't get that" in r)
        tell(photo=[dict(file_id="s", width=90, height=120), dict(file_id="b", width=900, height=1200)]); ok("uses a photo you send", plan()["pic"]["own"] and plan()["pic"]["src"].startswith("data:image/jpeg"))
        r = tell(voice=dict(file_id="v")); ok("is honest about voice notes", "text and photos" in r)
        k = len(sent); num[0] += 1; agent.handle(dict(update_id=num[0], message=dict(chat=dict(id=-5, type="group"), text="I got 5k"))); ok("stays quiet in groups", len(sent) == k)
        # speaking first
        mon = datetime(2026, 12, 28, 11, tzinfo=timezone.utc).timestamp(); H = 3600
        def fake_state(**k):
            t = agent.Talk(7); t.state = k; t.keep()
        wait = [dict(id="abc", amount=1e7, car=4e6, at=mon - 4 * H)]
        fake_state(wait=wait, heard=mon); k = len(sent); agent.tick(mon); ok("reminds you to move the money", len(sent) == k + 1 and "Did you move the ₦40,000" in sent[-1]["text"]); agent.tick(mon + 60); agent.tick(mon + 24 * H); ok("only once", len(sent) == k + 1)
        before = agent.saved(plan()); press("I've moved"); ok("the reminder's button works", agent.saved(plan()) == before + 4000000)
        fake_state(wait=wait, heard=mon); k = len(sent); agent.tick(mon + 11 * H); ok("never at night", len(sent) == k)
        fake_state(heard=mon); k = len(sent); agent.tick(mon + 24 * H); ok("not while payments are recent", len(sent) == k); agent.tick(mon + 14 * 24 * H); ok("asks after a quiet week", "Did any money land" in sent[-1]["text"]); r, _ = press("Yes"); r = tell("80k"); ok("and takes the answer from there", "₦80,000 landed" in r)
        fake_state(heard=mon); agent.accounts.change(agent.Talk(7).who, lambda g: {**g, "log": g["log"] + [dict(t="2027-01-02", amount=30000000, car=9000000)]}); k = len(sent); agent.tick(datetime(2027, 1, 3, 17, 30, tzinfo=timezone.utc).timestamp()); ok("sums up the week on Sunday evening", len(sent) == k + 1 and "Your week" in sent[-1]["text"])
        tell("stop"); fake_state(heard=mon); k = len(sent); agent.tick(mon + 14 * 24 * H); ok("stop means stop", len(sent) == k); tell("remind me"); trouble.update({"sendMessage", "blocked"}); fake_state(heard=0); agent.tick(mon + 14 * 24 * H); trouble.clear(); ok("goes quiet when someone blocks it", agent.Talk(7).muted == 1); tell("remind me")
        # with the website
        for _ in range(60):
            try: http.client.HTTPConnection("127.0.0.1", APP, timeout=5).connect(); break
            except OSError: time.sleep(.1)
        def web(method, path, jar, body=None, head=None):
            c = http.client.HTTPConnection("127.0.0.1", APP, timeout=20); c.request(method, path, body and json.dumps(body), {"Host": f"localhost:{APP}", "Origin": f"http://localhost:{APP}", "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items()), **(head or {})}); a = c.getresponse(); raw = a.read()
            for v in a.headers.get_all("Set-Cookie") or []: k, val = v.split(";")[0].split("=", 1); jar[k] = val
            return a.status, json.loads(raw)
        jar, g = {}, dict(what="laptop", price=90000000, have=0, slow=20000000, good=60000000, must=10000000, keep=None, code="NGN", by="2027-12-31", log=[], pic=None)
        s, d = web("POST", "/api/telegram", jar, dict(plan=g, zone="Africa/Lagos")); link = d["url"].split("start=")[1]; ok("the website makes a Telegram link", s == 200 and d["url"].startswith("https://t.me/practice_bot?start="))
        r = tell("/start " + link, chat=8, name="Bo"); ok("the plan arrives in Telegram", "I've got your plan" in r and plan(8)["what"] == "laptop"); r = tell("/start " + link, chat=9); ok("the link works once", "already been used" in r)
        tell("I got 100k", chat=8); press("I've moved", 8); s, d = web("GET", "/api/me", jar); ok("the website sees what Telegram saved", len(d["plan"]["log"]) == 1 and d["user"]["chat"] and d["user"]["name"] == "Bo" and not d["user"]["google"])
        s, d2 = web("POST", "/api/save", jar, dict(plan={**d["plan"], "price": 100000000}, seen=d["version"])); ok("Telegram sees what the website saved", s == 200 and plan(8)["price"] == 100000000)
        s, d = web("POST", "/api/telegram", {}, dict(plan=g, zone="x")); r = tell("/start " + d["url"].split("start=")[1], chat=8); ok("asks before replacing a plan", "already has a plan" in r and plan(8)["price"] == 100000000); press("Keep", 8); ok("and keeps it if you say so", plan(8)["price"] == 100000000)
        table(); ok("the website gets the same rate", web("GET", "/api/rate?from=USDT&to=NGN", {}) == (200, dict(rate=1400, day=datetime.now().date().isoformat())) and web("GET", "/api/rate?from=../x&to=NGN", {})[0] == 404 and web("GET", "/api/rate", {})[0] == 404)
        for what, b in (("junk", 5), ("a missing price", {**g, "price": None}), ("words for numbers", {**g, "slow": "x"}), ("a bad log", {**g, "log": [1]})): ok("refuses " + what, web("POST", "/api/telegram", {}, dict(plan=b))[0] == 400)
        with accounts.db() as c, c: k = accounts.code(c, agent.Talk(8).who, "web")
        j = {}; s, _ = web("POST", "/auth/chat", j, dict(code=k)); ok("Telegram can open the website once", s == 200 and web("GET", "/api/me", j)[1]["plan"]["what"] == "laptop" and web("POST", "/auth/chat", {}, dict(code=k))[0] == 400)
        u = dict(update_id=900001, message=dict(chat=dict(id=8, type="private"), text="how am I doing?")); ok("only Telegram can post messages", web("POST", "/telegram", {}, u)[0] == 403 and web("POST", "/telegram", {}, u, {"X-Telegram-Bot-Api-Secret-Token": "wrong"})[0] == 403)
        k = len(sent); s, _ = web("POST", "/telegram", {}, u, {"X-Telegram-Bot-Api-Secret-Token": agent.secret()}); ok("the online way in works", s == 200 and len(sent) == k + 1)
        k = len(sent); queue.append(dict(update_id=900002, message=dict(chat=dict(id=8, type="private"), text="undo"))); [time.sleep(.1) for _ in range(40) if len(sent) == k]; ok("the at-home way in works", len(sent) > k)
        r = tell("delete my account", chat=8); press("Delete everything", 8); ok("deletes everything", agent.Talk(8).who is None and web("GET", "/api/me", jar)[1]["user"] is None)
        # many people at once
        t0 = time.time(); T = [threading.Thread(target=lambda c=c: [agent.handle(dict(update_id=2000 + c * 10 + i, message=dict(chat=dict(id=c, type="private"), text=x))) for i, x in enumerate(("hi", "a bike", "$900", "in 8 months", "100", "400", "50", "0"))]) for c in range(20, 32)]; [t.start() for t in T]; [t.join() for t in T]; ok("twelve people can set up at the same time", all((plan(c) or {}).get("price") == 90000 for c in range(20, 32)), [plan(c) and plan(c)["price"] for c in range(20, 32)])
        trouble.add("sendPhoto"); r = tell("how am I doing?"); trouble.clear(); ok("still answers when a picture fails", "put aside" in r)
        ok("no message shows a key or an error", not any(re.search(r"Traceback|Error|bot\d|went wrong", m["text"]) for m in sent), [m["text"] for m in sent if "wrong" in m["text"]])
        print(f"{n[0] - len(bad)} of {n[0]} passed")
    finally: app.terminate(); app.wait()
    sys.exit(bool(bad))
