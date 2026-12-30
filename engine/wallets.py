"""Watches public wallet addresses and notices money arriving. Free public servers, no key, nothing to connect.
It only ever reads. An address can receive money and be looked at; it can't be used to spend."""
import hashlib, json, os, re, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import accounts, rates
class Bad(ValueError): pass   # worth telling the person
MOST, SMALLEST = 10, 1        # wallets each; payments under about a dollar are usually spam

# ---- Which kind of address is it, and was it copied properly? Every kind but Solana's carries its own check.
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def un58(s):
    n = 0
    for c in s: n = n * 58 + B58.index(c)
    return b"\0" * (len(s) - len(s.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")
def checked58(s): b = un58(s); return len(b) == 25 and hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:]
def keccak(data):
    """The hash Ethereum uses. Python only has its younger cousin, SHA3."""
    rot, M, A = lambda v, n: ((v << n) | (v >> (64 - n))) & M if n else v, (1 << 64) - 1, [[0] * 5 for _ in range(5)]
    b = bytearray(data) + b"\x01"; b += b"\0" * (-len(b) % 136); b[-1] |= 0x80
    for at in range(0, len(b), 136):
        for i in range(17): A[i % 5][i // 5] ^= int.from_bytes(b[at + i * 8:at + i * 8 + 8], "little")
        r = 1
        for _ in range(24):
            C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]; D = [C[(x - 1) % 5] ^ rot(C[(x + 1) % 5], 1) for x in range(5)]; A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
            x, y, cur = 1, 0, A[1][0]
            for t in range(24): x, y = y, (2 * x + 3 * y) % 5; cur, A[x][y] = A[x][y], rot(cur, (t + 1) * (t + 2) // 2 % 64)
            for y in range(5): T = [A[x][y] for x in range(5)]; [A[x].__setitem__(y, T[x] ^ (~T[(x + 1) % 5] & M & T[(x + 2) % 5])) for x in range(5)]
            for j in range(7):
                r = ((r << 1) ^ ((r >> 7) * 0x71)) % 256
                if r & 2: A[0][0] ^= 1 << ((1 << j) - 1)
    return b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4))
def mixed(a): h = keccak(a[2:].lower().encode()).hex(); return "0x" + "".join(c.upper() if int(h[i], 16) > 7 else c for i, c in enumerate(a[2:].lower()))
def bech(a):
    a = a.lower(); v = [ord(c) >> 5 for c in "bc"] + [0] + [ord(c) & 31 for c in "bc"] + ["qpzry9x8gf2tvdw0s3jn54khce6mua7l".find(c) for c in a[3:]]; k = 1
    for x in v:
        t = k >> 25; k = (k & 0x1ffffff) << 5 ^ x
        for i, g in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)): k ^= g if t >> i & 1 else 0
    return -1 not in v and k in (1, 0x2bc830a3)
def secret(t): return len(re.findall(r"[a-z]{3,}", t.lower())) >= 10 or bool(re.fullmatch(r"(0x)?[0-9a-fA-F]{64}|[%s]{80,90}|[5KL][%s]{50,51}" % (B58, B58), t.strip()))
def sort_of(text):
    """(kind, tidy address), or Bad with what to do about it."""
    a, wrong = text.strip(), "That address has a mistake in it. Copy it again from your wallet and paste the whole thing."
    if secret(a): raise Bad("That looks like a secret phrase or private key, so it was not saved. Never paste it anywhere. Use the address people send money to.")
    if re.fullmatch(r"0x[0-9a-fA-F]{40}", a):
        if a[2:] not in (a[2:].lower(), a[2:].upper()) and mixed(a) != a: raise Bad(wrong)
        if int(a, 16) < 2 ** 32: raise Bad(wrong)
        return "evm", mixed(a)
    if re.fullmatch(r"(?i)bc1[a-z0-9]{8,87}", a):
        if not bech(a): raise Bad(wrong)
        return "btc", a.lower()
    if re.fullmatch("[%s]{25,44}" % B58, a):
        if a[0] == "T" and len(a) == 34:
            if not checked58(a) or un58(a)[0] != 0x41: raise Bad(wrong)
            return "tron", a
        if a[0] in "13" and len(a) <= 35 and checked58(a): return "btc", a
        if len(un58(a)) == 32: return "sol", a
    raise Bad("That isn't a wallet address I know. Paste one from Ethereum, Base, Arbitrum, Optimism, Polygon, BNB Chain, Tron, Solana or Bitcoin.")

