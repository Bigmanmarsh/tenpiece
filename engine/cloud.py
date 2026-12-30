"""Outside help, reached only through Fly.io connectors. The keys stay with Fly.io and never come near this code:
we call the Sprite's own gateway and it adds them on the way out.
Deepgram turns voice into words and back. Groq and OpenRouter run the AI models that understand a message our own rules could not."""
import json, re, time, urllib.error, urllib.request
import accounts, words
from accounts import setting
GATES = ["http://sprite.internal/v1/gateway", "https://api.sprites.dev/v1/gateway"]   # Sprites 2, then Sprites 1
MODELS = "nvidia/nemotron-3.5-super-vl:free,google/gemma-4-31b-it:free,nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"   # tried in this order; set MODEL to use another
GROQ = "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"   # each has its own free limit, so the next one takes over
MOST = dict(listen=300, speak=1500, think=1500)   # a day, for everyone together, so nobody can run up a bill
class Down(Exception): pass
_seen = dict(at=0, doors={})

def fetch(url, data=None, kind="application/json", wait=12):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"Content-Type": kind, "User-Agent": "tenpiece/1.0"}), timeout=wait) as r: return r.read(5_000_000)
    except urllib.error.HTTPError as e: raise Down(f"{e.code}") from None
    except (OSError, ValueError) as e: raise Down(type(e).__name__) from None
def door(provider):
    """The address of a connector this Sprite may use, or nothing. Asked again every ten minutes, so a new connector needs no restart."""
    if setting(provider.upper() + "_URL"): return setting(provider.upper() + "_URL").rstrip("/")
    if setting("SPRITES") != "on": return ""
    if time.time() - _seen["at"] > (600 if _seen["doors"] else 60):
        _seen["at"] = time.time()
        for gate in [setting("GATEWAY")] if setting("GATEWAY") else GATES:
            try: _seen["doors"] = {"groq" if "groq" in json.dumps(c).lower() else c["provider"]: c["gateway_base_url"].rstrip("/") for c in json.loads(fetch(gate + "/list", wait=4)).get("connections", []) if c.get("provider") and c.get("gateway_base_url")}; break
            except (Down, ValueError, AttributeError, TypeError): pass
    return _seen["doors"].get(provider, "")
def allow(what):
    name = f"used:{what}:{time.strftime('%Y-%m-%d', time.gmtime())}"
    with accounts.db() as c, c:
        n = c.execute("insert into notes values(?,'1') on conflict(name) do update set value=value+1 returning value", (name,)).fetchone()[0]
        if int(n) == 1: c.execute("delete from notes where name like ? and name!=?", (f"used:{what}:%", name))
    return int(n) <= MOST[what]

# ---- Voice
def listen(sound, kind):
    """What was said in a short recording. None if it could not be made out."""
    url = door("deepgram")
    if not url: raise Down("off")
    if not allow("listen"): raise Down("limit")
    d = json.loads(fetch(url + "/v1/listen?model=nova-3&language=en&smart_format=true&keyterm=naira&keyterm=USDT", sound, kind, 25))
    try: best = d["results"]["channels"][0]["alternatives"][0]
    except (KeyError, IndexError, TypeError): return None
    said = str(best.get("transcript", "")).strip(); return said[:500] if said and best.get("confidence", 1) >= .4 else None
MONEY = {"₦": "naira", "$": "dollars", "£": "pounds", "€": "euros", "₹": "rupees", "¥": "yen", "GH₵": "cedis", "₩": "won", "₱": "pesos"}
def aloud(text):
    """The same answer, written the way it should sound."""
    t = re.sub(r"(GH₵|[₦$£€₹¥₩₱])\s?([\d,]+(?:\.\d+)?)", lambda m: f"{m[2]} {MONEY[m[1]]}", text); return re.sub(r"\s+", " ", re.sub(r"([^.!?:,\s])\s*\n+", r"\1. ", t))[:900]
VOICES, _said = dict(low="aura-2-apollo-en", high="aura-2-thalia-en"), {}
def speak(text, voice="high"):
    url, name, k = door("deepgram"), VOICES.get(voice, VOICES["high"]), (voice, text)
    if not url: raise Down("off")
    if k in _said: return _said[k]   # hearing the same call again costs nothing
    if not allow("speak"): raise Down("limit")
    sound = fetch(f"{url}/v1/speak?model={name}&encoding=mp3", json.dumps(dict(text=aloud(text))).encode(), wait=25); _said[k] = sound
    while len(_said) > 120: _said.pop(next(iter(_said)), None)
    return sound

# ---- Understanding. What is asked, and how the answer is checked, is in mind.py
MIL = re.compile(r"\b(de|del|por|me|mi|que|un|una|uma|meu|minha|para|acabo|acabei|puedo|posso|comprar|recib\w*|receb\w*|cobr\w*|pagar\w*|gan[eé]|ganhei)\b", re.I)   # in Spanish and Portuguese "300 mil" is 300 thousand, not 300 million
HIDE = re.compile(r"\S+@\S+|https?://\S+|\b0x[0-9a-fA-F]{8,}\b|\b(?=\w*\d)(?=\w*[A-Za-z])\w{20,}\b|(?<![\d,.])\d{9,}(?![\d,.])")   # emails, links, wallet addresses, account numbers
def plain(text): return re.sub(r"(\d)\s*mil\b", r"\1k", text, flags=re.I) if MIL.search(text) else text
def numbers(text): return {round(v, 4) for v, _ in words.amounts(text)} | {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if n.replace(",", "")}
def honest(old, new):
    """Whether the rewrite only uses numbers and currencies that were really in the message."""
    had, small = numbers(old), re.sub(r"\b\d{1,2} (day|week|month)s?\b", " ", new); cur = {c for _, c in words.amounts(old) if c}
    return all(v in had for v in numbers(small)) and {c for _, c in words.amounts(new) if c} <= cur
_rest = {}   # a model that said it has had enough for now: when to try it again
def _chat(url, model, system, text, **more):
    ask = dict(temperature=.3, max_tokens=900, response_format=dict(type="json_object"), messages=[dict(role="system", content=system), dict(role="user", content=text)], **more, **(dict(models=model.split(",")[:3]) if "," in model else dict(model=model)))
    return json.loads(fetch(url + "/v1/chat/completions", json.dumps(ask).encode(), wait=9))["choices"][0]["message"]["content"]
def think(system, whole, bare):
    """What a model answers, or None. Groq doesn't keep or learn from what it's sent, so it gets the whole picture.
    The free models behind OpenRouter may keep it, so they only ever get the message itself."""
    if not (door("groq") or door("openrouter")) or not allow("think"): return None
    end = time.time() + 14; tries = [("groq", m, whole, dict(reasoning_effort="none" if "qwen" in m else "low"), 60) for m in (setting("GROQ_MODEL") or GROQ).split(",")] + [("openrouter", setting("MODEL") or MODELS, bare, dict(reasoning=dict(enabled=False)), 900)]
    for name, model, text, more, rest in tries:
        url = door(name)
        if not url or _rest.get(model, 0) > time.time() or time.time() > end: continue
        try:
            said = _chat(url, model, system, text, **more)
            if isinstance(said, str) and said.strip(): return said
        except Down as e:
            print("the model did not answer:", model.split(",")[0], e, flush=True)
            if str(e) in ("429", "404", "403", "400"): _rest[model] = time.time() + rest
        except (ValueError, KeyError, IndexError, TypeError): pass
    return None
