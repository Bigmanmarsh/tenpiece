"""Puts Tenpiece on Fly.io Sprites, or updates it. Needs flyctl, logged in: https://fly.io/docs/flyctl/install/
   python deploy/deploy.py YOUR-ORG [sprite-name] [--one]
It makes one Sprite, then forks it twice: the copies are the two roads, where the you who bought it and the you who left it live on.
Spend limits come first: $3 a month for home and $0.75 for each road, so the three stay under $5. --one leaves out the roads."""
import json, os, re, shlex, shutil, subprocess, sys, tarfile, tempfile, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; HOME = "/home/sprite"; LIMIT, ROAD_LIMIT = os.environ.get("SPEND_LIMIT", "3"), os.environ.get("ROAD_SPEND_LIMIT", "0.75"); PYTHON = HOME + "/tenpiece-venv/bin/python"
SEND = ["server.py", "requirements.txt", "VERSION", "engine", "web", "deploy/setup.sh"]   # a list of what goes, so .env and data can never go by accident
FLY = shlex.split(os.environ["FLY"]) if os.environ.get("FLY") else [shutil.which("fly") or shutil.which("flyctl") or ""]
def fly(*a, must=True, show=False):
    r = subprocess.run([*FLY, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, env={**os.environ, "FLY_NO_PROMPT": "1"})
    if show and r.stdout.strip(): print("  " + r.stdout.strip().replace("\n", "\n  "))
    if must and r.returncode: sys.exit(f"That step failed: fly {' '.join(a[:4])}\n{(r.stderr or r.stdout).strip()[-1500:]}")
    return r
def pack(to):
    try: sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "local"
    except OSError: sha = "local"
    (ROOT / "VERSION").write_text(f"{sha} {time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())}\n", encoding="utf-8")
    def keep(t): return None if "__pycache__" in t.name or t.name.endswith(".pyc") or "/." in t.name else t
    with tarfile.open(to, "w:gz") as z: [z.add(ROOT / p, p, filter=keep) for p in SEND]
def there(at): return not fly("sprites", "info", *at, must=False).returncode
def address(at):
    for _ in range(10):
        urls = [u for u in re.findall(r"https://[\w.-]+\.sprites\.app", fly("sprites", "info", *at, "--json").stdout) if "--" not in u]
        if urls: return urls[0]
        time.sleep(3)
    sys.exit(f"{at[-1]} has no web address yet. Run this again in a minute.")
def install(at, tgz, *how):
    """Sends this version and sets it up. how: the address, the name, and for a road which way it went and where home is."""
    fly("sprites", "file", "push", *at, str(tgz), HOME + "/tenpiece.tgz"); told = " ".join(map(shlex.quote, how))
    fly("sprites", "exec", *at, "--no-stdin", "--timeout", "8m", "--", "sh", "-c", f"tar -xzOf {HOME}/tenpiece.tgz deploy/setup.sh > /tmp/setup.sh && sh /tmp/setup.sh {told}", show=True)
    fly("sprites", "services", "register", *at, "http", "--port", "8080", "--protocol", "http", "--restart", "always", "--cwd", HOME + "/tenpiece", "--env", "HOST=0.0.0.0", "--env", "PORT=8080", "--", PYTHON, "server.py")
    fly("sprites", "services", "restart", *at, "http", "--yes"); fly("sprites", "config", "update", *at, "--url-auth", "public")
def healthy(site):
    for _ in range(20):
        try: return json.loads(urllib.request.urlopen(site + "/api/health", timeout=15).read())
        except (OSError, ValueError): time.sleep(2)
def main():
    args = [a for a in sys.argv[1:] if a != "--one"]
    if not args: sys.exit(__doc__)
    org, name = args[0], args[1] if len(args) > 1 else "tenpiece"; on = lambda n: ["-o", org, "-s", n]; at = on(name)
    if not FLY[0]: sys.exit("flyctl is not installed: https://fly.io/docs/flyctl/install/")
    if fly("auth", "whoami", must=False).returncode: sys.exit("Log in first: fly auth login")
    if not there(at): print("Making the Sprite"); fly("sprites", "create", "-o", org, name, "--skip-console")
    print(f"Spend limit: ${LIMIT} a month"); fly("sprites", "spend-limit", "set", *at, LIMIT); site = address(at)
    with tempfile.TemporaryDirectory() as d:
        tgz = Path(d) / "tenpiece.tgz"; pack(tgz); print("Setting up home"); install(at, tgz, site, name)
        if fly("sprites", "automations", "get", *at, "tick", must=False).returncode:
            print("Waking it once an hour"); fly("sprites", "automations", "create", *at, "tick", "--cron", "0 * * * *", "--timezone", "UTC", "--exec", "--after", "sleep_if_woken", "--timeout", "5m", "--", "/bin/sh", "-c", f"cd {HOME}/tenpiece && {PYTHON} server.py tick")
        roads = {}
        for side in () if "--one" in sys.argv else ("with", "without"):
            road = f"{name}-{side}"; r = on(road)
            if not there(r): print(f"Copying the whole computer: {road}"); fly("sprites", "fork", *at, "--name", road)
            fly("sprites", "spend-limit", "set", *r, ROAD_LIMIT); fly("sprites", "automations", "delete", *r, "tick", "--yes", must=False)   # a road has no clock of its own: payments wake it
            roads[side] = address(r); install(r, tgz, roads[side], road, side, site)
    if roads:   # tell home where its roads are
        lines = " ".join(shlex.quote(f"ROAD_{k.upper()}={u}") for k, u in roads.items()); env = HOME + "/tenpiece/.env"
        fly("sprites", "exec", *at, "--no-stdin", "--", "sh", "-c", f"grep -vE '^ROAD_(WITH|WITHOUT)=' {env} > {env}.new; printf '%s\\n' {lines} >> {env}.new; chmod 600 {env}.new; mv {env}.new {env}")
    h = healthy(site) or sys.exit(f"It is set up, but {site} is not answering. Look at: fly sprites logs {' '.join(at)}"); print(f"\nLive at {site}\nVersion {h['version']}")
    for k, up in h["connectors"].items(): print(f"  {k}: " + ("connected" if up else "not connected. Add it at fly.io under Sprites, Connectors, and let the Sprite called " + name + " use it"))
    for side, u in roads.items(): x = healthy(u); print(f"  the road where you {'bought' if side == 'with' else 'left'} it: {u} " + ("is up" if x and x.get("side") == side else "IS NOT ANSWERING. Calls still work, worked out at home"))
if __name__ == "__main__": main()
