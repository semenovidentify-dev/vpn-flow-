"""Shared data types. No I/O in this module."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

SERVICE_LABELS = {
    "logo": "Логотип",
    "branding": "Брендинг и фирменный стиль",
    "web": "Сайт или лендинг",
    "presentation": "Презентация",
    "ads": "Рекламные материалы",
    "social": "Дизайн для соцсетей",
    "marketing": "Маркетинг",
    "packaging": "Упаковка",
    "design": "Графический дизайн",
    "ai": "Нейросети",
    "automation": "Автоматизация",
    "tools": "Цифровые инструменты",
}
ALL_SERVICE_KEYS = list(SERVICE_LABELS)


@dataclass
class Contact:
    kind: str = "none"  # "username" | "user" | "none"
    username: str = ""
    user_id: int = 0
    access_hash: int = 0
    ambiguous: bool = False  # several different contacts in one post

    def usable(self) -> bool:
        return self.kind in ("username", "user")

    def keys(self) -> list[str]:
        """Identity keys: one person must be contacted only once."""
        out = []
        if self.username:
            out.append("u:" + self.username.lower())
        if self.user_id:
            out.append(f"id:{self.user_id}")
        return out

    def label(self) -> str:
        if self.username:
            return "@" + self.username
        if self.user_id:
            return f"id {self.user_id}"
        return "нет контакта"

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @staticmethod
    def from_json(s: str | None) -> "Contact":
        if not s:
            return Contact()
        d = json.loads(s)
        return Contact(**{k: d[k] for k in Contact.__dataclass_fields__ if k in d})


@dataclass
class Incoming:
    source_id: str
    source_title: str
    chat_id: int
    msg_id: int
    text: str
    posted_at: float            # Telegram message date (epoch)
    received_at: float          # when this process received the update
    links: list = field(default_factory=list)  # hidden text-link URLs
    author_user_id: int = 0     # real user who wrote it (groups); 0 for channel posts
    author_access_hash: int = 0
    author_username: str = ""
    channel_username: str = ""
    link: str = ""


@dataclass
class Verdict:
    relevant: bool = False
    reason: str = ""            # why rejected (human-readable, Russian)
    confidence: str = "low"     # high | medium | low
    services: list = field(default_factory=list)
    contact: Contact = field(default_factory=Contact)
    budget: int | None = None
    expired: bool = False
    reasons: list = field(default_factory=list)


class SendError(Exception):
    pass


class NotSent(SendError):
    """Definitely nothing was delivered."""

    def __init__(self, reason: str, retryable: bool = False):
        super().__init__(reason)
        self.reason = reason
        self.retryable = retryable  # e.g. no network: owner may retry by button


class FloodWait(NotSent):
    """Telegram limits sending; auto mode must pause."""

    def __init__(self, seconds: int):
        super().__init__(f"Telegram ограничил отправку на {seconds} с", retryable=False)
        self.seconds = seconds


class UnknownOutcome(SendError):
    """Request may or may not have reached Telegram. Never auto-retry."""
