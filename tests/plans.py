"""Lives through made-up futures the planner did not draw: money lands on random days in random bits.
Also checks that the sums always add up.   python tests/plans.py"""
import os, random, sys
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import planner as P
PEOPLE, today = 300, date(2026, 12, 28)

def live(seed):
    """One made-up person. None if the wish never fitted, else whether the money was there on time."""
    rng = random.Random(seed); slow = rng.randint(50, 900) * 100000; good = round(slow * rng.uniform(1, 4)); must = round((slow + good) / 2 * rng.uniform(.1, .6)); months = rng.randint(4, 24); by = today + timedelta(days=round(months * 30.4))
    price = round((slow + good) / 2 * months * rng.uniform(.1, .6)); p = P.make(slow, good, must, price, 0, by, today, extra=price // 10); s = P.split(12345678, p)
    assert sum(s.values()) == 12345678 and min(s.values()) >= 0 and (p["delay"] is None or p["delay"] >= 0) and p["must"] + p["keep"] <= 1.0001
    if not p["fits"]: assert p["date"] is None or p["date"] > by.isoformat(); return None
    pot = 0
    for m in range(months + 1):
        total, k = rng.uniform(slow, good), rng.randint(1, 6); cuts = [rng.random() for _ in range(k)]
        for c in cuts:
            if today + timedelta(days=round((m + rng.random()) * 30.4)) <= by: pot += total * c / sum(cuts) * p["keep"]
    return pot >= price

if __name__ == "__main__":
    with Pool(max(1, min(4, (os.cpu_count() or 2) - 1))) as pool: got = pool.map(live, range(9000, 9000 + PEOPLE), chunksize=10)
    fit = [g for g in got if g is not None]
    print(f"{PEOPLE} made-up people. The wish fitted for {len(fit)}. {sum(fit)} of them ({100 * sum(fit) / len(fit):.0f}%) had the money on time. Sums always added up.")
