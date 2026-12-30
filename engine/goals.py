"""More than one goal. They all share the same money, so they stand in a line: every payment goes to the first one,
and what it doesn't need goes to the next. Whatever the order, the last one is paid for on the same day.
The order only decides which one you are holding while you wait, so that is what the two of you argue about.

In a plan: 'next' is the line behind the goal on top, 'since' is where the log starts to belong to that goal,
'got' is what has been paid for already, and 'more' in a payment is the part that went past the top goal."""
import copy, re
from datetime import date, timedelta
import lives, words
MOST = 4   # goals waiting behind the first one
saved = lambda g: g["have"] + sum(x["car"] for x in g["log"])
kept = lambda x: x["car"] + x.get("more", 0)          # all a payment put aside, for any goal
bare = lambda w: re.sub(r"^(a|an|my|the|some)\s+", "", w.strip(), flags=re.I) or "goal"
the = lambda n: "the " + bare(n["what"])

def held(line, past):
    """How much each waiting goal has, with 'past' (money that went past the top goal) poured into them in order.
    Below zero, money was taken back out of them: the last one gives first."""
    if past < 0:
        out = [n["have"] for n in line]
        for i in reversed(range(len(out))): x = min(-past, max(0, out[i])); out[i] -= x; past += x
        return out
    out = []
    for n in line: x = min(past, max(0, n["price"] - n["have"])); past -= x; out.append(n["have"] + x)
    return out
def past(g): return sum(x.get("more", 0) for x in g["log"][g.get("since", 0):])
def waiting(line, past, today):
    """What the planner needs to know about the line: how much each one still needs, and by when."""
    return [(max(0, n["price"] - h), max(date.fromisoformat(n["by"]), today + timedelta(days=30))) for n, h in zip(line, held(line, past))]
def line(g, today): return waiting(g.get("next") or [], past(g), today)
def pot(g): return saved(g) + sum(held(g.get("next") or [], past(g)))   # everything put aside, for every goal
def share(g, total):
    """Money put aside just now: (for the top goal, for the ones behind it). With nobody waiting, the top goal takes it all."""
    if total < 0: x = min(-total, max(0, saved(g))); return -x, total + x   # taken out: the top goal gives first
    need = max(0, g["price"] - saved(g)); room = sum(max(0, n["price"] - h) for n, h in zip(g.get("next") or [], held(g.get("next") or [], past(g))))
    more = min(max(0, total - need), room); return total - more, more

def _pour(g):
    """Writes down what each waiting goal has, so the line can change."""
    for n, h in zip(g["next"], held(g["next"], past(g))): n["have"] = h
def _top(g, n):
    g.update(what=n["what"], price=n["price"], by=n["by"], pic=n.get("pic"), have=n["have"] - sum(x["car"] for x in g["log"]), since=len(g["log"])); g["lives"] = n.get("lives") or []
def add(g, what, price, by): g["next"] = (g.get("next") or []) + [dict(what=what, price=price, by=by, have=0)]
def first(g, i):
    """Puts a waiting goal on top. The one that was there keeps its money, its picture and its other lives, right behind."""
    _pour(g); n = g["next"].pop(i); was = dict(what=g["what"], price=g["price"], by=g["by"], have=saved(g), pic=g.get("pic"), lives=g.get("lives") or []); g["next"].insert(0, was); _top(g, n)
def on(g, today):
    """The top goal is paid for: the next one steps up, and any money left over goes with it."""
    if saved(g) < g["price"] or not g.get("next"): return False
    _pour(g); over = saved(g) - g["price"]; g["got"] = ((g.get("got") or []) + [dict(what=g["what"], price=g["price"], t=today.isoformat())])[-12:]
    for n in g["next"]: x = min(over, max(0, n["price"] - n["have"])); n["have"] += x; over -= x
    g["next"][0]["have"] += over   # more than everything needs: it stays with them
    _top(g, g["next"].pop(0)); return True
def drop(g, i):
    """Takes a waiting goal out. Anything put aside for it moves to the top goal."""
    _pour(g); n = g["next"].pop(i); g["have"] += n["have"]; g["since"] = len(g["log"]); return n
def copied(g): return copy.deepcopy({**g, "pic": None, "next": [{**n, "pic": None} for n in g.get("next") or []]})
def find(g, text):
    """Which waiting goal they mean, by its name. None if it isn't clear."""
    line = list(enumerate(g.get("next") or [])); hit = [i for i, n in line if words.said(bare(n["what"]), text)] or [i for i, n in line if words.said(bare(n["what"]).split()[-1], text) and not words.said(bare(g["what"]), text)]
    return hit[0] if len(hit) == 1 else None

def tidy(g):
    """The line can come from a browser, so none of it is trusted. Raises ValueError if it isn't one we made."""
    n = lambda x, low=0: isinstance(x, (int, float)) and not isinstance(x, bool) and low <= x <= 10**15
    if not isinstance(g.get("next") or [], list) or len(g.get("next") or []) > MOST + 1: raise ValueError("not a line")
    for x in g.get("next") or []:
        date.fromisoformat(x["by"])
        if not (isinstance(x["what"], str) and 0 < len(x["what"]) <= 60 and n(x["price"], 1) and n(x["have"], -10**15) and (x.get("pic") is None or isinstance(x["pic"], dict))): raise ValueError("not a goal")
        if x.get("lives") is not None: x["lives"] = lives.tidy(x["lives"], len(g["log"]))
    s = g.get("since", 0)
    if not isinstance(s, int) or isinstance(s, bool) or not 0 <= s <= len(g["log"]): raise ValueError("not a place in the log")
    for x in g["log"]:
        if not n(x.get("more", 0), -10**15): raise ValueError("not an amount")
    if not isinstance(g.get("got") or [], list) or len(g.get("got") or []) > 12: raise ValueError("not a list")
    for x in g.get("got") or []:
        date.fromisoformat(x["t"])
        if not (isinstance(x["what"], str) and len(x["what"]) <= 60 and n(x["price"])): raise ValueError("not a goal")
