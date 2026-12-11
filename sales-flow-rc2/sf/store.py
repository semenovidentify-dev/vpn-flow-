"""SQLite storage: dedupe, state machine of leads, recipient reservations,
per-chat progress, latency timestamps. Synchronous on purpose: every call is a
sub-millisecond local write and the whole app runs on one event loop."""
from __future__ import annotations

import json
import sqlite3
import threading
import time

LEAD_COLS = {
    "source_id", "source_title", "text", "link", "services", "confidence", "contact_json",
    "draft", "status", "note", "posted_at", "received_at", "analyzed_at", "notified_at",
    "sent_at", "confirmed_at", "sent_msg_id", "bot_msg_id", "expired", "budget",
    "notify_tries", "created_at",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dedupe_key TEXT NOT NULL UNIQUE,
  chat_id INTEGER NOT NULL, msg_id INTEGER NOT NULL,
  source_id TEXT, source_title TEXT, text TEXT, link TEXT, services TEXT, confidence TEXT,
  contact_json TEXT, draft TEXT, status TEXT NOT NULL, note TEXT,
  posted_at REAL, received_at REAL, analyzed_at REAL, notified_at REAL, sent_at REAL, confirmed_at REAL,
  sent_msg_id INTEGER, bot_msg_id INTEGER, expired INTEGER DEFAULT 0, budget INTEGER DEFAULT 0,
  notify_tries INTEGER DEFAULT 0, created_at REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS leads_chat_msg ON leads(chat_id, msg_id);
CREATE INDEX IF NOT EXISTS leads_status ON leads(status);
CREATE TABLE IF NOT EXISTS recipients(key TEXT PRIMARY KEY, lead_id INTEGER, reserved_at REAL);
CREATE TABLE IF NOT EXISTS progress(chat_id INTEGER PRIMARY KEY, last_msg_id INTEGER);
CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, detail TEXT);
"""

TERMINAL = ("rejected", "stale", "skipped", "sent", "failed", "uncertain", "notified")


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        if path != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    # ---- leads
    def claim_lead(self, key: str, chat_id: int, msg_id: int, fields: dict) -> int | None:
        """Insert a new lead. None = duplicate (same key, or same chat message)."""
        cols = {k: v for k, v in fields.items() if k in LEAD_COLS}
        names = ["dedupe_key", "chat_id", "msg_id"] + list(cols)
        sql = f"INSERT INTO leads({','.join(names)}) VALUES ({','.join('?' * len(names))})"
        with self.lock:
            try:
                cur = self.db.execute(sql, [key, chat_id, msg_id] + list(cols.values()))
            except sqlite3.IntegrityError:
                return None
            return cur.lastrowid

    def seen_message(self, chat_id: int, msg_id: int) -> bool:
        with self.lock:
            return self.db.execute("SELECT 1 FROM leads WHERE chat_id=? AND msg_id=?",
                                   (chat_id, msg_id)).fetchone() is not None

    def update_lead(self, lead_id: int, **fields) -> None:
        cols = {k: v for k, v in fields.items() if k in LEAD_COLS}
        if not cols:
            return
        sql = f"UPDATE leads SET {','.join(k + '=?' for k in cols)} WHERE id=?"
        with self.lock:
            self.db.execute(sql, list(cols.values()) + [lead_id])

    def transition(self, lead_id: int, from_statuses: tuple, to: str, note: str | None = None) -> bool:
        """Atomic compare-and-set of the status. Guards against double clicks and races."""
        q = ",".join("?" * len(from_statuses))
        with self.lock:
            cur = self.db.execute(
                f"UPDATE leads SET status=?, note=COALESCE(?, note) WHERE id=? AND status IN ({q})",
                [to, note, lead_id, *from_statuses])
            return cur.rowcount == 1

    def get_lead(self, lead_id: int) -> dict | None:
        with self.lock:
            r = self.db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        return dict(r) if r else None

    def pending_new(self, since: float) -> list[int]:
        with self.lock:
            rows = self.db.execute("SELECT id FROM leads WHERE status='new' AND created_at>=? ORDER BY id",
                                   (since,)).fetchall()
        return [r["id"] for r in rows]

    def recover_interrupted(self) -> list[int]:
        """'sending' at startup = process died mid-send -> outcome unknown, never auto-retry."""
        with self.lock:
            ids = [r["id"] for r in self.db.execute("SELECT id FROM leads WHERE status='sending'")]
            for i in ids:
                self.db.execute("UPDATE leads SET status='uncertain', note=? WHERE id=?",
                                ("отправка прервана перезапуском — проверьте вручную", i))
        return ids

    def unnotified(self, limit: int = 20) -> list[int]:
        with self.lock:
            rows = self.db.execute(
                "SELECT id FROM leads WHERE notified_at IS NULL AND notify_tries<5 AND status IN "
                "('notified','awaiting_approval','sent','uncertain','failed','skipped') ORDER BY id LIMIT ?",
                (limit,)).fetchall()
        return [r["id"] for r in rows]

    # ---- recipients
    def reserve_recipient(self, keys: list[str], lead_id: int, cooldown_s: float, now: float) -> bool:
        if not keys:
            return False
        q = ",".join("?" * len(keys))
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("DELETE FROM recipients WHERE reserved_at<?", (now - cooldown_s,))
                row = self.db.execute(
                    f"SELECT 1 FROM recipients WHERE key IN ({q}) AND lead_id!=?", [*keys, lead_id]).fetchone()
                if row:
                    self.db.execute("ROLLBACK")
                    return False
                for k in keys:
                    self.db.execute("INSERT OR REPLACE INTO recipients(key,lead_id,reserved_at) VALUES(?,?,?)",
                                    (k, lead_id, now))
                self.db.execute("COMMIT")
                return True
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def release_recipient(self, lead_id: int) -> None:
        with self.lock:
            self.db.execute("DELETE FROM recipients WHERE lead_id=?", (lead_id,))

    # ---- progress / kv
    def get_progress(self, chat_id: int) -> int | None:
        with self.lock:
            r = self.db.execute("SELECT last_msg_id FROM progress WHERE chat_id=?", (chat_id,)).fetchone()
        return r["last_msg_id"] if r else None

    def set_progress(self, chat_id: int, msg_id: int) -> None:
        with self.lock:
            self.db.execute(
                "INSERT INTO progress(chat_id,last_msg_id) VALUES(?,?) "
                "ON CONFLICT(chat_id) DO UPDATE SET last_msg_id=MAX(last_msg_id, excluded.last_msg_id)",
                (chat_id, msg_id))

    def get_recovery(self, chat_id: int) -> int | None:
        value = self.get_kv(f"recovery_cursor:{chat_id}")
        return int(value) if value else None

    def set_recovery(self, chat_id: int, msg_id: int) -> None:
        with self.lock:
            self.db.execute(
                "INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET "
                "value=CAST(MAX(CAST(value AS INTEGER),CAST(excluded.value AS INTEGER)) AS TEXT)",
                (f"recovery_cursor:{chat_id}", str(msg_id)))

    def get_kv(self, key: str, default: str = "") -> str:
        with self.lock:
            r = self.db.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_kv(self, key: str, value: str) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv(key,value) VALUES(?,?)", (key, value))

    # ---- stats
    def count_sent_since(self, ts: float) -> int:
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) c FROM leads WHERE sent_at IS NOT NULL AND sent_at>=? "
                "AND status IN ('sent','uncertain','sending')", (ts,)).fetchone()["c"]

    def last_sent_at(self) -> float:
        with self.lock:
            r = self.db.execute("SELECT MAX(sent_at) m FROM leads").fetchone()
        return r["m"] or 0.0

    def counts(self, since: float = 0.0) -> dict:
        with self.lock:
            found = self.db.execute(
                "SELECT COUNT(*) c FROM leads WHERE created_at>=? AND status NOT IN ('rejected','stale')",
                (since,)).fetchone()["c"]
            sent = self.db.execute("SELECT COUNT(*) c FROM leads WHERE created_at>=? AND status='sent'",
                                   (since,)).fetchone()["c"]
            pending = self.db.execute("SELECT COUNT(*) c FROM leads WHERE status='awaiting_approval'").fetchone()["c"]
        return {"found": found, "sent": sent, "pending": pending}

    def latency_rows(self, limit: int = 300) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT posted_at,received_at,analyzed_at,notified_at,sent_at,confirmed_at FROM leads "
                "WHERE received_at IS NOT NULL AND status NOT IN ('rejected','stale') ORDER BY id DESC LIMIT ?",
                (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---- events / maintenance
    def log_event(self, kind: str, detail: str = "") -> None:
        with self.lock:
            self.db.execute("INSERT INTO events(ts,kind,detail) VALUES(?,?,?)", (time.time(), kind, detail[:500]))
            self.db.execute("DELETE FROM events WHERE id < (SELECT MAX(id)-500 FROM events)")

    def recent_events(self, n: int = 50) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT ts,kind,detail FROM events ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return [dict(r) for r in rows]

    def prune(self, days: int = 90) -> None:
        cutoff = time.time() - days * 86400
        with self.lock:
            self.db.execute("DELETE FROM leads WHERE created_at<? AND status IN "
                            "('rejected','stale','skipped','sent','failed','notified')", (cutoff,))

    def close(self) -> None:
        with self.lock:
            self.db.close()
