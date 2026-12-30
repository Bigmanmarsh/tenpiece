"""Checks sign-in and saving against a stand-in for WorkOS on this computer. No real account is touched.
python tests/signin.py          runs the checks
python tests/signin.py serve    opens a practice site on http://localhost:8140 where Google is pretend"""
import base64, hashlib, http.client, json, os, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
ROOT, APP, FAKE = Path(__file__).resolve().parent.parent, 8140, 8141
KEY, CLIENT = "sk_" + "pretend", "client_pretend"
BARE = "bare" in sys.argv   # python tests/signin.py bare: the same checks with no secret key at all
codes, gone, broken, who = {}, [], set(), dict(id="user_ada", first_name="Ada", email="ada@example.test")

class Pretend(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, body=None, where=None):
        b = json.dumps(body or {}).encode(); self.send_response(code)
        if where: self.send_header("Location", where)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}; ok = q["provider"] == "GoogleOAuth" and q["client_id"] == CLIENT and q["response_type"] == "code" and q["code_challenge_method"] == "S256"
        if not ok: return self.out(400)
        code = "c%d" % (len(codes) + 1); codes[code] = q["code_challenge"]; self.out(302, where=q["redirect_uri"] + "?" + urlencode(dict(code=code, state=q["state"])))
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); want = codes.pop(b.get("code"), None)
        proof = base64.urlsafe_b64encode(hashlib.sha256(b.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
        self.out(200, dict(user=who)) if b.get("client_secret") == (None if BARE else KEY) and ("Authorization" in self.headers) != BARE and b["grant_type"] == "authorization_code" and want == proof else self.out(400, dict(error="invalid_grant"))
    def do_DELETE(self):
        if broken or self.headers["Authorization"] != "Bearer " + KEY: return self.out(500)
        gone.append(self.path); self.out(200)

def ask(method, path, cookies=None, body=None, origin="http://localhost:%d" % APP, host=None):
    c = http.client.HTTPConnection("127.0.0.1", APP, timeout=20); h = {"Host": host or "localhost:%d" % APP}
    if cookies: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    if method == "POST": h["Content-Type"] = "application/json"
    if method == "POST" and origin: h["Origin"] = origin
    c.request(method, path, None if body is None else json.dumps(body), h); r = c.getresponse(); raw = r.read()
    for v in r.headers.get_all("Set-Cookie") or []:
        if cookies is not None: k, val = v.split(";")[0].split("=", 1); cookies.update({k: val}) if val else cookies.pop(k, None)
    return r.status, r.headers, (json.loads(raw) if "json" in (r.headers.get("Content-Type") or "") else raw)

def enter(jar):
    where = ask("GET", "/auth/google", jar)[1]["Location"]; u = urlsplit(where); c = http.client.HTTPConnection(u.netloc); c.request("GET", u.path + "?" + u.query); back = c.getresponse().headers["Location"]
    return urlsplit(back).path + "?" + urlsplit(back).query

def checks(folder):
    n = [0]
    def ok(what, good): n[0] += 1; print(("ok    " if good else "FAIL  ") + what); bad.append(what) if not good else None
    bad, plan, a, b = [], dict(what="a car", price=100, have=0, slow=10, good=20, must=5, keep=None, code="NGN", by="2027-12-31", log=[], pic=dict(src="x" * 300000)), {}, {}
    ok("signed out: no person, no plan", {k: v for k, v in ask("GET", "/api/me")[2].items() if k not in ("push", "wallets", "voice", "ai")} == dict(ready=True, erases=not BARE, user=None, plan=None, version=0, telegram=False))
    ok("saving needs a sign-in", ask("POST", "/api/save", {}, dict(plan=plan, seen=0))[0] == 401)
    back = enter(a); ok("a stolen return link does nothing in another browser", "failed" in ask("GET", back, {})[1]["Location"])
    ok("a changed secret is refused", "failed" in ask("GET", back + "x", dict(a))[1]["Location"])
    s, h, _ = ask("GET", back, a); ck = [c for c in h.get_all("Set-Cookie") if c.startswith("visit")][0]
    ok("signing in works", s == 303 and h["Location"] == "/" and "HttpOnly" in ck and "SameSite=Lax" in ck); ok("the return link works once", "visit" not in (lambda j: (ask("GET", back, j), j)[1])({}))
    ok("greets by first name", ask("GET", "/api/me", a)[2]["user"] == dict(id="user_ada", name="Ada", google=True, chat=False, remind=False))
    ok("plan with a photo is saved", ask("POST", "/api/save", a, dict(plan=plan, seen=0))[2] == dict(version=1))
    ask("GET", enter(b), b); ok("a second device sees the same plan", ask("GET", "/api/me", b)[2]["plan"] == plan)
    ask("POST", "/api/save", b, dict(plan=dict(plan, price=200), seen=1)); s, _, d = ask("POST", "/api/save", a, dict(plan=dict(plan, price=300), seen=1)); ok("an older device cannot overwrite a newer plan", s == 409 and d["plan"]["price"] == 200 and d["version"] == 2)
    ok("another website cannot save", ask("POST", "/api/save", a, dict(plan=plan, seen=2), origin="http://evil.test")[0] == 403 and ask("POST", "/api/save", a, dict(plan=plan, seen=2), origin=None)[0] == 403)
    ok("junk is refused", all(ask("POST", "/api/save", a, x)[0] == 400 for x in ([], dict(plan=5, seen=2), dict(plan=dict(price=1), seen=2), dict(plan=plan), dict(plan=plan, seen="z"))))
    ok("a made-up visit is nobody", ask("GET", "/api/me", dict(visit="abc"))[2]["user"] is None)
    try: big = ask("POST", "/api/save", a, dict(plan=dict(plan, pic="x" * 4100000), seen=2))[0]
    except OSError: big = 413  # the server may hang up before the whole thing arrives
    ok("a huge plan is refused", big == 413)
    old = dict(who); who.update(id="user_bo", first_name=None); c = {}; ask("GET", enter(c), c); ok("another person gets their own empty account", ask("GET", "/api/me", c)[2]["plan"] is None and ask("GET", "/api/me", c)[2]["user"]["name"] == ""); who.update(old)
    raw = b"".join(p.read_bytes() for p in Path(folder).glob("plans.db*")); ok("no email and no usable sign-in token in the database", b"ada@" not in raw and a["visit"].encode() not in raw)
    out = dict(a); ask("POST", "/auth/signout", a, {}); ok("signing out ends that visit only", ask("GET", "/api/me", out)[2]["user"] is None and ask("GET", "/api/me", b)[2]["user"])
    if not BARE: broken.add(1); s = ask("POST", "/api/forget", b, {})[0]; ok("a failed delete removes nothing", s == 502 and ask("GET", "/api/me", b)[2]["plan"]); broken.clear()
    keep = dict(b); ask("POST", "/api/forget", b, {}); ok("deleting removes the person here" + ("" if BARE else " and at WorkOS"), ask("GET", "/api/me", keep)[2]["user"] is None and gone == ([] if BARE else ["/user_management/users/user_ada"]))
    ok("saying no to Google is handled", "cancelled" in (lambda j: ask("GET", "/auth/callback?error=access_denied&state=" + parse_qs(urlsplit(ask("GET", "/auth/google", j)[1]["Location"]).query)["state"][0], j))({})[1]["Location"])
    ok("the other spelling of this address is sent to the right one", ask("GET", "/auth/google", host="127.0.0.1:%d" % APP)[1]["Location"] == "http://localhost:%d/auth/google" % APP)
    ok("keys and database cannot be downloaded", all(ask("GET", p)[0] == 404 for p in ("/.env", "/../.env", "/%2e%2e/.env", "/data/plans.db", "/../server.py")))
    print(f"{n[0] - len(bad)} of {n[0]} passed"); return not bad

if __name__ == "__main__":
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", FAKE), Pretend).serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        app = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=dict(os.environ, PORT=str(APP), DATA=folder, SITE="http://localhost:%d" % APP, WORKOS_BASE="http://127.0.0.1:%d" % FAKE, WORKOS_API_KEY="" if BARE else KEY, WORKOS_CLIENT_ID=CLIENT, TELEGRAM_URL="", TELEGRAM_BOT_TOKEN=""))
        try:
            for _ in range(50):
                try: ask("GET", "/api/me"); break
                except OSError: time.sleep(.1)
            if "serve" in sys.argv: app.wait()
            else: sys.exit(0 if checks(folder) else 1)
        finally: app.terminate(); app.wait()
