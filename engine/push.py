"""Notifications through the browser's own service (Web Push). No account and no key from anyone: this server makes its own pair."""
import base64, json, os, struct, time, urllib.error, urllib.request
from urllib.parse import urlsplit
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
import accounts
P256, RAW = ec.SECP256R1(), (serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
un64 = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
HOSTS = ("fcm.googleapis.com", ".push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")   # the browsers' own push services, nothing else

def mine():
    def make(): return ec.generate_private_key(P256).private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return serialization.load_pem_private_key(accounts.note("push", make).encode(), None)
def public(): return b64(mine().public_key().public_bytes(*RAW))
def allowed(url):
    if os.environ.get("PUSH_TEST") and url.startswith(os.environ["PUSH_TEST"]): return True
    u = urlsplit(url); h = u.hostname or ""; return u.scheme == "https" and not u.port and "@" not in u.netloc and any(h == x or x[0] == "." and h.endswith(x) for x in HOSTS)
def good(sub):
    try: return allowed(sub["endpoint"]) and len(sub["endpoint"]) < 1500 and len(un64(sub["keys"]["p256dh"])) == 65 and len(un64(sub["keys"]["auth"])) == 16
    except (KeyError, TypeError, ValueError, AttributeError): return False

def lock_up(text, p256dh, auth):
    """Encrypts so only that browser can read it (RFC 8291)."""
    theirs, once, salt = un64(p256dh), ec.generate_private_key(P256), os.urandom(16); pub = once.public_key().public_bytes(*RAW)
    shared = once.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(P256, theirs)); hk = lambda salt, key, info, n: HKDF(hashes.SHA256(), n, salt, info).derive(key)
    key = hk(un64(auth), shared, b"WebPush: info\0" + theirs + pub, 32)
    return salt + struct.pack(">IB", 4096, 65) + pub + AESGCM(hk(salt, key, b"Content-Encoding: aes128gcm\0", 16)).encrypt(hk(salt, key, b"Content-Encoding: nonce\0", 12), text + b"\x02", None)
def pass_for(url):
    u, me = urlsplit(url), mine(); s = accounts.site(); part = lambda d: b64(json.dumps(d, separators=(",", ":")).encode())
    t = part(dict(typ="JWT", alg="ES256")) + "." + part(dict(aud=f"{u.scheme}://{u.netloc}", exp=int(time.time()) + 12 * 3600, sub=s if s.startswith("https://") else "https://example.com"))
    r, q = decode_dss_signature(me.sign(t.encode(), ec.ECDSA(hashes.SHA256()))); return f"vapid t={t}.{b64(r.to_bytes(32, 'big') + q.to_bytes(32, 'big'))}, k={public()}"
def send(sub, message):
    """True when delivered to the push service, None when that browser no longer wants them, False for a hiccup."""
    r = urllib.request.Request(sub["endpoint"], data=lock_up(json.dumps(message).encode(), sub["p256dh"], sub["auth"]), method="POST", headers={"TTL": "43200", "Urgency": "normal", "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "Authorization": pass_for(sub["endpoint"])})
    try:
        with urllib.request.urlopen(r, timeout=10): return True
    except urllib.error.HTTPError as e: return None if e.code in (404, 410) else False
    except OSError: return False
