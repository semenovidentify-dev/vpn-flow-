import asyncio
import unittest

from sf.config import Settings
from sf.engine import Engine, decide
from sf.models import FloodWait, Incoming, NotSent, UnknownOutcome
from sf.store import Store

NOW = [1_800_000_000.0]


def clock():
    return NOW[0]


class FakeNotifier:
    def __init__(self):
        self.cards, self.reports, self.fail = [], [], False

    async def send_card(self, lead_id, text, buttons):
        if self.fail:
            raise RuntimeError("bot down")
        self.cards.append((lead_id, text, buttons))
        return 100 + lead_id

    async def report(self, text, kind="sent"):
        self.reports.append((kind, text))


class FakeSender:
    def __init__(self):
        self.sent, self.error = [], None

    async def send(self, contact, text):
        if self.error:
            raise self.error
        self.sent.append((contact.label(), text))
        return 5000 + len(self.sent)


def inc(msg_id, text, chat=-1001, age=20, **kw):
    return Incoming(source_id="s", source_title="Канал", chat_id=chat, msg_id=msg_id, text=text,
                    posted_at=clock() - age, received_at=clock(), **kw)


GOOD = "Нужен логотип для кофейни, бюджет 5000 руб. Писать @ivan_coffee"
GOOD2 = "Требуется сайт на Tilda для студии йоги, бюджет 30 000 руб. Контакт @yoga_owner"


class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        NOW[0] = 1_800_000_000.0
        self.settings = Settings()
        self.settings.limits.min_gap_seconds = 0
        self.settings.profile.portfolio_url = "https://t.me/example_portfolio"
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.n, self.s = FakeNotifier(), FakeSender()
        self.e = Engine(self.store, lambda: self.settings, self.n, self.s, clock=clock)
        self.e.running = True


class DecisionTable(unittest.TestCase):
    def test_table(self):
        self.assertEqual(decide("auto", "high", True, False, "")[0], "auto")
        self.assertEqual(decide("auto", "medium", True, False, "")[0], "approve")
        self.assertEqual(decide("auto", "high", True, True, "")[0], "notify")
        self.assertEqual(decide("auto", "high", False, False, "")[0], "notify")
        self.assertEqual(decide("auto", "high", True, False, "пауза")[0], "approve")
        self.assertEqual(decide("approve", "high", True, False, "")[0], "approve")
        self.assertEqual(decide("search", "high", True, False, "")[0], "notify")