# ---- The networks. Coin addresses were confirmed on the networks themselves; copies with the same name are ignored.
def _net(name, host, coin, behind, tokens, reach=8000): return dict(name=name, url=host if "/" in host else f"https://{host}.publicnode.com", coin=coin, behind=behind, reach=reach, tokens={a.lower(): (c, d) for a, c, d in tokens})
EVM = dict(
    eth=_net("Ethereum", "ethereum-rpc", "ETH", 3, [("0xdAC17F958D2ee523a2206206994597C13D831ec7", "USDT", 6), ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "USDC", 6)]),
    base=_net("Base", "base-rpc", "ETH", 10, [("0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "USDC", 6), ("0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2", "USDT", 6)], 80000),
    arb=_net("Arbitrum", "https://arb1.arbitrum.io/rpc", "ETH", 40, [("0xaf88d065e77c8cC2239327C5EDb3A432268e5831", "USDC", 6), ("0xFF970A61A04b1cA14834A43f5dE4533eBDDB5CC8", "USDC", 6), ("0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9", "USDT", 6)]),
    op=_net("Optimism", "optimism-rpc", "ETH", 10, [("0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85", "USDC", 6), ("0x94b008aA00579c1307B0EF2c499aD98a8ce58e58", "USDT", 6)]),
    poly=_net("Polygon", "polygon-bor-rpc", "POL", 20, [("0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359", "USDC", 6), ("0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174", "USDC", 6), ("0xc2132D05D31c914a87C6611C10748AEb04B58e8F", "USDT", 6)]),
    bnb=_net("BNB Chain", "bsc-rpc", "BNB", 10, [("0x55d398326f99059fF775485246999027B3197955", "USDT", 18), ("0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d", "USDC", 18)]))
MINTS = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT"}
TRON = {"TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t": "USDT", "TEkxiTehnzSmSe2XqrBj4w32RUN966rdz8": "USDC"}
NAMES = dict(evm=", ".join(n["name"] for n in EVM.values()), sol="Solana", tron="Tron", btc="Bitcoin")
MOVED = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
place = lambda key, real: os.environ["WALLET_TEST"] + "/" + key if os.environ.get("WALLET_TEST") else real
class Down(Exception): pass    # a public server is busy; the next look picks up where this one stopped

def fetch(url, body=None, again=True):
    """Public servers ask for patience: a polite gap for the two strict ones, and one more try when told to slow down."""
    if "trongrid" in url or "solana" in url: time.sleep(.5)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"User-Agent": "savings-planner/1.0", "Content-Type": "application/json"}), timeout=10) as r: return json.loads(r.read(8_000_000))
    except urllib.error.HTTPError as e:
        if again and e.code in (429, 500, 502, 503): time.sleep(1.5); return fetch(url, body, False)
        raise Down(f"{e.code} {e.read(160)}") from None
    except (OSError, ValueError) as e: raise Down(type(e).__name__) from None
def rpc(url, *calls):
    """Several questions in one go. All of them must be answered."""
    got = fetch(url, [dict(jsonrpc="2.0", id=i, method=m, params=p) for i, (m, p) in enumerate(calls)]); got = got if isinstance(got, list) else [got]
    out = {x.get("id"): x["result"] for x in got if isinstance(x, dict) and x.get("result") is not None}
    if len(out) != len(calls): raise Down(str([x.get("error") for x in got if isinstance(x, dict) and x.get("result") is None])[:160])
    return [out[i] for i in range(len(calls))]
pad = lambda a: "0x" + "0" * 24 + a[2:].lower()
word = lambda w: "0x" + w[-40:].lower()

# Everything below is told as moves: (wallet, coin, how much, + in or - out, network, id, kind, when).
# kind is in, out, own (between their own wallets) or swap (one coin for another). Only "in" is money they made.
def balances(w, new, net):
    """Coins with no simple list of payments: compare what is there now with last time. Gives {coin: (how much more or less, mark)}."""
    old, change = w["marks"].get("have", {}), {}
    for coin, now in new.items():
        k = f"{net}:{coin}"
        if k in old and now != old[k]: change[coin] = (now - old[k], f"{k}:{old[k]}:{now}")
    w["marks"].setdefault("have", {}).update({f"{net}:{c}": v for c, v in new.items()}); return change
