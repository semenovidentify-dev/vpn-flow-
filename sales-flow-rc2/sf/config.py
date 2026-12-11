"""Paths, user settings (JSON) and secrets (0600 file). Atomic writes."""
from __future__ import annotations

import dataclasses
import json
import os
import re
import secrets as _secrets
from dataclasses import dataclass, field
from pathlib import Path

from .models import ALL_SERVICE_KEYS

APP_DIR_NAME = "SalesFlowServerLab"
WEB_PORT = int(os.environ.get("SALESFLOW_PORT", "47824"))


def home_dir() -> Path:
    env = os.environ.get("SALESFLOW_HOME")
    base = Path(env) if env else Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base.mkdir(parents=True, exist_ok=True)
    os.chmod(base, 0o700)
    return base


def validate_telegram_api(api_id, api_hash) -> tuple[int, str]:
    text = str(api_id).strip()
    if not re.fullmatch(r"[0-9]{1,10}", text) or not 1 <= int(text) <= 2147483647:
        raise ValueError("API ID — положительное целое число до 2147483647")
    digest = str(api_hash).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{32}", digest):
        raise ValueError("api_hash — 32 символа: цифры и буквы a–f")
    return int(text), digest


def telegram_api(secrets=None) -> tuple[int, str] | None:
    """Only complete, locally configured credentials; never use shared/demo keys."""
    i, h = os.environ.get("SALESFLOW_TG_API_ID"), os.environ.get("SALESFLOW_TG_API_HASH")
    if i or h:
        return validate_telegram_api(i, h)
    if secrets is not None and (secrets.get("tg_api_id") or secrets.get("tg_api_hash")):
        try:
            return validate_telegram_api(secrets.get("tg_api_id"), secrets.get("tg_api_hash"))
        except ValueError:
            # Do not destroy data; allow the local setup UI to replace the invalid pair.
            return None
    return None


@dataclass
class Profile:
    name: str = ""
    portfolio_url: str = ""
    template: str = ""  # empty = built-in template


@dataclass
class Filters:
    services: list = field(default_factory=lambda: list(ALL_SERVICE_KEYS))
    stop_words: list = field(default_factory=lambda: [
        "бесплатно", "без оплаты", "за портфолио", "за отзыв", "за идею", "за опыт"])
    min_budget: int = 0
    allow_unknown_budget: bool = True
    max_age_minutes: int = 60


@dataclass
class Limits:
    max_per_hour: int = 6
    min_gap_seconds: int = 25
    recipient_cooldown_days: int = 30


@dataclass
class Notify:
    leads: bool = True
    sent: bool = True
    problems: bool = True


@dataclass
class Ai:
    enabled: bool = False
    base_url: str = ""
    model: str = ""


@dataclass
class Source:
    id: str = ""
    kind: str = "tg_channel"
    link: str = ""
    title: str = ""
    chat_id: int = 0
    enabled: bool = True


@dataclass
class Settings:
    mode: str = "approve"  # search | approve | auto
    running: bool = False
    autostart: bool = False
    owner_user_id: int = 0
    owner_username: str = ""
    bot_chat_id: int = 0
    bot_chat_title: str = ""
    profile: Profile = field(default_factory=Profile)
    filters: Filters = field(default_factory=Filters)
    limits: Limits = field(default_factory=Limits)
    notify: Notify = field(default_factory=Notify)
    ai: Ai = field(default_factory=Ai)
    sources: list = field(default_factory=list)


def _build(cls, data):
    if not isinstance(data, dict):
        return cls()
    kwargs = {}
    for f in dataclasses.fields(cls):
        if f.name not in data:
            continue
        default = f.default_factory() if f.default_factory is not dataclasses.MISSING else f.default
        v = data[f.name]
        if dataclasses.is_dataclass(default):
            v = _build(type(default), v)
        kwargs[f.name] = v
    return cls(**kwargs)


