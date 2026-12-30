"""Google sign-in through WorkOS, and one saved plan per person.
We keep a first name and the plan. Passwords never come here, and the email is not stored."""
import base64, hashlib, json, os, secrets, sqlite3, time, urllib.error, urllib.request
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, urlencode
ROOT = Path(__file__).resolve().parent.parent
DAYS, BIGGEST = 30, 4_000_000  # how long a sign-in lasts, and the largest plan we keep (it may hold a photo)

class Refused(Exception): pass   # WorkOS said no, or could not be reached
class Moved(Exception): pass     # the plan was changed somewhere else first

def setting(name, other=""):
    """From the environment, else from the .env file. Read each time, so saving .env is enough."""
    if os.environ.get(name): return os.environ[name].strip()
    try: lines = (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
    except OSError: return other
    found = [l.split("=", 1)[1].strip().strip("\"'") for l in lines if l.split("=", 1)[0].strip() == name and "=" in l]
    return found[-1] if found and found[-1] else other

site = lambda: setting("SITE", "http://localhost:%s" % os.environ.get("PORT", 8130)).rstrip("/")
base = lambda: os.environ.get("WORKOS_BASE", "https://api.workos.com")  # only the tests change this
ready = lambda: setting("WORKOS_CLIENT_ID").startswith("client_")  # a public id. Each sign-in proves itself with a one-time secret (PKCE), so no key has to live here
keyed = lambda: setting("WORKOS_API_KEY").startswith("sk_")          # only deleting someone at WorkOS needs a key
sha = lambda t: hashlib.sha256(t.encode()).hexdigest()

def db():
    folder = Path(setting("DATA") or ROOT / "data"); folder.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(folder / "plans.db", timeout=10); c.execute("pragma foreign_keys=on")
    c.executescript("""create table if not exists people(id text primary key, name text not null, plan text, version integer not null default 0);
        create table if not exists visits(token text primary key, person text not null references people(id) on delete cascade, ends real not null);
        create table if not exists chats(chat integer primary key, person text not null references people(id) on delete cascade, zone text not null default 'UTC', state text not null default '{}', muted integer not null default 0);
        create table if not exists codes(code text primary key, person text not null references people(id) on delete cascade, kind text not null, zone text, ends real not null);
        create table if not exists talks(person text primary key references people(id) on delete cascade, zone text not null, state text not null, muted integer not null default 0);
        create table if not exists pushes(endpoint text primary key, person text not null references people(id) on delete cascade, p256dh text not null, auth text not null);
        create table if not exists wallets(person text not null references people(id) on delete cascade, address text not null, kind text not null, name text not null, marks text not null, primary key(person,address));
        create table if not exists moves(id text not null, person text not null references people(id) on delete cascade, wallet text not null, coin text not null, amount real not null, net text not null, at real not null, seen real not null, kind text not null, usd real, told integer not null, fx real, code text, primary key(id,person));
        create table if not exists days(person text not null references people(id) on delete cascade, wallet text not null, day text not null, usd real not null, fx real, code text, primary key(person,wallet,day));
        create table if not exists updates(id integer primary key); create table if not exists notes(name text primary key, value text not null);""")
    return closing(c)

def begin():
    """Where to send someone to sign in, and the secret their browser must bring back."""
    state, proof = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()
    return base() + "/user_management/authorize?" + urlencode(dict(response_type="code", client_id=setting("WORKOS_CLIENT_ID"), redirect_uri=site() + "/auth/callback",
        provider="GoogleOAuth", state=state, code_challenge=challenge, code_challenge_method="S256")), state + "." + proof

def call(method, path, body=None):
    r = urllib.request.Request(base() + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "planner/1.0", **(dict(Authorization="Bearer " + setting("WORKOS_API_KEY")) if keyed() else {})})
    with urllib.request.urlopen(r, timeout=15) as a: return json.loads(a.read() or b"{}")

def visit(c, who):
    token = secrets.token_urlsafe(32); c.execute("delete from visits where ends<?", (time.time(),)); c.execute("insert into visits values(?,?,?)", (sha(token), who, time.time() + DAYS * 86400)); return token

def finish(code, proof, before=None):
    """Swap the one-time code for a person, and start their visit. Gives back the cookie value.
    before is who this browser was until now: a plan started through Telegram moves into the Google account when that one is empty."""
    try: u = call("POST", "/user_management/authenticate", dict(client_id=setting("WORKOS_CLIENT_ID"), grant_type="authorization_code", code=code, code_verifier=proof, **(dict(client_secret=setting("WORKOS_API_KEY")) if keyed() else {})))["user"]
    except (OSError, ValueError, KeyError, TypeError) as e: raise Refused(type(e).__name__) from None
    who, name = str(u["id"]), str(u.get("first_name") or "").strip()[:40]
    with db() as c, c:
        c.execute("insert into people(id,name) values(?,?) on conflict(id) do update set name=excluded.name", (who, name))
        if before and guest(before["id"]) and before["plan"] and not c.execute("select plan from people where id=?", (who,)).fetchone()[0]:
            c.execute("update people set plan=?, version=version+1 where id=?", (json.dumps(before["plan"], ensure_ascii=False), who)); [c.execute(f"update or ignore {t} set person=? where person=?", (who, before["id"])) for t in ("chats", "talks", "pushes", "wallets", "moves", "days")]; c.execute("delete from people where id=?", (before["id"],))
        return visit(c, who)