def shifts(ws, changes, net, swapped=()):
    """What a changed balance means. Money that left another of their own wallets in the same look only moved."""
    out, now = [], time.time()
    for w in ws:
        others = [v for v in ws if v["person"] == w["person"] and v is not w]
        for coin, (d, mark) in changes.get(w["key"], {}).items():
            o, id_ = [changes.get(v["key"], {}).get(coin, (0,))[0] for v in others], f"{w['address']}:{mark}"
            if d > 0: out.append((w, coin, d, net, id_, "own" if any(x <= -d * .98 for x in o) else "swap" if w["key"] in swapped else "in", now)); continue
            went = max([x for x in o if 0 < x <= -d * 1.0001], default=0)   # the rest is the fee
            if went: out.append((w, coin, -went, net, id_ + ":own", "own", now))
            if -d > went: out.append((w, coin, d + went, net, id_, "out", now))
    return out

def dated(url, blocks, given):
    """When each block happened. Most networks say so with the payment; the rest are asked."""
    when = {b: int(t, 16) for b, t in given.items() if t and int(t, 16) > 0}; ask_ = [b for b in blocks if b not in when][:40]
    try:
        for i in range(0, len(ask_), 20): when.update({b: int(r["timestamp"], 16) for b, r in zip(ask_[i:i + 20], rpc(url, *(("eth_getBlockByNumber", [b, False]) for b in ask_[i:i + 20])))})
    except Down: pass
    return when

def evm(key, ws):
    n, url = EVM[key], place(key, EVM[key]["url"]); head = int(rpc(url, ("eth_blockNumber", []))[0], 16) - n["behind"]; at, toks = hex(head), list(n["tokens"])
    addrs = list(dict.fromkeys(w["address"] for w in ws)); q = [(("eth_getBalance", [a, at])) for a in addrs] + [("eth_call", [dict(to=t, data="0x70a08231" + pad(a)[2:]), at]) for a in addrs for t in toks]
    got = [int(x, 16) if x != "0x" else 0 for i in range(0, len(q), 20) for x in rpc(url, *q[i:i + 20])]; coin = {a: got[i] for i, a in enumerate(addrs)}; tok = {(a, t): got[len(addrs) + i * len(toks) + j] for i, a in enumerate(addrs) for j, t in enumerate(toks)}
    marks, found, spent, seen = {w["key"]: w["marks"].get(key) for w in ws}, [], set(), [w for w in ws if w["marks"].get(key) is not None]
    fresh = [w for w in seen if head - marks[w["key"]] <= n["reach"]]; start = min((marks[w["key"]] for w in fresh), default=head) + 1; logs = []
    people = [pad(a) for a in dict.fromkeys(w["address"] for w in fresh)]
    while start <= head:
        end = min(head, start + 1999); both = rpc(url, *(("eth_getLogs", [dict(fromBlock=hex(start), toBlock=hex(end), address=toks, topics=t)]) for t in ([MOVED, None, people], [MOVED, people]))); logs += both[0] + both[1]; start = end + 1
    logs = list({(l["transactionHash"], l["logIndex"]): l for l in logs if len(l["topics"]) == 3 and not l.get("removed") and l["address"].lower() in n["tokens"]}.values())
    when = dated(url, list(dict.fromkeys(l["blockNumber"] for l in logs)), {l["blockNumber"]: l.get("blockTimestamp") for l in logs})
    for w in fresh:
        a, own, mark = w["address"].lower(), {v["address"].lower() for v in ws if v["person"] == w["person"]}, marks[w["key"]]; mine = [(l, word(l["topics"][1]), word(l["topics"][2])) for l in logs if int(l["blockNumber"], 16) > mark]
        ins, outs = {l["transactionHash"] for l, f, t in mine if t == a}, {l["transactionHash"] for l, f, t in mine if f == a}
        if outs: spent.add(w["key"])
        for l, f, t in mine:
            if a not in (f, t) or f == t: continue
            c, d = n["tokens"][l["address"].lower()]; h = l["transactionHash"]; up = t == a; kind = "own" if (f if up else t) in own else "swap" if h in ins and h in outs else "in" if up else "out"
            found.append((w, c, (1 if up else -1) * int(l["data"], 16) / 10 ** d, key, f"{key}:{h}:{int(l['logIndex'], 16)}:{'in' if up else 'out'}", kind, when.get(l["blockNumber"], time.time())))
    change, away = {}, {}
    for w in ws:
        was = balances(w, {t: tok[w["address"], t] for t in toks}, key); change[w["key"]] = balances(w, {n["coin"]: coin[w["address"]]}, key); w["marks"][key] = head
        if w in seen and w not in fresh: away[w["key"]] = was   # away too long: the network no longer lists those payments, but the balance still shows them
    return found + [(w, n["tokens"][t][0], d / 10 ** n["tokens"][t][1], *x) for w, t, d, *x in shifts(ws, away, key)] + [(w, c, d / 1e18, *x) for w, c, d, *x in shifts(ws, change, key, spent)]

