"""Watching wallets, against pretend networks on this computer. python tests/wallets.py"""
import http.client, json, os, subprocess, sys, tempfile, threading, time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT, APP, FAKE = Path(__file__).resolve().parent.parent, 8180, 8181
SITE, DATA = f"http://localhost:{APP}", Path(tempfile.mkdtemp()); bad, n = [], [0]
os.environ.update(DATA=str(DATA), SITE=SITE, PORT=str(APP), RATES="off", WALLET_TEST=f"http://127.0.0.1:{FAKE}", PUSH_TEST=f"http://127.0.0.1:{FAKE}/push", TELEGRAM_BOT_TOKEN="", WORKOS_API_KEY="", WORKOS_CLIENT_ID=""); sys.path.insert(0, str(ROOT / "engine"))
def table(**extra): (DATA / "rates.json").write_text(json.dumps(dict(at=time.time(), day=date.today().isoformat(), main={**dict(USD=1, NGN=1400, USDT=1, USDC=1, ETH=1 / 2000, SOL=1 / 100, BTC=1 / 50000, TRX=4, BNB=1 / 500, POL=10), **extra})))
table(); import accounts, agent, push, wallets
def ok(what, good, seen=""): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", str(seen)[:500]))
head, logs, have, down, pushed, tx = {k: 10000 for k in wallets.EVM}, {k: [] for k in wallets.EVM}, {}, set(), [], [0]; sol, tron, btc = {}, {}, {}
class Net(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, x, code=200): b = json.dumps(x).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        k, a = self.path.split("/")[1], self.path.split("?")[0]
        if k in down: return self.out({}, 404)
        if k in ("btc", "btc2"): v = btc.get(a.split("/")[-1], (0, 0)); return self.out(dict(chain_stats=dict(funded_txo_sum=v[0], spent_txo_sum=v[1])))
        t = tron.setdefault(a.split("/")[4], dict(trx=0, list=[]))
        if a.endswith("trc20"): since = int(self.path.split("min_timestamp=")[1]); return self.out(dict(data=[x for x in t["list"] if x["block_timestamp"] >= since]))
        self.out(dict(data=[dict(balance=t["trx"])]))
    def do_POST(self):
        raw, k = self.rfile.read(int(self.headers["Content-Length"])), self.path.strip("/").split("/")[0]
        if k == "push": pushed.append(raw); return self.out({}, 201)
        if k in down: return self.out({}, 404)
        self.out([dict(id=q["id"], result=self.one(k, q["method"], q["params"])) for q in json.loads(raw)])
    def one(self, k, m, p):
        if m == "eth_blockNumber": return hex(head[k])
        if m == "eth_getBalance": return hex(have.get((k, p[0].lower(), "coin"), 0))
        if m == "eth_call": return hex(have.get((k, "0x" + p[0]["data"][-40:], p[0]["to"].lower()), 0))
        if m == "eth_getBlockByNumber": return dict(timestamp=hex(int(time.time()) - 7200))
        if m == "getBalance": return dict(value=sol.get((p[0], "SOL"), 0))
        if m == "getTokenAccountsByOwner": v = sol.get((p[0], wallets.MINTS[p[1]["mint"]])); return dict(value=[] if v is None else [dict(account=dict(data=dict(parsed=dict(info=dict(tokenAmount=dict(amount=str(v)))))))])
        f = p[0]; ts = f["topics"]; return [l for l in logs[k] if int(f["fromBlock"], 16) <= int(l["blockNumber"], 16) <= int(f["toBlock"], 16) and (len(ts) < 3 or l["topics"][2] in ts[2]) and (not ts[1] or l["topics"][1] in ts[1])]
threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", FAKE), Net).serve_forever, daemon=True).start()
def pay(k, to, amount, coin="USDC", frm="0x" + "9" * 40, contract=None, same=False, log=True):
    """Moves money on a pretend network and mines some blocks on top."""
    c, d = next((a, t[1]) for a, t in wallets.EVM[k]["tokens"].items() if t[0] == coin); v = round(amount * 10 ** d); tx[0] += not same; head[k] += 1
    if log: logs[k].append(dict(address=contract or c, blockNumber=hex(head[k]), transactionHash=f"0x{tx[0]:064x}", logIndex=hex(len(logs[k])), data=hex(v), topics=[wallets.MOVED, wallets.pad(frm), wallets.pad(to)]))
    if not contract: have[k, to.lower(), c] = have.get((k, to.lower(), c), 0) + v; have[k, frm.lower(), c] = max(0, have.get((k, frm.lower(), c), 0) - v)
    head[k] += 50
def ask(path, body=None, cookie="", origin=SITE):
    c = http.client.HTTPConnection("127.0.0.1", APP, timeout=20); c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, {"Origin": origin, "Cookie": cookie, "Host": f"localhost:{APP}"}); r = c.getresponse(); b = r.read(); return r.status, json.loads(b or b"{}"), (r.getheader("Set-Cookie") or "").split(";")[0]
