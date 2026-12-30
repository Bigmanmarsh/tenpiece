"""Weekly book-keeping over made-up months. python tests/records.py"""
import json, os, sys, tempfile, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
D = Path(tempfile.mkdtemp()); os.environ.update(DATA=str(D), RATES="off"); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
(D / "rates.json").write_text(json.dumps(dict(at=time.time(), day=date.today().isoformat(), main=dict(USD=1, NGN=1400, USDT=1, USDC=1, ETH=1 / 2000))))
import accounts, records as R
bad, n = [], [0]
def ok(what, good, seen=""): n[0] += 1; good or (bad.append(what), print("FAIL ", what, "| saw:", str(seen)[:400]))
LAGOS = timezone(timedelta(hours=1)); mon = datetime.now(LAGOS).date(); mon -= timedelta(days=mon.weekday()); at = lambda back, day, h=12, m=0: datetime.combine(mon - timedelta(weeks=back) + timedelta(days=day), datetime.min.time(), LAGOS).timestamp() + h * 3600 + m * 60
with accounts.db() as c, c:
    w = accounts.new_guest(c); other = accounts.new_guest(c)
    for a, name in (("A", "Main"), ("B", "Work")): c.execute("insert into wallets values(?,?,'evm',?,?)", (w, a, name, json.dumps(dict(since=at(3, 2), have={"base:0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": 150 * 10 ** 6, "base:ETH": 10 ** 17} if a == "A" else {"base:ETH": 0}))))
    rows = [("A", "USDC", 100, at(3, 2), "in", 100), ("B", "USDT", 50, at(3, 6, 23, 59), "in", 50), ("B", "USDT", 70, at(2, 0, 0, 1), "in", 70), ("A", "USDC", -30, at(2, 3), "out", 30), ("A", "USDC", 500, at(2, 3), "own", 500), ("A", "USDC", 900, at(2, 4), "other", 900), ("A", "USDC", .2, at(2, 4), "tiny", .2), ("A", "ETH", .5, at(0, 0, 0, 5), "in", 1000)]
    for i, (a, coin, amount, t, kind, usd) in enumerate(rows): c.execute("insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values(?,?,?,?,?,'base',?,?,?,?,1)", (f"base:0x{i}:0:in", w, a, coin, amount, t, t, kind, usd))
    c.execute("insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values('base:0x99:0:in',?,'A','USDC',5000,'base',?,?,'in',5000,1)", (other, at(0, 0), at(0, 0)))
    for a, back, d, usd in (("A", 3, 3, 90), ("A", 3, 6, 100), ("B", 3, 6, 50), ("A", 2, 6, 70)): c.execute("insert into days(person,wallet,day,usd) values(?,?,?,?)", (w, a, (mon - timedelta(weeks=back) + timedelta(days=d)).isoformat(), usd))
accounts.keep_talk(w, "Africa/Lagos", {}); b = R.book(w, "NGN"); W = b["weeks"]; N = lambda usd: usd * 140000
ok("four weeks, Monday to Sunday", len(W) == 4 and all(date.fromisoformat(x["start"]).weekday() == 0 for x in W), W); ok("Sunday 23:59 is that week, Monday 00:01 the next, in their time", [x["came"] for x in W[:2]] == [N(150), N(70)], W)
ok("own moves, swaps, spam and not-new are not income", b["stats"]["came"] == N(1220) and b["stats"]["payments"] == 4, b["stats"]); ok("went out", [x["went"] for x in W] == [0, N(30), 0, 0], W); ok("left at the end of each week, carried forward, and today's is what is there now", [x["left"] for x in W] == [N(150), N(120), N(120), N(350)], W)
ok("an empty week stays in", W[2]["came"] == 0 and W[2]["payments"] == 0); ok("average", b["stats"]["average"] == N(305)); ok("biggest and best", b["stats"]["best"]["worth"] == N(1000) and b["stats"]["top"]["name"] == "Main" and b["stats"]["coin"]["name"] == "ETH", b["stats"])
ok("what is there now", b["total"] == N(350) and [x["coin"] for x in b["wallets"][0]["coins"]] == ["ETH", "USDC"], b["wallets"]); ok("newest first, spam hidden, nobody else's", len(b["moves"]) == 7 and b["moves"][0]["coin"] == "ETH" and b["moves"][0]["see"] == "https://basescan.org/tx/0x7", b["moves"][:2])
R.snap(w); R.snap(w); ok("one note a day, updated", R.book(w, "NGN")["weeks"][-1]["left"] == N(350), R.book(w, "NGN")["weeks"][-1]); ok("in dollars too", R.book(w, "USD")["stats"]["came"] == 122000)
with accounts.db() as c, c: c.execute("insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values('x',?,'A','USDC',9,'base',?,?,'in',null,1)", (w, time.time(), time.time())); c.execute("insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values('y',?,'A','USDC',.1,'base',?,?,'in',null,1)", (w, time.time(), time.time()))
R.fill()
with accounts.db() as c: ok("prices are filled in later", c.execute("select usd,kind from moves where id in('x','y') order by id").fetchall() == [(9, "in"), (.1, "tiny")])
with accounts.db() as c, c: c.execute("update moves set fx=1000, code='NGN' where coin='ETH'")
ok("an old payment keeps its own day's rate", R.book(w, "NGN")["moves"][-1]["worth"] and [m["worth"] for m in R.book(w, "NGN")["moves"] if m["coin"] == "ETH"] == [1000 * 100000] and [m["worth"] for m in R.book(w, "USD")["moves"] if m["coin"] == "ETH"] == [100000])
with accounts.db() as c, c: c.execute("update moves set fx=null where coin='ETH'")
R.not_new(w, "x"); ok("not new money", R.book(w, "NGN")["stats"]["came"] == N(1220)); import wallets; wallets.remove(w, "A")
with accounts.db() as c: ok("removing a wallet removes its records", c.execute("select count(*) from moves where person=? and wallet='A'", (w,)).fetchone()[0] + c.execute("select count(*) from days where person=? and wallet='A'", (w,)).fetchone()[0] == 0)
t = time.time()
with accounts.db() as c, c: [c.execute("insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values(?,?,'B','USDT',5,'base',?,?,'in',5,1)", (f"z{i}", w, time.time() - i * 9000, 1)) for i in range(3000)]
R.book(w, "NGN"); ok("quick with thousands of payments", time.time() - t < 2, time.time() - t); print(f"{n[0] - len(bad)} of {n[0]} passed"); sys.exit(bool(bad))
