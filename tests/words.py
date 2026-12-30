"""Messages the way people really type them, with what the agent should understand."""
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import words as W
SAID = [("I got 200k", "landed", 200000, None), ("200k just landed from Tunde", "landed", 200000, None), ("just received $87.50", "landed", 87.5, "USD"), ("client paid me ₦1,250,000 today", "landed", 1250000, "NGN"), ("got paid 1.5m", "landed", 1500000, None), ("I made 45 000 naira", "landed", 45000, "NGN"),
 ("N50k alert!!", "landed", 50000, "NGN"), ("#75,000 entered my account", "landed", 75000, "NGN"), ("got 300 usdt", "landed", 300, "USDT"), ("I won 2 million naira", "landed", 2e6, "NGN"), ("Received KES 12,000", "landed", 12000, "KES"), ("I just got 1.250.000", "landed", 1250000, None),
 ("Can I buy shoes for 45k?", "buy", 45000, None), ("can i get an iPhone 17 for 900k", "buy", 900000, None), ("should I buy a 128gb phone at ₦300,000", "buy", 300000, "NGN"), ("thinking of getting a new bag 60k", "buy", 60000, None), ("i want to buy airpods 120000", "buy", 120000, None), ("can I afford a 20k dinner", "buy", 20000, None),
 ("I bought food for 5k", "spent", 5000, None), ("spent 30k on data and transport", "spent", 30000, None), ("I took 50k from my savings", "took", 50000, None), ("used 20k out of the car money", "took", 20000, None), ("I saved 25k", "saved", 25000, None), ("put aside 10,000 extra", "saved", 10000, None),
 ("I will get 200k tomorrow", "later", 200000, None), ("expecting 500k next week", "later", 500000, None), ("I haven't been paid", "later", None, None), ("no money yet", "later", None, None), ("what if I get 400k", "whatif", 400000, None), ("how much should I save from 150k?", "whatif", 150000, None),
 ("how am I doing?", "status", None, None), ("how much is left", "status", None, None), ("when will I get the car", "status", None, None), ("200k", "amount", 200000, None), ("₦5,000", "amount", 5000, "NGN"), ("undo", "undo", None, None), ("/help", "help", None, None), ("hello", "help", None, None), ("stop", "mute", None, None), ("/web", "web", None, None),
 ("my must-pays are now 120k", "must", 120000, None), ("in a slow month I make 80k", "slow", 80000, None), ("the car now costs 5.2m", "price", 5200000, None), ("delete my account", "forget", None, None), ("I like football", "unsure", None, None), ("new goal", "new", None, None)]
T = date(2026, 12, 28)
DAYS = [("December 2027", date(2027, 12, 31)), ("by next december", date(2027, 12, 31)), ("25 Dec 2027", date(2027, 12, 25)), ("March 3rd", date(2027, 3, 3)), ("in 8 months", date(2027, 8, 28)), ("six months", date(2027, 6, 28)), ("2027-10-01", date(2027, 10, 1)), ("30/06/2027", date(2027, 6, 30)), ("12/25/2027", date(2027, 12, 25)), ("next year", date(2027, 12, 28)), ("2028", date(2028, 12, 31)), ("end of the year", date(2026, 12, 31)), ("yesterday", None), ("1 Jan 2020", None), ("31 Feb 2027", None), ("99999 years", None)]
bad = 0
for text, kind, amount, cur in SAID:
    k, a = W.read(text); got = (k, a[0][0] if a else None, a[0][1] if a else None)
    if got != (kind, amount, cur) or len(a) > 1: bad += 1; print("WRONG", repr(text), "read as", got, a)
for text, want in DAYS:
    if W.when(text, T) != want: bad += 1; print("WRONG", repr(text), W.when(text, T), "not", want)
print(f"{len(SAID) + len(DAYS) - bad} of {len(SAID) + len(DAYS)} messages and dates understood"); print(W.show(8750, "USD"), W.show(20000000, "NGN"), W.show(-4500000, "NGN"), W.show(123456, "KES")); sys.exit(bool(bad))
