"""The pipeline: message -> dedupe -> analyze -> decide -> notify -> (send) -> confirm.

Safety properties enforced here (and covered by tests/test_engine.py):
  * one lead is processed once; the same ad from several sources is one lead;
  * one person is contacted once per cooldown (recipient reservation);
  * status 'sending' is written BEFORE the network call; after a crash it becomes
    'uncertain' and is never retried automatically;
  * unknown outcome (timeout etc.) -> 'uncertain', never retried;
  * approval is an atomic compare-and-set, so double clicks cannot double-send;
  * anything unclear goes to approval, not to auto-send.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from . import analyze as A
from . import respond as R
from .models import SERVICE_LABELS, Contact, FloodWait, Incoming, NotSent

log = logging.getLogger("sf.engine")

STALE_DROP_S = 12 * 3600
SEND_TIMEOUT_S = 30
AI_TIMEOUT_S = 8


def decide(mode: str, confidence: str, usable: bool, expired: bool, paused: str) -> tuple[str, str]:
    """Pure decision table -> ('notify' | 'approve' | 'auto', note)."""
    if not usable:
        return "notify", "нет прямого контакта — откликнитесь вручную"
    if expired:
        return "notify", "заявка устарела — отклик автоматически не отправлялся"
    if mode == "search":
        return "notify", ""
    if mode == "approve":
        return "approve", ""
    if confidence != "high":
        return "approve", "нужна ваша проверка: система не полностью уверена"
    if paused:
        return "approve", paused
    return "auto", ""


def _age_text(seconds: float) -> str:
    s = max(0, int(seconds))
    if s < 90: return f"{s} с назад"
    if s < 5400: return f"{s // 60} мин назад"
    return f"{s // 3600} ч назад"


def render_card(lead: dict, note: str, now: float) -> str:
    services = ", ".join(SERVICE_LABELS.get(k, k) for k in json.loads(lead.get("services") or "[]"))
    contact = Contact.from_json(lead.get("contact_json"))
    age = _age_text(now - lead["posted_at"]) if lead.get("posted_at") else ""
    lines = [f"Новый заказ — {services}", " · ".join(x for x in (lead.get("source_title"), age) if x), "",
             (lead.get("text") or "")[:700], "", f"Контакт: {contact.label()}"]
    if lead.get("budget"):
        lines.append("Бюджет: " + f"{lead['budget']:,}".replace(",", " ") + " ₽")
    if lead.get("link"):
        lines.append(lead["link"])
    if lead.get("draft"):
        lines += ["", "Черновик отклика:", lead["draft"]]
    if note:
        lines += ["", note]
    return "\n".join(lines)


class Engine:
    def __init__(self, store, get_settings, notifier, sender, refiner=None, clock=time.time):
        self.store, self.get_settings = store, get_settings
        self.notifier, self.sender, self.refiner, self.clock = notifier, sender, refiner, clock
        self.running = False
        self._send_lock = asyncio.Lock()

    # ------------------------------------------------------------ entry points
    async def handle(self, inc: Incoming) -> str:
        if not self.running:
            return "not_running"
        if self.store.seen_message(inc.chat_id, inc.msg_id):
            return "duplicate"
        s = self.get_settings()
        now = self.clock()
        v = A.analyze(inc, s.filters, now)
        analyzed = self.clock()
        age = now - inc.posted_at if inc.posted_at else 0
        status = "new" if v.relevant else "rejected"
        if v.relevant and age > STALE_DROP_S:
            status = "stale"
        lead_id = self.store.claim_lead(A.dedupe_key(inc.text, v.contact), inc.chat_id, inc.msg_id, dict(
            source_id=inc.source_id, source_title=inc.source_title, text=(inc.text or "")[:2000],
            link=inc.link, services=json.dumps(v.services), confidence=v.confidence,
            contact_json=v.contact.to_json(), status=status, note="" if v.relevant else v.reason,
            posted_at=inc.posted_at, received_at=inc.received_at, analyzed_at=analyzed,
            expired=int(v.expired), budget=v.budget or 0, created_at=now))
        self.store.set_progress(inc.chat_id, inc.msg_id)
        if lead_id is None:
            return "duplicate"
        if status in ("rejected", "stale"):
            return status
        return await self._proceed(lead_id)

    async def approve(self, lead_id: int) -> str:
        if not self.running or self.get_settings().mode == "search":
            return "paused"
        paused = self._pause_reason(self.clock())
        if paused:
            return "paused"
        if not self.store.transition(lead_id, ("awaiting_approval",), "sending"):
            return "already_handled"
        return await self._do_send(lead_id)

    async def skip(self, lead_id: int) -> str:
        ok = self.store.transition(lead_id, ("awaiting_approval", "new"), "skipped", "пропущено вручную")
        return "skipped" if ok else "already_handled"

    def reconcile_startup(self) -> list[int]:
        """Repair persisted in-flight states before accepting any new work."""
        return self.store.recover_interrupted()

    async def recover_pending(self, interrupted) -> None:
        for lid in interrupted:
            await self._report(f"⚠️ Отправка заявки №{lid} была прервана перезапуском. "
                               "Проверьте переписку вручную — повторно автоматически не отправляю.", "problems")
        for lid in self.store.pending_new(self.clock() - STALE_DROP_S):
            if not self.running:
                break
            await self._proceed(lid, force_review=True)

    async def recover(self) -> None:
        await self.recover_pending(self.reconcile_startup())

    async def flush_notifications(self) -> None:
        for lid in self.store.unnotified():
            await self._card(lid, buttons=self.store.get_lead(lid)["status"] == "awaiting_approval")

    # ------------------------------------------------------------ internals
    def _pause_reason(self, now: float) -> str:
        until = float(self.store.get_kv("auto_paused_until", "0") or 0)
        if now < until:
            return "Telegram ограничил отправку сообщений, автоотправка приостановлена до " + \
                   time.strftime("%H:%M", time.localtime(until))
        return ""

    def _rate_ok(self, limits, now: float) -> bool:
        return self.store.count_sent_since(now - 3600) < limits.max_per_hour

    async def _draft(self, lead: dict, contact: Contact, s) -> str:
        services = json.loads(lead["services"] or "[]")
        draft = R.compose(s.profile, services, contact)
        if self.refiner and s.ai.enabled:
            try:
                better = await asyncio.wait_for(self.refiner.refine(lead["text"], draft), AI_TIMEOUT_S)
                if R.validate_ai(better):
                    return better
                self.store.log_event("ai_rejected", "ответ ИИ не прошёл проверку")
            except Exception as e:  # AI is optional: never block the pipeline
                self.store.log_event("ai_error", type(e).__name__)
        return draft

    async def _proceed(self, lead_id: int, force_review=False) -> str:
        lead = self.store.get_lead(lead_id)
        s = self.get_settings()
        contact = Contact.from_json(lead["contact_json"])
        now = self.clock()
        decision, note = decide(s.mode, lead["confidence"], contact.usable(), bool(lead["expired"]),
                                self._pause_reason(now))
        if decision == "auto" and force_review:
            decision, note = "approve", "Восстановлено после перезапуска — требуется подтверждение"
        if decision == "auto" and not self._rate_ok(s.limits, now):
            decision, note = "approve", f"лимит {s.limits.max_per_hour} откликов в час исчерпан"
        if contact.usable() and s.mode != "search" and not lead["expired"]:
            self.store.update_lead(lead_id, draft=await self._draft(lead, contact, s))

        if decision == "notify":
            self.store.transition(lead_id, ("new",), "notified", note)
            if s.notify.leads:
                await self._card(lead_id, buttons=False, note=note)
            else:
                self.store.update_lead(lead_id, notified_at=self.clock())
            return "notified_only"
        if decision == "approve":
            self.store.transition(lead_id, ("new",), "awaiting_approval", note)
            await self._card(lead_id, buttons=True, note=note)
            return "awaiting_approval"
        if not self.store.transition(lead_id, ("new",), "sending"):
            return "already_handled"
        result = await self._do_send(lead_id, automatic=True)
        # Notification is not a prerequisite for the actual send. Publish the
        # final state only, and leave failed cards to the existing retry worker.
        latest = self.store.get_lead(lead_id)
        if latest.get("notified_at") is None and not latest.get("notify_tries"):
            await self._card(lead_id, buttons=latest["status"] == "awaiting_approval",
                             note={"sent":"Отклик отправлен", "uncertain":"Проверьте доставку вручную",
                                   "skipped":"Повторный отклик не отправлен"}.get(latest["status"],""))
        return result

    def _send_guard(self, lead, automatic):
        s = self.get_settings()
        if not self.running or s.mode == "search":
            raise NotSent("Мониторинг остановлен или включён только поиск", retryable=True)
        paused = self._pause_reason(self.clock())
        if paused:
            raise NotSent(paused, retryable=True)
        if not self._rate_ok(s.limits, self.clock()):
            raise NotSent("Достигнут часовой лимит откликов", retryable=True)
        if automatic and (s.mode != "auto" or lead.get("expired")
                          or self.clock() - (lead.get("posted_at") or 0) > s.filters.max_age_minutes * 60):
            raise NotSent("Режим изменился или заявка устарела; требуется ручная проверка", retryable=True)
        return s

    async def _do_send(self, lead_id: int, automatic=False) -> str:
        lead = self.store.get_lead(lead_id)
        contact = Contact.from_json(lead["contact_json"])
        s = self.get_settings()
        text = lead.get("draft") or ""
        if not text or not contact.usable():
            self.store.transition(lead_id, ("sending",), "failed", "нет текста отклика или контакта")
            return "send_failed"
        if not self.store.reserve_recipient(contact.keys(), lead_id,
                                            s.limits.recipient_cooldown_days * 86400, self.clock()):
            self.store.transition(lead_id, ("sending",), "skipped", "уже писали этому человеку")
            await self._report(f"ℹ️ {contact.label()}: уже писали, повторный отклик не отправлен.", "sent")
            return "skipped_recipient"
        try:
            async with self._send_lock:
                current = self._send_guard(lead, automatic)
                wait = current.limits.min_gap_seconds - (self.clock() - self.store.last_sent_at())
                if wait > 0:
                    await asyncio.sleep(wait)
                self._send_guard(lead, automatic)
                self.store.update_lead(lead_id, sent_at=self.clock())  # persisted before the network call
                try:
                    msg_id = await asyncio.wait_for(self.sender.send(contact, text), SEND_TIMEOUT_S)
                except FloodWait as e:
                    # Persist the pause BEFORE releasing the send lock.
                    old_pause = float(self.store.get_kv("auto_paused_until", "0") or 0)
                    self.store.set_kv("auto_paused_until", str(max(old_pause,self.clock()+max(e.seconds,900))))
                    raise
                confirmed = self.clock()
                # Persist final success before the next queued sender evaluates limits.
                self.store.update_lead(lead_id, confirmed_at=confirmed, sent_msg_id=msg_id)
                self.store.transition(lead_id, ("sending",), "sent")
        except FloodWait as e:
            self.store.release_recipient(lead_id)
            self.store.transition(lead_id, ("sending",), "awaiting_approval", e.reason)
            await self._report(f"⚠️ {e.reason}. Автоотправка приостановлена.", "problems")
            await self._card(lead_id, buttons=True, note=e.reason)
            return "flood_wait"
        except NotSent as e:
            self.store.release_recipient(lead_id)
            if e.retryable:
                self.store.transition(lead_id, ("sending",), "awaiting_approval", f"не отправлено: {e.reason}")
                await self._card(lead_id, buttons=True, note=f"Не удалось отправить: {e.reason}. Можно повторить.")
                return "not_sent_retryable"
            self.store.transition(lead_id, ("sending",), "failed", e.reason)
            await self._report(f"❌ {contact.label()}: не отправлено — {e.reason}", "sent")
            return "send_failed"
        except Exception as e:  # includes UnknownOutcome and timeouts: keep the reservation!
            self.store.transition(lead_id, ("sending",), "uncertain", type(e).__name__)
            await self._report(f"⚠️ {contact.label()}: неизвестно, дошло ли сообщение ({type(e).__name__}). "
                               "Проверьте вручную — повторно не отправляю.", "problems")
            return "uncertain"
        took = confirmed - (lead.get("posted_at") or confirmed)
        await self._report(f"✅ Отклик отправлен: {contact.label()} (сообщение №{msg_id}, "
                           f"через {int(took)} с после публикации)", "sent")
        return "sent"

    async def _card(self, lead_id: int, buttons: bool, note: str = "") -> None:
        lead = self.store.get_lead(lead_id)
        try:
            text = render_card(lead, note or lead.get("note") or "", self.clock())
            ref = await asyncio.wait_for(self.notifier.send_card(lead_id, text, buttons), 15)
            self.store.update_lead(lead_id, notified_at=self.clock(), bot_msg_id=ref)
        except Exception as e:
            self.store.update_lead(lead_id, notify_tries=(lead.get("notify_tries") or 0) + 1)
            self.store.log_event("notify_error", type(e).__name__)

    async def _report(self, text: str, kind: str) -> None:
        try:
            await asyncio.wait_for(self.notifier.report(text, kind), 15)
        except Exception as e:
            self.store.log_event("report_error", type(e).__name__)