def settings_from_dict(d: dict) -> Settings:
    s = _build(Settings, d)
    s.sources = [_build(Source, x) for x in (d.get("sources") or []) if isinstance(x, dict)]
    if s.mode not in ("search", "approve", "auto"):
        s.mode = "approve"
    return s


def _atomic_write(path: Path, data: str, mode: int = 0o600) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class SettingsManager:
    def __init__(self, home: Path):
        self.path = home / "settings.json"
        self.settings = Settings()
        if self.path.exists():
            try:
                self.settings = settings_from_dict(json.loads(self.path.read_text(encoding="utf-8")))
            except Exception:
                os.replace(self.path, self.path.with_suffix(".broken"))  # keep, never crash on startup

    def save(self) -> None:
        _atomic_write(self.path, json.dumps(dataclasses.asdict(self.settings), ensure_ascii=False, indent=2), 0o600)

    def update_from_ui(self, patch: dict) -> None:
        """Whitelisted, clamped update of user-editable fields."""
        s = self.settings

        def clamp(v, lo, hi, default):
            try:
                return max(lo, min(hi, int(v)))
            except (TypeError, ValueError):
                return default

        p = patch.get("profile") or {}
        if "name" in p: s.profile.name = str(p["name"])[:60]
        if "portfolio_url" in p: s.profile.portfolio_url = str(p["portfolio_url"])[:200]
        if "template" in p: s.profile.template = str(p["template"])[:700]
        f = patch.get("filters") or {}
        if "services" in f: s.filters.services = [k for k in f["services"] if k in ALL_SERVICE_KEYS]
        if "stop_words" in f: s.filters.stop_words = [str(w).strip()[:40] for w in f["stop_words"] if str(w).strip()][:100]
        if "min_budget" in f: s.filters.min_budget = clamp(f["min_budget"], 0, 10_000_000, 0)
        if "allow_unknown_budget" in f: s.filters.allow_unknown_budget = bool(f["allow_unknown_budget"])
        if "max_age_minutes" in f: s.filters.max_age_minutes = clamp(f["max_age_minutes"], 5, 720, 60)
        l = patch.get("limits") or {}
        if "max_per_hour" in l: s.limits.max_per_hour = clamp(l["max_per_hour"], 1, 30, 6)
        if "min_gap_seconds" in l: s.limits.min_gap_seconds = clamp(l["min_gap_seconds"], 5, 600, 25)
        if "recipient_cooldown_days" in l: s.limits.recipient_cooldown_days = clamp(l["recipient_cooldown_days"], 1, 365, 30)
        n = patch.get("notify") or {}
        for k in ("leads", "sent", "problems"):
            if k in n: setattr(s.notify, k, bool(n[k]))
        a = patch.get("ai") or {}
        if "enabled" in a: s.ai.enabled = bool(a["enabled"])
        if "base_url" in a: s.ai.base_url = str(a["base_url"])[:200]
        if "model" in a: s.ai.model = str(a["model"])[:80]
        self.save()


class Secrets:
    """Bot token, AI key, local web token. 0600 file inside a 0700 directory.
    (Keychain would be stronger; see docs/KNOWN_UNVERIFIED.md.)"""

    def __init__(self, home: Path):
        self.path = home / "secrets.json"
        self.data: dict = {}
        self.reload()

    def reload(self) -> None:
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            self.data = {}

    def get(self, key: str, default: str = "") -> str:
        return self.data.get(key, default)

    def set(self, key: str, value: str) -> None:
        self.data[key] = value
        _atomic_write(self.path, json.dumps(self.data), 0o600)

    def set_tg_api(self, api_id, api_hash) -> None:
        i, h = validate_telegram_api(api_id, api_hash)
        data = dict(self.data, tg_api_id=str(i), tg_api_hash=h)
        _atomic_write(self.path, json.dumps(data), 0o600)
        self.data = data

    def web_token(self) -> str:
        t = self.get("web_token")
        if not t:
            t = _secrets.token_urlsafe(32)
            self.set("web_token", t)
        return t
