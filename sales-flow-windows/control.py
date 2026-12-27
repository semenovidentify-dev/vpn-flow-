"""Access checks shared by the Windows shortcut and the Telegram Mini App."""
import hashlib
import hmac
import json
import re
import secrets
import time
from urllib.parse import parse_qsl


def sign(key, message):
    return hmac.digest(key, message.encode("utf-8"), "sha256").hex()


def ticket(key):
    code = str(int(time.time())) + "." + secrets.token_hex(24)
    return code + "." + sign(key, "open:" + code)


def local_identity(value, key):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{10}\.[0-9a-f]{48}\.[0-9a-f]{64}", value):
        return None
    code, received = value.rsplit(".", 1)
    if not hmac.compare_digest(sign(key, "open:" + code), received):
        return None
    if not -5 <= time.time() - int(code[:10]) <= 60:
        return None
    return received


def mini_identity(raw, bot_token, owner):
    if not raw or not isinstance(raw, str) or not isinstance(bot_token,str) or not bot_token or type(owner) is not int or owner<=0 or len(raw) > 8192:
        return None
    try:
        pairs = parse_qsl(raw, strict_parsing=True, keep_blank_values=True, max_num_fields=40, errors="strict")
        fields = dict(pairs)
        if len(fields) != len(pairs) or any(not re.fullmatch("[a-z_]+", k) or "\n" in v for k,v in pairs):
            return None
        signature = fields.pop("hash")
        if not re.fullmatch('[a-f0-9]{64}',signature) or not re.fullmatch('[0-9]{10}',fields['auth_date']):
            return None
        check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
        key = hmac.digest(b"WebAppData", bot_token.encode("utf-8"), "sha256")
        if not hmac.compare_digest(sign(key, check), signature):
            return None
        if not -15 <= time.time() - int(fields["auth_date"]) <= 300:
            return None
        uid = json.loads(fields["user"])["id"]
        if type(uid) is not int or uid != owner:
            return None
        return signature
    except (ValueError, KeyError, TypeError, RecursionError):
        return None


class Access:
    def __init__(self, path, key):
        import sqlite3
        self.key = key
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS used (id TEXT PRIMARY KEY, expires INTEGER NOT NULL)")
        self.sessions = {}

    def begin(self, value, mini, bot_token, uid):
        identity = mini_identity(value, bot_token, uid) if mini else local_identity(value, self.key)
        if not identity:
            return None
        now = time.time()
        self.sessions = {k:v for k,v in self.sessions.items() if v[1] > now}
        self.db.execute("DELETE FROM used WHERE expires < ?", (now,))
        if self.db.execute("INSERT OR IGNORE INTO used VALUES(?,?)", (identity, now+360)).rowcount != 1:
            return None
        token = secrets.token_urlsafe(32)
        seconds=900 if mini else 28800
        self.sessions[token]=(mini,now+seconds,uid if mini else None,time.monotonic()+seconds)
        # Bound independent sessions per surface, evict the oldest first.
        matching=[k for k,v in self.sessions.items() if v[0]==mini]
        for k in matching[:-24]:
            self.sessions.pop(k,None)
        return token

    def revoke_mini(self):
        self.sessions={key:value for key,value in self.sessions.items() if not value[0]}

    def valid(self, auth, mini, uid):
        if not auth.startswith("Bearer "):
            return False
        session = self.sessions.get(auth[7:])
        return bool(session and session[0] == mini and session[1] > time.time() and session[3]>time.monotonic()
                    and (not mini or (uid and session[2] == uid)))