def solana(ws):
    url, change = place("sol", "https://api.mainnet-beta.solana.com"), {}
    for w in ws:
        lamports, *held = [rpc(url, q)[0] for q in (("getBalance", [w["address"]]), *(("getTokenAccountsByOwner", [w["address"], {"mint": m}, {"encoding": "jsonParsed"}]) for m in MINTS))]
        change[w["key"]] = balances(w, {"SOL": lamports["value"], **{c: sum(int(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["amount"]) for a in h["value"]) for c, h in zip(MINTS.values(), held)}}, "sol")
    return [(w, c, d / (1e9 if c == "SOL" else 1e6), *x) for w, c, d, *x in shifts(ws, change, "sol")]

def tron(ws):
    url, change, found, spent = place("tron", "https://api.trongrid.io"), {}, [], set()
    for w in ws:
        a, since = w["address"], w["marks"].get("tron"); own = {v["address"] for v in ws if v["person"] == w["person"]}
        if since is None: w["marks"]["tron"] = int(time.time() * 1000)
        else:
            mine = [x for x in fetch(f"{url}/v1/accounts/{a}/transactions/trc20?limit=100&only_confirmed=true&order_by=block_timestamp,asc&min_timestamp={since + 1}").get("data", []) if x.get("type") == "Transfer" and x["token_info"].get("address") in TRON and x["from"] != x["to"]]   # this list also holds permissions, which move nothing
            ins, outs = {x["transaction_id"] for x in mine if x["to"] == a}, {x["transaction_id"] for x in mine if x["from"] == a}; spent |= {w["key"]} if outs else set(); nth = {}
            for x in mine:
                h, up = x["transaction_id"], x["to"] == a; k = (h, up, x["value"]); nth[k] = nth.get(k, 0) + 1
                found.append((w, TRON[x["token_info"]["address"]], (1 if up else -1) * int(x["value"]) / 1e6, "tron", f"tron:{h}:{x['value']}-{nth[k]}:{'in' if up else 'out'}", "own" if (x["from"] if up else x["to"]) in own else "swap" if h in ins and h in outs else "in" if up else "out", x["block_timestamp"] / 1000))
            w["marks"]["tron"] = max([since] + [x["block_timestamp"] for x in mine])
        d = fetch(f"{url}/v1/accounts/{a}").get("data"); change[w["key"]] = balances(w, {"TRX": (d[0].get("balance", 0) if d else 0)}, "tron")
    return found + [(w, c, d / 1e6, *x) for w, c, d, *x in shifts(ws, change, "tron", spent)]

def bitcoin(ws):
    change = {}
    for w in ws:
        try: d = fetch(place("btc", "https://blockstream.info") + f"/api/address/{w['address']}")
        except Down: d = fetch(place("btc2", "https://mempool.space") + f"/api/address/{w['address']}")
        s = d["chain_stats"]; change[w["key"]] = balances(w, {"BTC": s["funded_txo_sum"] - s["spent_txo_sum"]}, "btc")
    return [(w, c, d / 1e8, *x) for w, c, d, *x in shifts(ws, change, "btc")]

def worth(coin, amount):
    """In dollars, or None when no rate can be trusted."""
    r = dict(rate=1) if coin in ("USDT", "USDC") else rates.rate(coin, "USD"); return r and abs(amount) * r["rate"]
def fx(who):
    """What a dollar is worth in this person's own money today, written next to each payment so old records never change."""
    code = ((accounts.by_id(who) or {}).get("plan") or {}).get("code", "NGN"); r = rates.rate("USD", code); return r and r["rate"], code
def priced(found):
    """Adds the dollar value. Tiny ones are fees or spam. A network's own coin leaving while the same value of another arrives is a swap."""
    out = [[*m, worth(m[1], m[2])] for m in found]
    for a in out:
        if a[7] is not None and a[7] < SMALLEST: a[5] = "tiny"
    for a in out:
        for b in out:
            if a[5] == "in" and b[5] == "out" and a[0] is b[0] and a[3] == b[3] and a[1] != b[1] and (a[3] == "sol" or not {a[1], b[1]} <= {"USDT", "USDC"}) and a[7] and b[7] and abs(a[7] / b[7] - 1) < .1: a[5] = b[5] = "swap"; break
    return out

