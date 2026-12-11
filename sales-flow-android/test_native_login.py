"""Mock-only authentication regression tests. No network or real account."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from telethon import errors
import native_entry as n

def owner():
    return SimpleNamespace(state="need_login",error="",_login_wanted=asyncio.Event(),client=SimpleNamespace(send_code_request=AsyncMock(return_value=SimpleNamespace(phone_code_hash="test")),sign_in=AsyncMock()),_ask_password=AsyncMock())

class LoginTests(unittest.IsolatedAsyncioTestCase):
    async def await_state(self,s,state):
        for _ in range(50):
            if s.state==state:return
            await asyncio.sleep(.01)
        self.fail(f"Expected {state}, got {s.state}")

    async def test_number_normalization_and_double_click(self):
        s=owner()
        n.start_phone(s,"+7 (999) 123-45-67")
        self.assertEqual(s._native_phone,"+79991234567")
        with self.assertRaises(ValueError):n.start_phone(s,"+79991234567")

    async def test_invalid_number(self):
        with self.assertRaises(ValueError):n.start_phone(owner(),"abc")

    async def test_code_and_hash(self):
        s=owner()
        task=asyncio.create_task(n.phone_flow(s,"+79991234567"))
        await self.await_state(s,"phone_wait")
        n.submit_code(s,"12 345")
        self.assertTrue(await asyncio.wait_for(task,2))
        s.client.sign_in.assert_awaited_once_with(phone="+79991234567",code="12345",phone_code_hash="test")
        self.assertIsNone(s._native_code)

    async def test_wrong_code_then_retry(self):
        s=owner()
        s.client.sign_in.side_effect=[errors.PhoneCodeInvalidError(None),None]
        task=asyncio.create_task(n.phone_flow(s,"+79991234567"))
        await self.await_state(s,"phone_wait")
        n.submit_code(s,"12345")
        await self.await_state(s,"phone_wait")
        self.assertEqual(s.error,"Неверный код")
        n.submit_code(s,"54321")
        self.assertTrue(await asyncio.wait_for(task,2))

    async def test_two_factor(self):
        s=owner()
        s.client.sign_in.side_effect=errors.SessionPasswordNeededError(None)
        task=asyncio.create_task(n.phone_flow(s,"+79991234567"))
        await self.await_state(s,"phone_wait")
        n.submit_code(s,"12345")
        self.assertTrue(await asyncio.wait_for(task,2))
        s._ask_password.assert_awaited_once()

    async def test_flood_wait_message(self):
        s=owner()
        s.client.send_code_request.side_effect=errors.FloodWaitError(None,capture=60)
        self.assertFalse(await n.phone_flow(s,"+79991234567"))
        self.assertIn("60",s.error)

    async def test_invalid_api_message(self):
        s=owner()
        s.client.send_code_request.side_effect=errors.ApiIdInvalidError(None)
        self.assertFalse(await n.phone_flow(s,"+79991234567"))
        self.assertIn("API ID",s.error)

if __name__=="__main__":unittest.main(verbosity=2)