A, B, T, S, C = wallets.mixed("0x" + "a1" * 20), wallets.mixed("0x" + "b2" * 20), "TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax", "vines1vzrYbzLMRdu58ou5XTby4qAqVRLmqo36NKPTg", "1BoatSLRHtKNngkdXEeobR76b53LETtpyT"
G = dict(what="a car", price=450000000, by=date.fromordinal(date.today().toordinal() + 365).isoformat(), have=60000000, log=[], keep=None, slow=40000000, good=160000000, must=35000000, code="NGN", pic=None)
app = subprocess.Popen([sys.executable, str(ROOT / "server.py")], stdout=subprocess.DEVNULL)
try:
    for _ in range(80):
        try: ask("/api/me"); break
        except OSError: time.sleep(.1)
    # -- adding
    have["base", A.lower(), list(wallets.EVM["base"]["tokens"])[0]] = 500 * 10 ** 6; have["eth", A.lower(), "coin"] = 10 ** 18
    phrase = "apple banana cherry grape lemon mango melon olive peach plum pear berry"
    for name, x in dict(phrase=phrase, key="ab" * 32, typo=A[:-1] + ("c" if A[-1] != "c" else "d"), nonsense="hello").items(): s, d, c = ask("/api/wallet", dict(add=x, plan=G)); ok("refuses a " + name, s == 400 and len(d["error"]) > 40 and not c, d)
    with accounts.db() as c: ok("and keeps nothing", c.execute("select count(*) from people").fetchone()[0] == 0 and b"banana" not in (DATA / "plans.db").read_bytes())
    ok("other sites are refused", ask("/api/wallet", dict(add=A, plan=G), origin="https://evil.test")[0] == 403)
    s, _, K = ask("/api/wallet", dict(add=A, name="Main", plan=G, zone="Africa/Lagos")); me = ask("/api/me", None, K)[1]; who = me["user"]["id"]; ok("adding makes a nameless account", s == 200 and me["wallets"][0]["name"] == "Main" and "Base" in me["wallets"][0]["on"], me)
    ok("not the same one twice", "already" in ask("/api/wallet", dict(add=A.lower(), plan=G), K)[1]["error"])
    for x in (B, T, S, C): ask("/api/wallet", dict(add=x, plan=G), K)
    for _ in range(50):
        if all(w["marks"].get("have") for w in wallets.rows()): break
        time.sleep(.2)
    accounts.add_browser(who, dict(endpoint=os.environ["PUSH_TEST"], keys=dict(p256dh=push.public(), auth="A" * 22)))
    def new(): agent.notice(); return ask("/api/inbox", {}, K)[1]["replies"]
    ok("money already there is not new", new() == [])
    def kinds():
        with accounts.db() as c: return [(k, round(a, 4)) for k, a in c.execute("select kind,amount from moves where person=? order by rowid", (who,))]
    # -- money landing
    pay("base", A, 200); r = new(); ok("a payment is noticed", len(r) == 1 and r[0]["text"].startswith("200 USDC landed in Main on Base. That's about ₦280,000.\n\nHere is the split:"), r); ok("with a notification", len(pushed) == 1); ok("told once", new() == [] and len(pushed) == 1)
    mine = lambda: ask("/api/me", None, K)[1]["plan"]   # the page takes the newest plan first, as it does here
    tap = lambda label: next(b["d"] for row in r[0]["buttons"] for b in row if label in b["t"])
    s, d, _ = ask("/api/chat", dict(plan=mine(), zone="Africa/Lagos", tap=tap("I've moved")), K); x = d["plan"]["log"][0]; ok("the button counts it, with the wallet's name", x["amount"] == 28000000 and x["car"] > 0 and x["via"] == "Main" and x["paid"] == dict(code="USDC", amount=200), x)
    s, d, _ = ask("/api/chat", dict(plan=d["plan"], zone="Africa/Lagos", text="how much have I made this year?"), K); ok("made this year", "₦280,000" in d["replies"][0]["text"] and "through your wallets" in d["replies"][0]["text"], d["replies"])
    pay("arb", A, 50, "USDT"); r = new(); s, d, _ = ask("/api/chat", dict(plan=mine(), zone="UTC", tap=tap("isn't new")), K); ok("the records say so too", kinds()[-1] == ("other", 50), kinds()); ok("not new money", len(d["plan"]["log"]) == 1 and "won't count" in d["replies"][0]["text"], d)
    pay("bnb", B, 40, "USDT"); r = new(); ok("BNB Chain, with its longer numbers", r and r[0]["text"].startswith("40 USDT landed in Wallet 2 on BNB Chain"), r); s, d, _ = ask("/api/chat", dict(plan=mine(), zone="UTC", tap=tap("Not this time")), K); ok("not saved, but still made", d["plan"]["log"][-1]["car"] == 0 and d["plan"]["log"][-1]["amount"] == 5600000, d)
    pay("eth", A, 30); pay("op", B, 70); r = new(); ok("two at once, two messages", sorted(x["text"].split()[0] for x in r) == ["30", "70"], r)
    # -- things that are not income
    pay("base", A, 9999, contract="0x" + "6" * 40); ok("a fake coin with the same name", new() == []); pay("base", A, .3); ok("dust", new() == []); pay("base", B, 100, frm=A); ok("between their own wallets", new() == [] and sorted(kinds()[-2:]) == [("own", -100), ("own", 100)], kinds())
    pay("poly", A, 100, "USDT"); new(); pay("poly", "0x" + "7" * 40, 100, "USDT", frm=A); pay("poly", A, 99.8, "USDC", same=True); ok("swapping one coin for another", new() == [] and [k for k, _ in kinds()[-2:]] == ["swap", "swap"], kinds()[-3:])
    pay("base", "0x" + "7" * 40, 50, frm=A); ok("spending goes in the records", new() == [] and kinds()[-1] == ("out", -50), kinds()[-2:])
    # -- the networks' own coins
    have["eth", A.lower(), "coin"] += 10 ** 17; head["eth"] += 9; r = new(); ok("ETH", len(r) == 1 and r[0]["text"].startswith("0.1 ETH landed in Main on Ethereum. That's about ₦280,000"), r)
    have["eth", A.lower(), "coin"] -= 5 * 10 ** 17; have["eth", B.lower(), "coin"] = 499 * 10 ** 15; ok("ETH between their own wallets, minus the fee", new() == [] and sorted(kinds()[-3:]) == [("out", -.001), ("own", -.499), ("own", .499)], kinds()[-3:]); have["base", A.lower(), "coin"] = 10 ** 17; new(); have["base", A.lower(), "coin"] -= 5 * 10 ** 16; pay("base", A, 99.5); ok("ETH turned into USDC is not income", new() == [] and [k for k, _ in kinds()[-2:]] == ["swap", "swap"], kinds()[-3:])
    sol[S, "SOL"] = 2 * 10 ** 9; r = new(); ok("SOL", len(r) == 1 and r[0]["text"].startswith("2 SOL landed"), r); sol[S, "USDC"] = 120 * 10 ** 6; r = new(); ok("USDC on Solana", len(r) == 1 and r[0]["text"].startswith("120 USDC landed in Wallet 4 on Solana"), r)
    sol[S, "SOL"] -= 10 ** 9; sol[S, "USDC"] += 0; new(); btc[C] = (300000, 0); r = new(); ok("Bitcoin", len(r) == 1 and r[0]["text"].startswith("0.003 BTC landed"), r); btc[C] = (500000, 250000); ok("change coming back is not income", new() == [])
    item = lambda t, v, to=T, frm="TX", i="a": dict(type=t, value=str(v), to=to, transaction_id=i, block_timestamp=int(time.time() * 1000) + 5, token_info=dict(address="TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"), **{"from": frm})
    tron[T]["list"].append(item("Approval", 2 * 10 ** 8, i="p")); ok("a permission on Tron", new() == []); time.sleep(.02); tron[T]["list"].append(item("Transfer", 25 * 10 ** 6)); r = new(); ok("USDT on Tron", len(r) == 1 and r[0]["text"].startswith("25 USDT landed in Wallet 3 on Tron"), r)
    # -- when things go wrong
    down.add("base"); pay("base", A, 60); pay("op", A, 61); r = new(); ok("one network down, the rest still work", [x["text"].split()[0] for x in r] == ["61"], r); down.clear(); r = new(); ok("and it catches up", [x["text"].split()[0] for x in r] == ["60"], r)
    pay("eth", A, 80); head["eth"] += 30000; logs["eth"].clear(); r = new(); ok("switched off for too long: the balance still tells", len(r) == 1 and r[0]["text"].startswith("80 USDC landed"), r); ok("once", new() == [])
    table(NGN=0); pay("base", A, 90); ok("no rate: it waits", new() == []); table(); r = new(); ok("and tells later", len(r) == 1 and r[0]["text"].startswith("90 USDC"), r)
    s, _, K2 = ask("/api/wallet", dict(add=A, plan={**G, "have": G["price"]})); time.sleep(1.5); pay("base", A, 33); agent.notice(); one, two = [ask("/api/inbox", {}, k)[1]["replies"] for k in (K, K2)]; ok("two people, one wallet: both hear", len(one) == len(two) == 1, (one, two))
    p2 = ask("/api/me", None, K2)[1]["plan"]; ok("goal reached: it still counts as made", "already have all" in two[0]["text"] and p2["log"][0]["amount"] == 4620000 and p2["log"][0]["car"] == 0, (two, p2["log"]))
    ask("/api/wallet", dict(remove=A), K2); pay("base", A, 34); agent.notice(); ok("removed: no more messages", ask("/api/inbox", {}, K2)[1]["replies"] == [] and ask("/api/me", None, K2)[1]["wallets"] == [])
    b = ask("/api/records", None, K)[1]; w = b["weeks"][-1]; m = b["moves"]; ok("the week adds up", abs(w["came"] - sum(x["worth"] for x in m if x["kind"] == "in")) < 50 and abs(w["went"] - sum(x["worth"] for x in m if x["kind"] == "out")) < 50 and w["left"] is not None and b["total"] > 0, w); ok("every payment has a date, a place and a value", all(len(x["at"]) >= 16 and x["net"] and x["name"] and x["worth"] is not None for x in m) and len(m) > 20, m[:2])
    s, d, _ = ask("/api/chat", dict(plan=G, zone="UTC", text="how much entered my wallets this week and how much is left?"), K); ok("the chat knows too", "came in" in d["replies"][0]["text"] and "is there now" in d["replies"][0]["text"], d["replies"]); ok("nobody else can read them", ask("/api/records")[1]["moves"] == [])
    for i in range(6): last = ask("/api/wallet", dict(add="0x" + f"{i + 1}" * 40, plan=G), K)
    ok("ten at most", last[0] == 400 and "up to 10" in last[1]["error"], last); ask("/api/forget", {}, K); ask("/api/forget", {}, K2)
    with accounts.db() as c: ok("deleting removes everything", [c.execute("select count(*) from " + t).fetchone()[0] for t in ("people", "wallets", "moves", "days", "talks")] == [0] * 5)
finally: app.terminate()
print(f"{n[0] - len(bad)} of {n[0]} passed", flush=True); os._exit(bool(bad))
