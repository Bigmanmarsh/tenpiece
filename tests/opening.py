"""The first sentence, said many ways. python tests/opening.py"""
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine")); import opening
T = date(2026, 12, 28); bad = 0
K = lambda **k: k
CASES = [("I want a car for 4.5m by December. Slow months 400k, good ones 1.6m, bills 250k.", K(what="a car", price=4.5e6, by="2027-12-31", slow=4e5, good=1.6e6, must=2.5e5)),
 ("i want a red car, 4.5m. i make 400k in a slow month and 1.2m in a good one. rent and food take 250k. i've saved 600k", K(what="a red car", price=4.5e6, slow=4e5, good=1.2e6, must=2.5e5, have=6e5)),
 ("Saving for a MacBook Air, $1,100. I earn between $300 and $900 a month and my bills are $200", K(what="a MacBook Air", price=1100, slow=300, good=900, must=200, code="USD")),
 ("I'm saving for a laptop that costs £900 by June, I make 500 pounds to 1200 pounds a month, my rent is £350", K(what="a laptop", price=900, by="2027-06-30", slow=500, good=1200, must=350, code="GBP")),
 ("Trip to Japan for $3000 in 10 months", K(what="Trip to Japan", price=3000, by="2027-10-28", code="USD")),
 ("I want to buy a house for ₦25 million, I make 2m a month and must pay 600k", K(what="a house", price=25e6, slow=2e6, good=2e6, must=6e5, code="NGN")),
 ("a camera for €1,250. freelance, 600 euros in a bad month, 2,000 euros in a great month. bills 450 euros. nothing saved", K(what="a camera", price=1250, slow=600, good=2000, must=450, have=0, code="EUR")),
 ("I need a new phone", K(what="a new phone")), ("I want to get my own car", K(what="my own car")),
 ("I want a car for four point five million by next December, slow months four hundred thousand, good months one point six million, bills two hundred and fifty thousand", K(what="a car", price=4.5e6, by="2027-12-31", slow=4e5, good=1.6e6, must=2.5e5)),
 ("I'm saving up for a wedding, about 8000 dollars, by 12 September 2027. Low months 1500 dollars, high months 4000 dollars. Expenses 1200 dollars, I have 900 dollars already", K(what="a wedding", price=8000, by="2027-09-12", slow=1500, good=4000, must=1200, have=900, code="USD")),
 ("I want a motorbike. It costs 650k. I make 80k to 200k monthly. Bills are 50k.", K(what="a motorbike", price=6.5e5, slow=8e4, good=2e5, must=5e4)),
 ("want to save for school fees of 1.2m before September, income 150k, 300k in a good month, family 60k", K(what="school fees", price=1.2e6, by="2027-09-30", slow=1.5e5, good=3e5, must=6e4)),
 ("A 4.5m car by December 2027 on 400k to 1.6m a month", K(price=4.5e6, by="2027-12-31", slow=4e5, good=1.6e6)),
 ("I want an iPhone 17 for $999 in 6 months. I make $400 on slow months, $1,000 on good months. I have to pay $250 every month. Saved $120", K(what="an iPhone 17", price=999, by="2027-06-28", slow=400, good=1000, must=250, have=120, code="USD")),
 ("hello", K()), ("", K()), ("4.5m", K(price=4.5e6)), ("I make 500k a month", K(slow=5e5, good=5e5))]
for text, want in CASES:
    out, miss = opening.read(text, T); got = {k: v / 100 if k in ("price", "slow", "good", "must", "have") else v for k, v in out.items()}
    off = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v} | {k: (v, None) for k, v in got.items() if k not in want and k not in ("what",)}
    if off: bad += 1; print("FAIL", text[:90], off, got.get("what"))
print(f"{len(CASES) - bad} of {len(CASES)} passed"); sys.exit(bool(bad))
