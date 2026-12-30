"""The chat and the notifications, against a pretend push service on this computer. python tests/chat.py"""
import base64, http.client, json, os, subprocess, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import http_ece   # someone else's library, so our own encryption is not marking its own homework: pip install http_ece
from cryptography.hazmat.primitives.asymmetric import ec
ROOT, APP, FAKE = Path(__file__).resolve().parent.parent, 8160, 8161
got, gone, bad, n = [], set(), [], [0]
class Service(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self): got.append((self.path, self.headers, self.rfile.read(int(self.headers["Content-Length"])))); self.send_response(410 if self.path in gone else 201); self.send_header("Content-Length", "0"); self.end_headers()
def ok(what, good, seen=""): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", str(seen)[:400]))
SITE = f"http://localhost:{APP}"; os.environ.update(DATA=tempfile.mkdtemp(), SITE=SITE, PORT=str(APP), RATES="off", PUSH_TEST=f"http://127.0.0.1:{FAKE}/", TELEGRAM_BOT_TOKEN="", WORKOS_API_KEY="", WORKOS_CLIENT_ID="")
sys.path.insert(0, str(ROOT / "engine"))
def ask(path, body=None, cookie="", origin=SITE):
    c = http.client.HTTPConnection("127.0.0.1", APP, timeout=20); c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, {"Origin": origin, "Cookie": cookie, "Content-Type": "application/json", "Host": f"localhost:{APP}"})
    r = c.getresponse(); b = r.read(); return r.status, json.loads(b or b"{}"), (r.getheader("Set-Cookie") or "").split(";")[0]
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
day = lambda d: (datetime.now(timezone.utc).date() + timedelta(days=d)).isoformat()
G = lambda **k: {**dict(what="a car", price=450000000, by=day(365), have=60000000, log=[], keep=None, slow=40000000, good=160000000, must=35000000, code="NGN", pic=None), **k}
def count(t):
    with accounts.db() as c: return c.execute("select count(*) from " + t).fetchone()[0]
def chat(plan, state=None, cookie="", **k): s, d, _ = ask("/api/chat", dict(plan=plan, state=state or {}, zone="UTC", **k), cookie); return s, d
def browser(name):
    key, auth = ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
    return dict(sub=dict(endpoint=f"http://127.0.0.1:{FAKE}/{name}", keys=dict(p256dh=b64(key.public_key().public_bytes(*push.RAW)), auth=b64(auth))), open=lambda b: json.loads(http_ece.decrypt(b, private_key=key, auth_secret=auth, version="aes128gcm")))

threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", FAKE), Service).serve_forever, daemon=True).start()
app = subprocess.Popen([sys.executable, str(ROOT / "server.py")], stdout=subprocess.DEVNULL)
try:
    for _ in range(80):
        try: ask("/api/me"); break
        except OSError: time.sleep(.1)
    import accounts, agent, push
    # -- talking, with no account
    s, d = chat(G(), text="I got 200k"); r = d["replies"][-1]; k = d["state"]["wait"][0]["id"]
    ok("splits a payment", s == 200 and r["text"].startswith("₦200,000 landed") and r["more"] > 0, d); ok("it is earned at once, and nothing is put aside before they say so", len(d["plan"]["log"]) == 1 and d["plan"]["log"][0]["amount"] == 20000000 and d["plan"]["log"][0]["car"] == 0, d)
    ok("the parts add up", sum(int(l.split()[0].strip("₦").replace(",", "")) for l in r["text"].split("\n") if l.startswith("₦") and "landed" not in l) == 200000, r["text"])
    s, e = chat(d["plan"], d["state"], tap="did:" + k); ok("the button puts it aside", len(e["plan"]["log"]) == 1 and e["plan"]["log"][0]["amount"] == 20000000 and e["state"]["wait"] == [], e)
    s, f = chat(e["plan"], e["state"], tap="did:" + k); ok("tapping twice counts once", len(f["plan"]["log"]) == 1, f)
    s, f = chat(e["plan"], e["state"], text="undo"); ok("undo", f["plan"]["log"] == [], f)
    s, f = chat(d["plan"], d["state"], tap="part:" + k); s, f = chat(f["plan"], f["state"], text="50k"); ok("a different amount", f["plan"]["log"][0]["car"] == 5000000, f)
    s, f = chat(G(), text="can I buy shoes for 45k?"); ok("before buying", "savings" in f["replies"][0]["text"], f); s, f = chat(G(), text="I got 200 USDT"); ok("asks when it has no rate", "How much is that in NGN" in f["replies"][0]["text"], f)
    s, f = chat(G(), text="new goal"); s, f = chat(f["plan"], f["state"], tap="new:yes"); ok("a new goal clears the plan", f["plan"] is None, f)
    s, f = chat(G(slow=200000, good=400000, price=900000, must=100000, code="USD"), text="help"); ok("examples fit their money", '"I got 800 from' in f["replies"][0]["text"], f)
    s, f = chat(G(), text="delete my account"); ok("delete, without an account", "only in this browser" in f["replies"][0]["text"], f); ok("no account was made", count("people") == 0)
    # -- nonsense from a browser
    s, f = chat(G(), dict(wait=[dict(id="x", amount=1, car=1, at=1), 5, dict(id="aaaaaaaa", amount=1, car="2", at=1)], ask="rm -rf", heard="x", inbox=[1], draft={}), text="how am I doing?"); ok("bad memory is dropped", s == 200 and f["state"]["wait"] == [] and "ask" not in f["state"] and "draft" not in f["state"], f)
    for name, b in dict(noplan=dict(text="hi"), badplan=dict(plan=dict(price=1), text="hi"), notext=dict(plan=G())).items(): ok("refuses " + name, ask("/api/chat", b)[0] == 400)
    for t in ("tap", "text"): ok("odd " + t, chat(G(), **{t: "join:zzz" if t == "tap" else "x" * 5000})[0] == 200)
    ok("other sites are refused", ask("/api/chat", dict(plan=G(), text="hi"), origin="https://evil.test")[0] == 403)
    # -- reminders
    one, two = browser("one"), browser("two")
    for u in ("https://evil.test/x", "http://127.0.0.1:22/", "https://fcm.googleapis.com@evil.test/"): ok("refuses " + u, ask("/api/remind", dict(plan=G(), sub={**one["sub"], "endpoint": u}))[0] == 400)
    s, _, c = ask("/api/remind", dict(plan=d["plan"], state=d["state"], zone="UTC", sub=one["sub"])); me = ask("/api/me", None, c)[1]; ok("turning on makes a nameless account", s == 200 and me["user"]["remind"] and me["user"]["name"] == "" and me["plan"]["what"] == "a car", me)
    noon = datetime.combine(datetime.now(timezone.utc).date() + timedelta(days=1), datetime.min.time(), timezone.utc).timestamp() + 12 * 3600
    ok("too soon", agent.tick(time.time() + 60) == 0); ok("not at night", agent.tick(noon + 15 * 3600) == 0 and not got)
    ok("reminds once", agent.tick(noon) == 1 and len(got) == 1, got); m = one["open"](got[0][2]); ok("the browser can read it", m["title"] == "Tenpiece" and m["body"].startswith("Did you move the ₦"), m)
    ok("signed for the push service", got[0][1]["Authorization"].startswith("vapid t=") and push.public() in got[0][1]["Authorization"] and b"Did you" not in got[0][2]); ok("not again the same day", agent.tick(noon + 3600) == 0)
    s, f = chat(me["plan"], cookie=c, text="how am I doing?"); ok("a waiting reminder survives a chat", "inbox" not in f["state"], f)
    i = ask("/api/inbox", {}, c)[1]["replies"]; ok("it waits in the chat", len(i) == 1 and i[0]["text"] == m["body"] and i[0]["buttons"], i); ok("and shows once", ask("/api/inbox", {}, c)[1]["replies"] == [])
    s, f = chat(me["plan"], cookie=c, tap=i[0]["buttons"][0][0]["d"]); ok("its button works", len(f["plan"]["log"]) == 1, f)
    s, f = chat(me["plan"], cookie=c, text="I got 100k"); saved = {**me["plan"], "log": [dict(t=day(0), amount=10000000, car=3600000)]}; ask("/api/save", dict(plan=saved, seen=me["version"]), c); got.clear(); ok("no reminder for money put aside on the page", agent.tick(noon + 24 * 3600) == 0, got)
    s, f = chat(saved, cookie=c, text="I got 100k"); ok("but two equal payments in a day still get one", f["state"]["wait"][-1]["n"] == 1 and agent.due(agent.WebTalk(f["plan"], dict(wait=f["state"]["wait"][-1:]), "UTC"), noon) is not None, f)
    s, f = chat(saved, cookie=c, text="stop reminders"); ok("stop", s == 200 and agent.tick(noon + 9 * 86400) == 0 and not got, f); s, f = chat(saved, cookie=c, text="start reminders"); ok("and start again", accounts.talk(me["user"]["id"])["muted"] == 0, f)
    ask("/api/remind", dict(plan=saved, zone="UTC", sub=two["sub"]), c); gone.add("/one"); ok("a week of quiet, on both browsers", agent.tick(noon + 9 * 86400) == 1 and {g[0] for g in got} == {"/one", "/two"}, got); ok("a closed browser is forgotten", [b["endpoint"][-3:] for b in accounts.browsers(me["user"]["id"])] == ["two"])
    s, _, c2 = ask("/api/remind", dict(plan=G(), zone="UTC", sub=browser("three")["sub"])); ask("/api/remind", dict(off=two["sub"]["endpoint"]), c2); ok("nobody can turn off someone else's", len(accounts.browsers(me["user"]["id"])) == 1)
    ask("/api/remind", dict(off=two["sub"]["endpoint"]), c); ok("turn off", not ask("/api/me", None, c)[1]["user"]["remind"])
    ask("/api/forget", {}, c); ask("/api/forget", {}, c2); ok("deleting removes everything", [count(t) for t in ("people", "talks", "pushes", "visits")] == [0] * 4)
finally: app.terminate()
print(f"{n[0] - len(bad)} of {n[0]} passed", flush=True); os._exit(bool(bad))