class EngineTests(Base):
    async def test_not_running_ignored(self):
        self.e.running = False
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "not_running")
        self.assertEqual(self.s.sent, [])

    async def test_auto_sends_once_and_reports(self):
        self.settings.mode = "auto"
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "sent")
        self.assertEqual(len(self.s.sent), 1)
        self.assertIn("@ivan_coffee", self.s.sent[0][0])
        self.assertIn("example_portfolio", self.s.sent[0][1])
        self.assertTrue(any("✅" in t for _, t in self.n.reports))
        lead = self.store.get_lead(1)
        self.assertEqual(lead["status"], "sent")
        self.assertIsNotNone(lead["confirmed_at"])
        self.assertIsNotNone(lead["notified_at"])

    async def test_same_ad_in_second_channel_is_duplicate(self):
        self.settings.mode = "auto"
        await self.e.handle(inc(1, GOOD, chat=-1001))
        self.assertEqual(await self.e.handle(inc(77, GOOD, chat=-1002)), "duplicate")
        self.assertEqual(len(self.s.sent), 1)

    async def test_same_message_twice_is_duplicate(self):
        self.settings.mode = "auto"
        await self.e.handle(inc(1, GOOD))
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "duplicate")
        self.assertEqual(len(self.s.sent), 1)

    async def test_same_person_new_text_not_contacted_twice(self):
        self.settings.mode = "auto"
        await self.e.handle(inc(1, GOOD))
        again = "Ещё раз нужен логотип, другая компания, бюджет 7000 руб. @ivan_coffee"
        self.assertEqual(await self.e.handle(inc(2, again)), "skipped_recipient")
        self.assertEqual(len(self.s.sent), 1)

    async def test_search_mode_only_notifies(self):
        self.settings.mode = "search"
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "notified_only")
        self.assertEqual(self.s.sent, [])
        self.assertFalse(self.n.cards[0][2])  # no buttons
        self.assertNotIn("Черновик", self.n.cards[0][1])

    async def test_approve_flow_and_double_click(self):
        self.settings.mode = "approve"
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "awaiting_approval")
        self.assertTrue(self.n.cards[0][2])  # has buttons
        r = await asyncio.gather(self.e.approve(1), self.e.approve(1))
        self.assertEqual(sorted(r), ["already_handled", "sent"])
        self.assertEqual(len(self.s.sent), 1)

    async def test_skip(self):
        await self.e.handle(inc(1, GOOD))
        self.assertEqual(await self.e.skip(1), "skipped")
        self.assertEqual(await self.e.approve(1), "already_handled")
        self.assertEqual(self.s.sent, [])

    async def test_expired_in_auto_never_sent(self):
        self.settings.mode = "auto"
        self.assertEqual(await self.e.handle(inc(1, GOOD, age=3 * 3600)), "notified_only")
        self.assertEqual(self.s.sent, [])

    async def test_very_old_is_dropped_silently(self):
        self.settings.mode = "auto"
        self.assertEqual(await self.e.handle(inc(1, GOOD, age=20 * 3600)), "stale")
        self.assertEqual((self.s.sent, self.n.cards), ([], []))

    async def test_ambiguous_goes_to_approval_even_in_auto(self):
        self.settings.mode = "auto"
        t = "Нужен лендинг на Tilda. Писать @first_person или @second_person"
        self.assertEqual(await self.e.handle(inc(1, t)), "awaiting_approval")
        self.assertEqual(self.s.sent, [])

    async def test_no_contact_is_notify_only(self):
        self.settings.mode = "auto"
        t = "Нужен логотип для небольшой кофейни, срочно, бюджет 8к"
        self.assertEqual(await self.e.handle(inc(1, t)), "notified_only")
        self.assertEqual(self.s.sent, [])

    async def test_irrelevant_rejected_no_card(self):
        self.assertEqual(await self.e.handle(inc(1, "Предлагаю услуги дизайнера, портфолио @designer_x")), "rejected")
        self.assertEqual(self.n.cards, [])

    async def test_unknown_outcome_is_never_retried(self):
        self.settings.mode = "auto"
        self.s.error = UnknownOutcome()
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "uncertain")
        self.s.error = None
        again = "Снова нужен логотип, бюджет 9000 руб. @ivan_coffee"
        self.assertEqual(await self.e.handle(inc(2, again)), "skipped_recipient")
        self.assertEqual(self.s.sent, [])
        self.assertEqual(self.store.get_lead(1)["status"], "uncertain")

    async def test_timeout_is_uncertain(self):
        self.settings.mode = "auto"
        self.s.error = asyncio.TimeoutError()
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "uncertain")

    async def test_definitive_failure_releases_recipient(self):
        self.settings.mode = "auto"
        self.s.error = NotSent("пользователь не найден")
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "send_failed")
        self.s.error = None
        again = "Опять нужен логотип, бюджет 9000 руб. @ivan_coffee"
        self.assertEqual(await self.e.handle(inc(2, again)), "sent")

    async def test_retryable_failure_goes_back_to_approval(self):
        self.settings.mode = "auto"
        self.s.error = NotSent("нет сети", retryable=True)
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "not_sent_retryable")
        self.assertEqual(self.store.get_lead(1)["status"], "awaiting_approval")
        self.s.error = None
        self.assertEqual(await self.e.approve(1), "sent")

    async def test_flood_wait_pauses_auto(self):
        self.settings.mode = "auto"
        self.s.error = FloodWait(3600)
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "flood_wait")
        self.s.error = None
        self.assertEqual(await self.e.handle(inc(2, GOOD2)), "awaiting_approval")
        self.assertEqual(await self.e.approve(2), "paused")
        NOW[0] += 3700
        self.assertEqual(await self.e.approve(2), "sent")

    async def test_hourly_limit_routes_to_approval(self):
        self.settings.mode = "auto"
        self.settings.limits.max_per_hour = 1
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "sent")
        self.assertEqual(await self.e.handle(inc(2, GOOD2)), "awaiting_approval")
        self.assertEqual(len(self.s.sent), 1)

    async def test_notifier_down_does_not_block_sending_and_card_is_retried(self):
        self.settings.mode = "auto"
        self.n.fail = True
        self.assertEqual(await self.e.handle(inc(1, GOOD)), "sent")
        self.assertIsNone(self.store.get_lead(1)["notified_at"])
        self.n.fail = False
        await self.e.flush_notifications()
        self.assertEqual(len(self.n.cards), 1)
        self.assertIsNotNone(self.store.get_lead(1)["notified_at"])

    async def test_crash_during_send_becomes_uncertain_on_restart(self):
        self.settings.mode = "approve"
        await self.e.handle(inc(1, GOOD))
        self.store.transition(1, ("awaiting_approval",), "sending")  # simulate crash after this write
        await self.e.recover()
        self.assertEqual(self.store.get_lead(1)["status"], "uncertain")
        self.assertEqual(await self.e.approve(1), "already_handled")
        self.assertEqual(self.s.sent, [])

    async def test_unprocessed_new_lead_is_resumed_after_restart(self):
        self.settings.mode = "approve"
        await self.e.handle(inc(1, GOOD))
        self.store.transition(1, ("awaiting_approval",), "new")  # crashed before notify/decision
        self.n.cards.clear()
        await self.e.recover()
        self.assertEqual(self.store.get_lead(1)["status"], "awaiting_approval")
        self.assertEqual(len(self.n.cards), 1)

    async def test_ai_output_with_price_is_rejected(self):
        class Bad:
            async def refine(self, t, d):
                return "Сделаю логотип за 3000 руб, гарантирую результат!"
        self.settings.mode = "approve"
        self.settings.ai.enabled = True
        self.e.refiner = Bad()
        await self.e.handle(inc(1, GOOD))
        draft = self.store.get_lead(1)["draft"]
        self.assertNotIn("3000", draft)
        self.assertIn("Здравствуйте", draft)

    async def test_concurrent_hourly_limit_enforced_at_send(self):
        self.settings.mode = "auto"
        self.settings.limits.max_per_hour = 1
        entered, release = asyncio.Event(), asyncio.Event()
        original = self.s.send
        async def hold(contact,text):
            entered.set()
            await release.wait()
            return await original(contact,text)
        self.s.send=hold
        a=asyncio.create_task(self.e.handle(inc(1,GOOD)))
        await asyncio.wait_for(entered.wait(),1)
        b=asyncio.create_task(self.e.handle(inc(2,GOOD2)))
        await asyncio.sleep(0)
        release.set()
        await asyncio.gather(a,b)
        self.assertEqual(len(self.s.sent),1)
        self.assertEqual(self.store.get_lead(2)["status"],"awaiting_approval")

    async def test_flood_pause_before_next_queued_request(self):
        self.settings.mode="auto"
        entered,release=asyncio.Event(),asyncio.Event()
        calls=[]
        async def flood(contact,text):
            calls.append(contact.label())
            entered.set()
            await release.wait()
            raise FloodWait(3600)
        self.s.send=flood
        a=asyncio.create_task(self.e.handle(inc(1,GOOD)))
        await asyncio.wait_for(entered.wait(),1)
        b=asyncio.create_task(self.e.handle(inc(2,GOOD2)))
        await asyncio.sleep(0)
        release.set()
        await asyncio.gather(a,b)
        self.assertEqual(len(calls),1)
        self.assertEqual(self.store.get_lead(2)["status"],"awaiting_approval")

    async def test_stop_prevents_queued_send(self):
        self.settings.mode="auto"
        entered,release=asyncio.Event(),asyncio.Event()
        original=self.s.send
        async def hold(contact,text):
            entered.set()
            await release.wait()
            return await original(contact,text)
        self.s.send=hold
        a=asyncio.create_task(self.e.handle(inc(1,GOOD)))
        await asyncio.wait_for(entered.wait(),1)
        b=asyncio.create_task(self.e.handle(inc(2,GOOD2)))
        await asyncio.sleep(0)
        self.e.running=False
        release.set()
        await asyncio.gather(a,b)
        self.assertEqual(len(self.s.sent),1)
        self.assertEqual(self.store.get_lead(2)["status"],"awaiting_approval")
        self.assertEqual(await self.e.approve(2),"paused")

    async def test_auto_does_not_wait_for_card(self):
        self.settings.mode="auto"
        original=self.n.send_card
        async def check(lead_id,text,buttons):
            self.assertEqual(len(self.s.sent),1)
            return await original(lead_id,text,buttons)
        self.n.send_card=check
        self.assertEqual(await self.e.handle(inc(1,GOOD)),"sent")
        self.assertEqual(len(self.n.cards),1)

    async def test_search_mode_blocks_old_approval(self):
        self.settings.mode="approve"
        await self.e.handle(inc(1,GOOD))
        self.settings.mode="search"
        self.assertEqual(await self.e.approve(1),"paused")
        self.assertEqual(self.s.sent,[])

    async def test_recovered_auto_draft_requires_review(self):
        self.settings.mode = "approve"
        await self.e.handle(inc(1, GOOD))
        self.store.transition(1, ("awaiting_approval",), "new")
        self.settings.mode = "auto"
        await self.e.recover()
        self.assertEqual(self.store.get_lead(1)["status"], "awaiting_approval")
        self.assertEqual(self.s.sent, [])

    async def test_stopped_recovery_preserves_pending(self):
        await self.e.handle(inc(1, GOOD))
        self.store.transition(1, ("awaiting_approval",), "new")
        self.e.running = False
        await self.e.recover()
        self.assertEqual(self.store.get_lead(1)["status"], "new")
        self.assertEqual(self.s.sent, [])

    async def test_latency_timestamps_recorded(self):
        self.settings.mode = "auto"
        await self.e.handle(inc(1, GOOD))
        row = self.store.latency_rows()[0]
        for k in ("posted_at", "received_at", "analyzed_at", "notified_at", "sent_at", "confirmed_at"):
            self.assertIsNotNone(row[k], k)


if __name__ == "__main__":
    unittest.main()
