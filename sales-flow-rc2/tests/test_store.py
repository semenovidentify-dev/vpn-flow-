import unittest

from sf.config import Settings, SettingsManager, settings_from_dict
from sf.respond import compose, validate_ai
from sf.config import Profile
from sf.store import Store
import dataclasses
import tempfile
from pathlib import Path


class StoreTests(unittest.TestCase):
    def test_unique_chat_message_and_key(self):
        s = Store(":memory:")
        self.addCleanup(s.close)
        self.assertEqual(s.claim_lead("k1", 1, 10, {"status": "new", "created_at": 1.0}), 1)
        self.assertIsNone(s.claim_lead("k1", 1, 11, {"status": "new"}))   # same key
        self.assertIsNone(s.claim_lead("k2", 1, 10, {"status": "new"}))   # same chat+msg
        self.assertEqual(s.claim_lead("k2", 1, 12, {"status": "new", "created_at": 1.0}), 2)

    def test_reserve_recipient_atomic_and_cooldown(self):
        s = Store(":memory:")
        self.addCleanup(s.close)
        self.assertTrue(s.reserve_recipient(["u:a", "id:1"], 1, 100, 1000.0))
        self.assertFalse(s.reserve_recipient(["id:1"], 2, 100, 1050.0))     # same person by id
        self.assertFalse(s.reserve_recipient(["u:a"], 3, 100, 1050.0))      # same person by name
        self.assertTrue(s.reserve_recipient(["u:a"], 4, 100, 1200.0))       # cooldown passed
        s.release_recipient(4)
        self.assertTrue(s.reserve_recipient(["u:a"], 5, 100, 1201.0))

    def test_progress_only_moves_forward(self):
        s = Store(":memory:")
        self.addCleanup(s.close)
        s.set_progress(5, 100); s.set_progress(5, 50)
        self.assertEqual(s.get_progress(5), 100)
        self.assertIsNone(s.get_progress(6))

    def test_persistent_file_survives_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "x.db")
            s = Store(p); s.claim_lead("k", 1, 1, {"status": "sent", "created_at": 1.0}); s.close()
            s2 = Store(p)
            try:
                self.assertIsNone(s2.claim_lead("k", 1, 2, {"status": "new"}))
            finally:
                s2.close()


class ConfigTests(unittest.TestCase):
    def test_roundtrip_and_unknown_keys(self):
        with tempfile.TemporaryDirectory() as d:
            m = SettingsManager(Path(d))
            m.update_from_ui({"profile": {"name": "Имя"}, "limits": {"max_per_hour": 9999}, "evil": 1})
            self.assertEqual(m.settings.limits.max_per_hour, 30)  # clamped
            m2 = SettingsManager(Path(d))
            self.assertEqual(m2.settings.profile.name, "Имя")
            self.assertEqual(oct((Path(d) / "settings.json").stat().st_mode & 0o777), "0o600")

    def test_corrupt_settings_do_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "settings.json").write_text("{broken", encoding="utf-8")
            self.assertEqual(SettingsManager(Path(d)).settings.mode, "approve")

    def test_default_mode_is_safe(self):
        self.assertEqual(Settings().mode, "approve")
        self.assertFalse(Settings().running)


class RespondTests(unittest.TestCase):
    def test_compose_has_no_invented_facts(self):
        t = compose(Profile(name="Имя", portfolio_url="https://t.me/x_portfolio"), ["logo", "design"])
        self.assertIn("по логотипу", t)
        self.assertIn("https://t.me/x_portfolio", t)
        self.assertTrue(validate_ai(t))

    def test_compose_without_portfolio(self):
        t = compose(Profile(), ["web"])
        self.assertNotIn(",.", t); self.assertNotIn("{", t)

    def test_validate_ai(self):
        self.assertFalse(validate_ai("Сделаю за 5000 руб"))
        self.assertFalse(validate_ai("Гарантирую качество и быстрые сроки, напишите мне сейчас"))
        self.assertTrue(validate_ai("Здравствуйте! Увидел запрос по логотипу — занимаюсь этим, пример работ в канале."))


if __name__ == "__main__":
    unittest.main()
