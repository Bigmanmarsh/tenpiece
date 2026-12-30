"""Draws the goal for Telegram the way the website does: grey pieces that get their colour back and join up as you save."""
import accounts
import base64, hashlib, io, os, urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageFont, ImageOps
HERE = Path(__file__).resolve().parent
Image.MAX_IMAGE_PIXELS = 40_000_000
FLOOR, INK, SOFT, PAINT, TENT = "#dfe4e1", "#17211f", "#52605c", "#b3202a", "#ffd21f"
WIDE, GAP, BIGGEST = 1040, 12, 9_000_000

def fetch(src):
    """The picture behind a plan. Only a photo the person gave us, or Wikipedia's own picture store."""
    if src.startswith("data:image/"): return base64.b64decode(src.split(",", 1)[1])
    u = urlsplit(src)
    if u.scheme != "https" or u.hostname not in ("upload.wikimedia.org", "thumb.wikimedia.org") or u.port: raise ValueError("not a picture we load")
    keep = Path(accounts.setting("DATA") or HERE.parent / "data") / "pictures" / hashlib.sha256(src.encode()).hexdigest()
    if keep.exists(): return keep.read_bytes()
    with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "savings-planner/1.0"}), timeout=10) as r: raw = r.read(BIGGEST + 1)
    if len(raw) > BIGGEST: raise ValueError("too big")
    keep.parent.mkdir(parents=True, exist_ok=True); keep.write_bytes(raw); return raw

def drawable(text):
    """The built-in letters cover Latin only, so other alphabets are left to the message itself."""
    return all(ord(c) < 0x250 for c in text)

def art(goal, pic, is_car):
    """The full-colour picture, as wide as fits."""
    if pic and pic.get("src"):
        try:
            i = ImageOps.exif_transpose(Image.open(io.BytesIO(fetch(pic["src"])))).convert("RGBA"); r = i.width / i.height
            if pic.get("whole") or r < 1.2: h = round(min(620, WIDE / r)); return i.resize((max(1, round(h * r)), h), Image.LANCZOS)
            return ImageOps.fit(i, (WIDE, round(WIDE / min(2.3, max(1.4, r)))), Image.LANCZOS)
        except Exception as e: print("picture skipped:", type(e).__name__, flush=True)
    if (pic and pic.get("drawn")) or is_car or not drawable(goal):
        if is_car or (pic and pic.get("drawn")): i = Image.open(HERE / "car.png").convert("RGBA"); return i.resize((WIDE, round(WIDE * i.height / i.width)), Image.LANCZOS)
        i = Image.new("RGBA", (WIDE, 340), (0, 0, 0, 0)); ImageDraw.Draw(i).rounded_rectangle((0, 40, WIDE, 300), 30, fill=PAINT); return i
    size = 300
    while size > 40 and ImageFont.load_default(size).getlength(goal) > WIDE: size -= 10
    f = ImageFont.load_default(size); box = f.getbbox(goal); i = Image.new("RGBA", (box[2] - box[0] + 4, box[3] - box[1] + 4), (0, 0, 0, 0)); ImageDraw.Draw(i).text((2 - box[0], 2 - box[1]), goal, font=f, fill=PAINT); return i

def draw(goal, pic, is_car, done, more=0):
    """JPEG bytes. done and more are shares of the price: already saved, and what this payment would add."""
    done = min(1, max(0, done)); more = min(1 - done, max(0, more)); a = art(goal, pic, is_car); w, h = a.size; alpha = a.getchannel("A")
    grey = ImageOps.grayscale(a).convert("RGBA"); rest = grey.copy(); rest.putalpha(alpha.point(lambda v: round(v * .42)))
    gold = ImageOps.colorize(ImageOps.grayscale(a), "#5c4a00", "#fff6cf", TENT, midpoint=80).convert("RGBA"); gold.putalpha(alpha)
    shift = (10 - int(done * 10 + 1e-9)) * GAP if done < 1 else 0
    out = Image.new("RGBA", (max(w + shift, 700) + 120, h + 210), FLOOR); x0, y0 = 60, 50
    for i in range(10):
        l, r = i / 10, (i + 1) / 10; home = r <= done + 1e-9; dx = 0 if home else (i + 1 - int(done * 10 + 1e-9)) * GAP; dy = 0 if home else (8 if i % 2 else -8)
        for f, t, im in ((l, min(r, done), a), (max(l, done), min(r, done + more), gold), (max(l, done + more), r, rest)):
            p, q = round(f * w), round(t * w)
            if q > p: s = im.crop((p, 0, q, h)); out.alpha_composite(s, (x0 + p + dx, y0 + dy))
    d = ImageDraw.Draw(out); y = y0 + h + 34; big = ImageFont.load_default(74); small = ImageFont.load_default(34); n = f"{int(done * 100 + 1e-9)}%"
    d.text((x0, y), n, font=big, fill=INK); d.text((x0 + big.getlength(n) + 20, y + 34), "saved" + (f", {int((done + more) * 100 + 1e-9)}% with this payment" if more else ""), font=small, fill=SOFT)
    logo = Image.open(HERE / "logo.png").convert("RGBA"); logo = logo.resize((round(logo.width * 40 / logo.height), 40), Image.LANCZOS); out.alpha_composite(logo, (out.width - logo.width - 30, out.height - 62))
    if pic and pic.get("file") and pic.get("src"):  # Wikipedia's photos are free to use when the photographer is named
        who = str(pic.get("credit") or ""); who = "Photo: " + (who[:70] if who and drawable(who) else "Wikimedia Commons"); f = ImageFont.load_default(20); d.text((x0, y + 92), who, font=f, fill=SOFT)
    b = io.BytesIO(); out.convert("RGB").save(b, "JPEG", quality=88); return b.getvalue()
