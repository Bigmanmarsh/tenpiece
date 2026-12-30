"""Hostile and clumsy visitors against a real server: broken requests, wrong types, crowds and races.   python tests/attack.py"""
import collections, http.client, json, os, random, re, socket, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "engine")); folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); PORT = 8171; SITE = f"http://localhost:{PORT}"
env = {**os.environ, "DATA": folder.name, "PORT": str(PORT), "SITE": SITE, "RATES": "off", "SPRITES": "off", "TELEGRAM_BOT_TOKEN": "", "ROAD_WITH": "", "ROAD_WITHOUT": "", "ROAD_KEY": "", "WORKOS_API_KEY": "", "WALLET_TEST": "http://127.0.0.1:9", "PYTHONUTF8": "1"}; os.environ.update(DATA=folder.name)
import accounts
log = open(Path(folder.name) / "log.txt", "w+", encoding="utf-8"); app = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env, stdout=log, stderr=log, cwd=ROOT)
n = [0, 0]
def ok(what, good, saw=""): n[0] += 1; n[1] += bool(good); print(("ok    " if good else "FAIL  ") + what + ("" if good else f" | saw: {str(saw)[:600]}"), flush=True)
def ask(path, body=None, cookie="", method=None, origin=SITE, **more):
    """(code, body). Code 0 means the server hung up without an answer."""
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); raw = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
    try: c.request(method or ("GET" if raw is None else "POST"), path, raw, {"Origin": origin, "Cookie": cookie, "Content-Type": "application/json", **more}); r = c.getresponse(); return r.status, r.read()
    except (OSError, http.client.HTTPException) as e: return 0, repr(e).encode()
    finally: c.close()