def whole(r): return r and dict(id=r[0], name=r[1], plan=json.loads(r[2]) if r[2] else None, version=r[3])
guest = lambda who: who.startswith("chat_")   # someone who uses Telegram without Google
def by_id(who):
    with db() as c: return whole(c.execute("select id,name,plan,version from people where id=?", (who,)).fetchone())
def new_guest(c, name="", plan=None):
    who = "chat_" + secrets.token_urlsafe(16); c.execute("insert into people(id,name,plan) values(?,?,?)", (who, name, plan and json.dumps(plan, ensure_ascii=False))); return who
def change(who, edit):
    """Read, edit and save someone's plan, trying again if the website saved in between."""
    for _ in range(6):
        p = by_id(who)
        if not p: return None
        new = edit(p["plan"])
        try: save(who, new, p["version"]); return new
        except Moved: pass
    raise Moved

def code(c, who, kind, zone=None, minutes=30):
    k = secrets.token_urlsafe(24); c.execute("delete from codes where ends<?", (time.time(),)); c.execute("insert into codes values(?,?,?,?,?)", (sha(k), who, kind, zone, time.time() + minutes * 60)); return k
def spend(c, k, kind):
    """A one-time code: works once, then it is gone."""
    r = c.execute("delete from codes where code=? and kind=? and ends>? returning person,zone", (sha(k), kind, time.time())).fetchone(); return r

def visit_for(who):
    with db() as c, c: return visit(c, who)
def enter(k):
    """Opens the website for someone coming from Telegram."""
    with db() as c, c: r = spend(c, k, "web"); return r and visit(c, r[0])
def has_chat(who):
    with db() as c: return bool(c.execute("select 1 from chats where person=?", (who,)).fetchone())

def claim(name, seconds):
    """True for the first caller in this many seconds, across every process, so two clocks never do the same job."""
    with db() as c, c: return bool(c.execute("insert into notes values(?,?) on conflict(name) do update set value=excluded.value where notes.value+0<?", ("claim:" + name, time.time(), time.time() - seconds)).rowcount)
def when(name):
    """The last time something was claimed, or None."""
    with db() as c: r = c.execute("select value from notes where name=?", ("claim:" + name,)).fetchone()
    return r and time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(r[0])))
def note(name, make):
    """A small server setting, made once and kept."""
    with db() as c, c:
        old = c.execute("select value from notes where name=?", (name,)).fetchone()
        if not old: c.execute("insert or ignore into notes values(?,?)", (name, make())); old = c.execute("select value from notes where name=?", (name,)).fetchone()
        return old[0]
def talk(who):
    with db() as c: r = c.execute("select zone,state,muted from talks where person=?", (who,)).fetchone(); return dict(zone=r[0], state=json.loads(r[1]), muted=r[2]) if r else None
def keep_talk(who, zone, state, muted=0):
    with db() as c, c: c.execute("insert into talks values(?,?,?,?) on conflict(person) do update set zone=excluded.zone, state=excluded.state, muted=excluded.muted", (who, zone, json.dumps(state, ensure_ascii=False), muted))
def browsers(who):
    with db() as c: return [dict(endpoint=r[0], p256dh=r[1], auth=r[2]) for r in c.execute("select endpoint,p256dh,auth from pushes where person=?", (who,))]
def add_browser(who, s):
    with db() as c, c: c.execute("insert or replace into pushes values(?,?,?,?)", (s["endpoint"], who, s["keys"]["p256dh"], s["keys"]["auth"]))
def drop_browser(endpoint, who=None):
    with db() as c, c: c.execute("delete from pushes where endpoint=? and person=coalesce(?,person)", (endpoint, who))

def person(token):
    if not token: return None
    with db() as c: r = c.execute("select p.id,p.name,p.plan,p.version from visits v join people p on p.id=v.person where v.token=? and v.ends>?", (sha(token), time.time())).fetchone()
    return whole(r)

def save(who, plan, seen):
    with db() as c, c:
        if not c.execute("update people set plan=?, version=version+1 where id=? and version=?", (None if plan is None else json.dumps(plan, ensure_ascii=False), who, seen)).rowcount: raise Moved
    return seen + 1

def leave(token):
    with db() as c, c: c.execute("delete from visits where token=?", (sha(token),))

def forget(who):
    """Deletes the person at WorkOS first, so a failure there never leaves half an account. Without a key we can only delete what we hold, and the page says so first."""
    try: guest(who) or not keyed() or call("DELETE", "/user_management/users/" + quote(who, safe=""))
    except urllib.error.HTTPError as e:
        if e.code != 404: raise Refused(str(e.code)) from None
    except (OSError, ValueError) as e: raise Refused(type(e).__name__) from None
    with db() as c, c: c.execute("delete from people where id=?", (who,))
