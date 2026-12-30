"""The book-keeping: what came into each wallet, what went out and what is left, with dates.
Each value is fixed on the day it happened, in dollars and in the plan's own currency."""
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import accounts, rates, wallets
KEEP = 2000
SITES = dict(eth="https://etherscan.io/tx/", base="https://basescan.org/tx/", arb="https://arbiscan.io/tx/", op="https://optimistic.etherscan.io/tx/", poly="https://polygonscan.com/tx/", bnb="https://bscscan.com/tx/", tron="https://tronscan.org/#/transaction/")

def zone(name):
    try: return ZoneInfo(name)
    except Exception: return timezone.utc
def holding(w):
    """What one wallet holds now: [(coin, network, amount)]."""
    out = {}
    for k, v in w["marks"].get("have", {}).items():
        net, asset = k.split(":", 1)
        if net in wallets.EVM: coin, d = wallets.EVM[net]["tokens"].get(asset, (asset, 18))
        else: coin, d = asset, dict(SOL=9, BTC=8).get(asset, 6)
        if v: out[coin, net] = out.get((coin, net), 0) + v / 10 ** d
    return [(c, n, a) for (c, n), a in out.items()]
def today(tz): return datetime.now(zone(tz)).date()
def snap(who=None):
    """Writes down what each wallet is worth today. The last note of a week is what was left that week."""
    zones = {}
    for w in wallets.rows(who):
        if not w["marks"].get("have"): continue
        v = [wallets.worth(c, a) for c, _, a in holding(w)]
        if None in v: continue   # a guess would spoil the record
        if w["person"] not in zones: zones[w["person"]] = (accounts.talk(w["person"]) or {}).get("zone", "UTC")
        with accounts.db() as c, c: c.execute("insert into days(person,wallet,day,usd,fx,code) select ?,?,?,?,?,? where exists(select 1 from wallets where person=? and address=?) on conflict do update set usd=excluded.usd, fx=excluded.fx, code=excluded.code", (*w["key"], today(zones[w["person"]]).isoformat(), sum(v), *wallets.fx(w["person"]), *w["key"]))
def fill():
    """Prices anything that arrived while no rate could be trusted, for up to three days."""
    with accounts.db() as c: old = c.execute("select id,person,coin,amount from moves where usd is null and seen>?", (time.time() - 3 * 86400,)).fetchall()
    for id_, who, coin, amount in old:
        if (v := wallets.worth(coin, amount)) is not None:
            with accounts.db() as c, c: c.execute("update moves set usd=?, kind=case when ?<? then 'tiny' else kind end, fx=?, code=? where id=? and person=?", (v, v, wallets.SMALLEST, *wallets.fx(who), id_, who))

def book(who, code):
    """Everything the records page shows."""
    ws = wallets.rows(who); k = accounts.talk(who) or {}; tz = zone(k.get("zone", "UTC")); r = rates.rate("USD", code); mine = lambda usd: None if usd is None or not r else round(usd * r["rate"] * 100)
    then = lambda usd, f, c: round(usd * f * 100) if usd is not None and f and c == code else mine(usd)
    names, day = {w["address"]: w["name"] for w in ws}, lambda t: datetime.fromtimestamp(t, tz).date(); monday = lambda d: d - timedelta(days=d.weekday()); now = datetime.now(tz).date()
    with accounts.db() as c:
        moves = c.execute("select id,wallet,coin,amount,net,at,kind,usd,fx,code from moves where person=? and kind!='tiny' order by at desc, id limit ?", (who, KEEP)).fetchall(); days = c.execute("select wallet,day,usd,fx,code from days where person=? order by day", (who,)).fetchall()
    moves, days = [(*m[:8], then(*m[7:])) for m in moves], [(a, d, then(*v)) for a, d, *v in days]
    if not ws: return dict(wallets=[], weeks=[], moves=[], total=None)
    held = [dict(name=w["name"], coins=sorted((dict(coin=c, net=_net(n), amount=a, worth=mine(wallets.worth(c, a))) for c, n, a in holding(w) if (wallets.worth(c, a) or 1) >= .01), key=lambda x: -(x["worth"] or 0)), ready=bool(w["marks"].get("have"))) for w in ws]
    first = min([day(w["marks"].get("since", time.time())) for w in ws] + [day(m[5]) for m in moves]); weeks, start = [], max(monday(first), monday(now) - timedelta(weeks=52))
    while start <= now:
        end = start + timedelta(days=6); part = [m for m in moves if start <= day(m[5]) <= end]; last = {}
        for a, d, usd in days:
            if d <= end.isoformat(): last[a] = usd   # carried forward when a day has no note
        add = lambda kind: sum(m[8] or 0 for m in part if m[6] == kind)
        weeks.append(dict(start=start.isoformat(), end=min(end, now).isoformat(), came=add("in"), went=add("out"), left=sum(v or 0 for v in last.values()) if last else None, payments=sum(m[6] == "in" for m in part))); start = end + timedelta(days=1)
    ins = [m for m in moves if m[6] == "in"]; by = lambda i: max((lambda t: [(sum(m[8] or 0 for m in ins if m[i] == x), x) for x in t])({m[i] for m in ins}), default=None); top, coin = by(1), by(2); best = max(ins, key=lambda m: m[8] or 0, default=None); all_in = sum(m[8] or 0 for m in ins)
    total = mine(sum(wallets.worth(c, a) or 0 for w in ws for c, _, a in holding(w))) if any(h["ready"] for h in held) else None
    if total is not None and all(h["ready"] for h in held): weeks[-1]["left"] = total
    return dict(since=first.isoformat(), wallets=held, total=total, weeks=weeks, rated=bool(r) or all(m[8] is not None for m in moves),
        stats=dict(payments=len(ins), came=all_in, went=sum(m[8] or 0 for m in moves if m[6] == "out"), average=round(all_in / len(weeks)), best=best and dict(worth=best[8], day=day(best[5]).isoformat(), name=names.get(best[1], "")), top=top and dict(name=names.get(top[1], ""), worth=top[0]), coin=coin and dict(name=coin[1], worth=coin[0])),
        moves=[dict(at=datetime.fromtimestamp(m[5], tz).isoformat(timespec="minutes"), name=names.get(m[1], ""), coin=m[2], amount=m[3], net=_net(m[4]), kind=m[6], worth=m[8], usd=m[7], see=SITES[m[4]] + m[0].split(":")[1] if m[4] in SITES and m[0].startswith(m[4] + ":") else None) for m in moves])
def _net(n): return wallets.EVM[n]["name"] if n in wallets.EVM else wallets.NAMES[n]
def not_new(who, id_):
    with accounts.db() as c, c: c.execute("update moves set kind='other' where person=? and id=? and kind='in'", (who, id_))
