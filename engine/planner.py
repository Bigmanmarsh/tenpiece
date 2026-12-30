"""Plans money that arrives in bits. Plain sums only: no AI, no investment tips.
All it needs is a slow month, a good month and what must be paid."""
import random
from array import array
from bisect import bisect_left
from datetime import timedelta
from functools import lru_cache
from itertools import accumulate

RUNS, LONGEST, SURE = 3000, 208, .8  # tries, weeks looked ahead, and how often a plan should work before we suggest it

@lru_cache(1)
def draws(seed=11):
    """Many possible futures, drawn once for everyone. Each month lands somewhere between the slow and the good one,
    so a future is just how far each month sits between the two, added up week by week."""
    rng, month = random.Random(seed), [w * 12 // 52 for w in range(LONGEST)]; out = []
    for _ in range(RUNS): m = [rng.random() * 12 / 52 for _ in range(month[-1] + 1)]; out.append(array("d", accumulate(m[k] for k in month)))
    return out

def when(path, target, slow, span):
    """Weeks until this future has brought in the target, counting part weeks. None if it never does."""
    if target <= 0: return 0
    total = lambda k: slow * (k + 1) * 12 / 52 + span * path[k]; k = bisect_left(range(LONGEST), target, key=total)
    if k >= LONGEST: return None
    before = total(k - 1) if k else 0
    return k + (target - before) / (total(k) - before)

def make(slow, good, must, price, saved, by, today, keep=None, extra=0, line=()):
    """line: the goals waiting behind this one, as (how much is still needed, by when). They are paid for one after another."""
    if good < slow: slow, good = good, slow
    avg = (slow + good) / 2
    if avg <= 0: raise ValueError("no income")
    need, horizon, paths, span = max(0, price - saved), min(LONGEST, max(1, round((by - today).days / 7))), draws(), good - slow
    share = min(1, must / avg); room = 1 - share
    @lru_cache(None)
    def careful(h): due = sorted(slow * h * 12 / 52 + span * p[h - 1] for p in paths); return due[int((1 - SURE) * (len(due) - 1))]
    part = lambda need, h: need / careful(h) if careful(h) else 9
    wanted = part(need, horizon); fits = wanted <= room
    # With several goals, everything due by a date has to be paid for by then. This does not depend on the order they stand in
    dues = sorted([(horizon, need)] + [(min(LONGEST, max(1, round((d - today).days / 7))), n) for n, d in line]); shares = [part(total, h) for (h, _), total in zip(dues, accumulate(n for _, n in dues))]
    up = lambda x: -(-x * 100 // 1) / 100; able = [up(x) for x in shares if x <= room]
    best = min(room, max(able) if len(able) == len(shares) else max([round(room * .7, 2)] + (able if line else [])))  # when it can't all fit, leave something to live on
    use = best if keep is None else max(0, min(1, keep))
    def weeks(target):
        if target <= 0: return 0
        if use <= 0: return None
        t = sorted(9e9 if w is None else w for w in (when(p, target / use, slow, span) for p in paths)); pick = t[int(SURE * (len(t) - 1))]; return None if pick > 9e8 else pick
    day = lambda w: None if w is None else (today + timedelta(days=round(w * 7))).isoformat()
    base = weeks(need); behind = [day(weeks(need + n)) for n in accumulate(n for n, _ in line)]; later = weeks(need + extra) if extra else None
    return dict(need=need, keep=use, best=best, wanted=wanted, fits=fits, must=round(share, 9), free=round(max(0, 1 - share - use), 9), date=day(base), later=day(later) if extra else None,
                delay=round((later - base) * 7) if extra and later is not None and base is not None else None, month=round(avg), tight=must > slow, slow=slow, good=good, behind=behind, past=sum(n for n, _ in line), all=len(able) == len(shares))

def split(amount, plan):
    """One payment, three jobs, and a fourth when this goal is nearly full and another one waits. The parts always add up to the payment."""
    aside = round(amount * plan["keep"]); car = min(plan["need"], aside); more = min(aside - car, plan.get("past", 0)); must = min(amount - car - more, round(amount * plan["must"]))
    return dict(car=car, must=must, free=amount - car - more - must, **({"more": more} if more else {}))