# ---- Looking, and remembering
busy = threading.Lock(); looked = {}
def rows(who=None):
    with accounts.db() as c: return [dict(person=r[0], address=r[1], kind=r[2], name=r[3], marks=json.loads(r[4]), key=(r[0], r[1])) for r in c.execute("select person,address,kind,name,marks from wallets where person=coalesce(?,person)", (who,))]
def look(who=None):
    """One look at every wallet. Each network stands alone, so one being down doesn't stop the rest. Gives how many payments were new."""
    with busy:
        all_, jobs, n = rows(who), [], 0; of = lambda k: [w for w in all_ if w["kind"] == k]
        if of("evm"): jobs += [(k, lambda ws, k=k: evm(k, ws), "evm") for k in EVM]
        jobs += [(k, f, k) for k, f in (("sol", solana), ("tron", tron), ("btc", bitcoin)) if of(k)]
        def go(job):
            key, f, kind = job; ws = [dict(w, marks=json.loads(json.dumps(w["marks"]))) for w in of(kind)]
            try: return key, ws, priced(f(ws))
            except (Down, KeyError, TypeError, ValueError, IndexError) as e: print("wallets:", key, "is not answering:", type(e).__name__, e, flush=True); return key, None, []
        with ThreadPoolExecutor(6) as pool: done = list(pool.map(go, jobs))
        local = {who: fx(who) for who in {x[0]["person"] for _, _, found in done for x in found}}
        for key, ws, found in done:
            if ws is None: continue
            with accounts.db() as c, c:   # payments and how far we got are kept together, so nothing is missed or told twice
                c.execute("begin immediate")
                for w in ws:
                    r = c.execute("select marks from wallets where person=? and address=?", w["key"]).fetchone()
                    if not r: continue
                    m = json.loads(r[0]); have = {**m.get("have", {}), **{k: v for k, v in w["marks"].get("have", {}).items() if k.startswith(key + ":")}}
                    if key in w["marks"]: m[key] = w["marks"][key]
                    c.execute("update wallets set marks=? where person=? and address=?", (json.dumps({**m, "have": have}), *w["key"])); looked[w["key"]] = time.time()
                    for x, coin, amount, net, id_, sort, at, usd in found:
                        if x is w and amount: n += c.execute("insert or ignore into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told,fx,code) values(?,?,?,?,?,?,?,?,?,?,?,?,?)", (id_, w["person"], w["address"], coin, amount, net, at, time.time(), sort, usd, int(sort != "in"), *local[w["person"]])).rowcount * (sort == "in")
        return n

def add(who, text, name=""):
    kind, a = sort_of(text); have = rows(who)
    if any(w["address"] == a for w in have): raise Bad("You're already watching that wallet.")
    if len(have) >= MOST: raise Bad(f"You can watch up to {MOST} wallets. Remove one first.")
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:24] or f"Wallet {len(have) + 1}"
    with accounts.db() as c, c: c.execute("insert into wallets values(?,?,?,?,?)", (who, a, kind, name, json.dumps(dict(since=time.time()))))
def remove(who, a):
    with accounts.db() as c, c: c.execute("delete from wallets where person=? and address=?", (who, a)); c.execute("delete from moves where person=? and wallet=?", (who, a)); c.execute("delete from days where person=? and wallet=?", (who, a))
def shown(who): return [dict(address=w["address"], name=w["name"], on=NAMES[w["kind"]], looked=looked.get(w["key"])) for w in rows(who)]
def untold(who=None):
    with accounts.db() as c: return [dict(id=r[0], person=r[1], wallet=r[2], coin=r[3], amount=r[4], net=(EVM.get(r[5]) or {}).get("name") or NAMES[r[5]], at=r[6], name=r[7]) for r in c.execute("select a.id,a.person,a.wallet,a.coin,a.amount,a.net,a.seen,w.name from moves a join wallets w on w.person=a.person and w.address=a.wallet where a.told=0 and a.person=coalesce(?,a.person) order by a.at", (who,))]
def told(e):
    """True for whoever gets here first, so one payment is announced once."""
    with accounts.db() as c, c: return c.execute("update moves set told=1 where id=? and person=? and told=0", (e["id"], e["person"])).rowcount == 1
