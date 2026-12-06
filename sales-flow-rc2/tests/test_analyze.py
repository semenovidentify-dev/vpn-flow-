import time
import unittest

from sf import analyze as A
from sf.config import Filters
from sf.models import Incoming

NOW = 1_800_000_000.0


def inc(text, age_s=30, **kw):
    d = dict(source_id="s1", source_title="Канал", chat_id=-1001, msg_id=1, text=text,
             posted_at=NOW - age_s, received_at=NOW)
    d.update(kw)
    return Incoming(**d)


class AnalyzeTests(unittest.TestCase):
    def run_(self, text, f=None, **kw):
        return A.analyze(inc(text, **kw), f or Filters(), NOW)

    def test_clean_order_is_high_confidence(self):
        v = self.run_("Нужен логотип для кофейни, бюджет 5000 руб. Писать @ivan_coffee")
        self.assertTrue(v.relevant)
        self.assertEqual(v.confidence, "high")
        self.assertEqual(v.contact.username, "ivan_coffee")
        self.assertEqual(v.budget, 5000)
        self.assertIn("logo", v.services)

    def test_competitor_ad_rejected(self):
        v = self.run_("Предлагаю услуги дизайнера: логотипы, сайты. Моё портфолио в профиле, пишите @designer_x")
        self.assertFalse(v.relevant)

    def test_ищу_заказы_is_provider(self):
        self.assertFalse(self.run_("Ищу заказы на логотипы и сайты, опыт 5 лет @designer_x").relevant)

    def test_interior_design_is_offtopic(self):
        self.assertFalse(self.run_("Нужен дизайн интерьера квартиры, писать @owner_flat").relevant)

    def test_exchange_rejected(self):
        self.assertFalse(self.run_("Нужен сайт на Tilda, подробности на fl.ru/projects/123").relevant)

    def test_wordpress_excluded(self):
        self.assertFalse(self.run_("Нужен сайт на WordPress для кофейни. Писать @ivan_coffee").relevant)

    def test_marketplace_cards_excluded(self):
        for text in ("Нужен дизайн карточек для маркетплейса Wildberries, писать @ivan_coffee",
                     "Ищу дизайнера карточек товаров для Ozon @ivan_coffee",
                     "Для Wildberries нужны карточки с инфографикой @ivan_coffee"):
            with self.subTest(text=text):
                self.assertFalse(self.run_(text).relevant)

    def test_marketplace_branding_not_excluded(self):
        self.assertTrue(self.run_("Нужен логотип для магазина на Ozon. Писать @ivan_coffee").relevant)

    def test_contest_rejected(self):
        self.assertFalse(self.run_("Конкурс на лучший логотип, победитель получит приз. Нужен логотип").relevant)

    def test_spam_rejected(self):
        self.assertFalse(self.run_("Нужен сайт? Лучше заработок без вложений, казино бонусы @spam_user").relevant)

    def test_two_contacts_goes_to_medium(self):
        v = self.run_("Нужен лендинг на Tilda. Писать @first_person или @second_person")
        self.assertTrue(v.relevant)
        self.assertTrue(v.contact.ambiguous)
        self.assertEqual(v.confidence, "medium")

    def test_expired_is_not_high(self):
        v = self.run_("Нужна презентация для питча, до 15к. @startup_guy", age_s=3 * 3600)
        self.assertTrue(v.relevant)
        self.assertTrue(v.expired)
        self.assertNotEqual(v.confidence, "high")
        self.assertEqual(v.budget, 15000)

    def test_min_budget(self):
        v = self.run_("Нужен логотип, бюджет 5000 руб @ivan_coffee", f=Filters(min_budget=20000))
        self.assertFalse(v.relevant)

    def test_unknown_budget_blocked_when_configured(self):
        f = Filters(min_budget=20000, allow_unknown_budget=False)
        self.assertFalse(self.run_("Нужен логотип для кофейни @ivan_coffee", f=f).relevant)

    def test_stop_word(self):
        self.assertFalse(self.run_("Нужен логотип бесплатно, за портфолио @free_guy").relevant)

    def test_no_contact_is_low_and_unusable(self):
        v = self.run_("Нужен логотип для небольшой кофейни, срочно, бюджет 8к")
        self.assertTrue(v.relevant)
        self.assertFalse(v.contact.usable())
        self.assertEqual(v.confidence, "low")

    def test_group_sender_becomes_contact(self):
        v = A.analyze(inc("Ищу дизайнера для логотипа, бюджет 10 000 ₽", author_user_id=42,
                          author_access_hash=7, author_username="buyer_one"), Filters(), NOW)
        self.assertEqual(v.contact.kind, "user")
        self.assertEqual(v.contact.user_id, 42)
        self.assertEqual(v.confidence, "high")
        self.assertEqual(v.budget, 10000)

    def test_own_channel_username_is_not_a_contact(self):
        v = A.analyze(inc("Нужен логотип. Подписывайтесь @orders_channel", channel_username="orders_channel"),
                      Filters(), NOW)
        self.assertFalse(v.contact.usable())

    def test_bot_contact_not_usable(self):
        v = self.run_("Нужен логотип, заявки через @orders_helper_bot")
        self.assertTrue(v.relevant)
        self.assertFalse(v.contact.usable())

    def test_disabled_service_ignored(self):
        v = self.run_("Нужен логотип для кофейни @ivan_coffee", f=Filters(services=["web"]))
        self.assertFalse(v.relevant)

    def test_dedupe_key_same_ad_two_channels(self):
        c1 = A.analyze(inc("Нужен логотип для кофейни @ivan_coffee"), Filters(), NOW).contact
        c2 = A.analyze(inc("Нужен логотип для кофейни @IVAN_COFFEE https://t.me/x/1"), Filters(), NOW).contact
        k1 = A.dedupe_key("Нужен логотип для кофейни @ivan_coffee", c1)
        k2 = A.dedupe_key("нужен логотип для кофейни @IVAN_COFFEE https://t.me/x/1", c2)
        self.assertEqual(k1, k2)

    def test_budget_parsing(self):
        self.assertEqual(A.parse_budget("бюджет 3-5к"), 5000)
        self.assertEqual(A.parse_budget("оплата 12 000 руб"), 12000)
        self.assertEqual(A.parse_budget("до 20 тыс."), 20000)
        self.assertIsNone(A.parse_budget("позвоните 89991234567"))
        self.assertIsNone(A.parse_budget("5 разных вариантов"))


if __name__ == "__main__":
    unittest.main()