T = date.today(); ahead = lambda d: (T + timedelta(days=d)).isoformat(); r = random.Random(4)
G = dict(what="a car", price=450000000, by=ahead(500), have=60000000, log=[dict(t=ahead(-3), amount=10**7, car=10**6)], keep=None, slow=40000000, good=120000000, must=25000000, code="NGN", pic=None, next=[dict(what="a laptop", price=60000000, by=ahead(200), have=0)], lives=[dict(id="0123abcd", what="a phone", cost=100, side="with", t=ahead(-3), n=0, have=5, keep=.3)])
PLAN = dict(slow=4e7, good=12e7, must=25e6, price=45e7, saved=6e7, by=ahead(500), today=T.isoformat(), keep=None, extra=0, landed=10**7, past=0, next=[dict(price=6e7, have=0, by=ahead(200))])
try:
    for _ in range(80):
        if ask("/api/health")[0] == 200: break
        time.sleep(.25)
    posts = {"/api/plan": PLAN, "/api/notes": dict(plan=G, zone="UTC", wait=[]), "/api/call": dict(plan=G, zone="UTC", id="0123abcd"), "/api/open": dict(text="I want a car", zone="UTC"), "/api/chat": dict(plan=G, state={}, zone="UTC", text="I got 200k"), "/api/speak": dict(text="hi"), "/api/save": dict(plan=G, seen=0), "/api/remind": dict(plan=G, sub=dict(endpoint="https://fcm.googleapis.com/x", keys=dict(p256dh="a", auth="b"))), "/api/wallet": dict(plan=G, add="0x1", name="x"), "/api/telegram": dict(plan=G), "/auth/chat": dict(code="x"), "/api/inbox": {}, "/api/live": {}, "/telegram": {}}
    ok("each door answers a normal visitor", all(ask(p, b)[0] for p, b in posts.items()), [(p, ask(p, b)[0]) for p, b in posts.items() if not ask(p, b)[0]])
    # -- things that are not what they should be
    junk = [b"", b"{", b"null", b"[]", b"1", b'"x"', b"\xff\xfe\x00", b"[" * 3000, b'{"plan":' * 900, b'{"plan": NaN}', b'{"a":1e999}']; out = [(p, j[:20], c) for p in posts for j in junk for c in [ask(p, j)[0]] if c in (0, 500)]; ok("broken text gets a polite no", not out, out[:6])
    odd = [None, True, -1, 0, 1e308, -1e308, 10**40, "", "x", "9" * 400, [], [[]], {}, {"a": 1}, "\u0000", "2026-02-30", float("nan"), float("inf"), "<script>"]
    def spoil(v):
        """One value somewhere inside, swapped for something odd."""
        v = json.loads(json.dumps(v)); at = v
        while True:
            keys = list(at) if isinstance(at, dict) else range(len(at)); k = r.choice(keys)
            if isinstance(at[k], (dict, list)) and len(at[k]) and r.random() < .75: at = at[k]; continue
            at[k] = r.choice(odd); return v
    end, tried, out = time.time() + 22, 0, {}
    jobs = [(p, spoil(b)) for p in ("/api/plan", "/api/notes", "/api/call", "/api/chat", "/api/open", "/api/remind", "/api/wallet") for b in [posts[p]] for _ in range(130)]; r.shuffle(jobs)
    def go(j): return None if time.time() > end else (j, *ask(*j))
    with ThreadPoolExecutor(6) as x:
        for g in x.map(go, jobs):
            if g: tried += 1; (g[1] in (0, 500)) and out.setdefault((g[0][0], g[1]), json.dumps(g[0][1])[:260])
    ok(f"{tried} spoiled requests, none broke anything", tried > 200 and not out, out)
    ok("no answer holds a number that isn't one", b"NaN" not in ask("/api/plan", dict(PLAN, price=1))[1])
    # -- where they should not be
    for p in ("/../server.py", "/..%2f.env", "/%2e%2e/.env", "/.env", "/engine/agent.py", "/data/plans.db", "//etc/passwd", "/web/../../.env", "/..\\.env"): c, b = ask(p); ok(f"{p} stays private", c in (400, 404, 301) or b"SITE" not in b and b"import" not in b[:200], (c, b[:80]))
    ok("folders are not listed", b"Directory listing" not in b"".join(ask(p)[1] for p in ("/fonts/", "/img/", "/.")), "listed")
    for p in ("/api/save", "/api/chat", "/api/wallet", "/api/remind", "/api/forget", "/auth/signout"): ok(f"{p} refuses another website", ask(p, posts.get(p, {}), origin="https://bad.example")[0] in (403, 413))
    ok("too big is refused kindly", ask("/api/plan", b"x" * 2_000_000)[0] == 413); ok("a made-up method is refused", ask("/", method="DELETE")[0] == 501)
    for h in ("-5", "abc", "99999999999999999999"):
        s = socket.create_connection(("127.0.0.1", PORT), 5); s.sendall(f"POST /api/plan HTTP/1.1\r\nHost: x\r\nContent-Length: {h}\r\n\r\n".encode()); s.shutdown(1); s.settimeout(8)
        try: got = s.recv(200)
        except OSError as e: got = repr(e).encode()
        s.close(); ok(f"a length of {h[:6]} is refused", b"413" in got or b"400" in got, got)
    # -- crowds and races, on a saved account
    with accounts.db() as c, c: who = accounts.new_guest(c, "Test", G)
    me = "visit=" + accounts.visit_for(who)
    with ThreadPoolExecutor(12) as x: codes = [c for c, _ in x.map(lambda i: ask("/api/save", dict(plan=dict(G, have=i), seen=0), me), range(12))]
    ok("twelve devices save at once: one wins, eleven are told", codes.count(200) == 1 and codes.count(409) == 11, codes)
    def pay(i): return ask("/api/chat", dict(plan=G, state={}, zone="UTC", text=f"I got {i + 1}00k"), me)
    with ThreadPoolExecutor(6) as x: got = list(x.map(pay, range(6)))
    w = accounts.talk(who)["state"]["wait"]; ok("six messages at once all get an answer and all are remembered", all(c == 200 for c, _ in got) and len({y["id"] for y in w}) == 6, ([c for c, _ in got], len(w)))
    idle = [socket.create_connection(("127.0.0.1", PORT), 5) for _ in range(60)]; [s.sendall(b"POST /api/plan HTTP/1.1\r\nContent-Le") for s in idle]; t = time.time(); c = ask("/api/health")[0]; ok("sixty stalled visitors don't block the next one", c == 200 and time.time() - t < 5, time.time() - t); [s.close() for s in idle]
    t = time.time()
    with ThreadPoolExecutor(20) as x: codes = [c for c, _ in x.map(lambda i: ask("/api/plan", dict(PLAN, price=45e7 + i)) if i % 3 else ask("/"), range(60))]
    ok(f"sixty visits, twenty at a time, all answered in {time.time() - t:.0f} s", codes.count(200) == 60, codes); ok("and it is still up", app.poll() is None and ask("/api/health")[0] == 200)
    log.flush(); log.seek(0); told = log.read(); ok("nothing went wrong behind the scenes", "Traceback" not in told and "a request failed" not in told, told[-300:] + str(collections.Counter(re.findall(r"^[A-Za-z][\w.]*(?:Error|Exception|Told|Bad|Down)\b.*", told, re.M)).most_common(8)))
finally: app.terminate()
print(f"{n[1]} of {n[0]} passed", flush=True); os._exit(n[0] != n[1])
