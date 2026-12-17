import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch, Mock
import reserve as r

KT = 'https://example.ktalk.ru/abc-123'
DION = 'https://dion.vc/event/test_room'
def ring(key):
    return ('# obhodus-manager/v2\n# ' + json.dumps({'users': [
        {'key': key, 'active': True}, {'key': 'd' * 64, 'active': False}
    ]}) + '\n' + key + '\n').encode()

def mts():
    return {'auth': {'provider': 'mtslink', 'token': 'ignore'}, 'net': {'transport': 'vp8channel', 'dns': '1.1.1.1:53'},
            'mode': 'srv', 'socks': {'proxy_addr': '127.0.0.1', 'proxy_port': 7777},
            'stats': {'listen': '127.0.0.1:9464'}, 'crypto': {'keys_file': str(r.RING)},
            'room': {'id': 'private-mts-room'}, 'udp': {'enabled': True}}

class ReserveTests(unittest.TestCase):
    def test_validate_room(self):
        for url in ('https://t.ktalk.ru.test/abc', 'https://a@x.ktalk.ru/abc', KT + '?uid=a',
                    'https://a.ktalk.ru/ab', 'http://dion.vc/event/abc', DION + '/..', DION + '#zzz'):
            with self.assertRaises(r.Stop):
                r.clean_room(url)
        self.assertEqual(r.clean_room(KT + '/'), ('ktalk', KT))
        self.assertEqual(r.clean_room(DION), ('dion', DION))

    def test_render_uses_only_enabled_keys_preserves_exit(self):
        for p, room in [('ktalk', KT), ('dion', DION)]:
            obj = r.render(p, room, mts(), r.parse_ring(ring('a' * 64)))
            self.assertEqual(obj['crypto'], {'keys': ['a' * 64]})
            self.assertEqual(obj['room'], {'id': room})
            self.assertEqual(obj['auth'], {'provider': p})
            self.assertEqual(obj['socks'], mts()['socks'])
            self.assertEqual(obj['net']['transport'], 'datachannel' if p == 'ktalk' else 'vp8channel')
            self.assertEqual('udp' in obj, p == 'dion')
            self.assertNotIn('private-mts-room', str(obj))
            self.assertNotIn('d' * 64, str(obj))
            self.assertNotEqual(obj['stats'], mts()['stats'])

    def test_corrupt_ring(self):
        for data in (b'', ring('z' * 64), ring('a' * 64)[:-3], ring('a' * 64) + b'xyz\n'):
            with self.assertRaises(r.Stop):
                r.parse_ring(data)

    def test_reject_corruption(self):
        with self.assertRaises(r.Stop):
            r.verified(b'wrong')

    def test_revocation_kills_reserve(self):
        ident = types.SimpleNamespace(pw_gid=16432, pw_uid=16432)
        with tempfile.TemporaryDirectory() as root:
            tmp = Path(root)
            for name in ['keys.txt', 'mts.yaml', 'ktalk.room']:
                (tmp/name).touch()
            for value in (b'changed', ValueError()):
                child = Mock()
                child.poll.return_value = None
                with patch.multiple(r, HOME=tmp, RING=tmp/'keys.txt', MTS=tmp/'mts.yaml',
                                    launch=Mock(return_value=child), snapshot=Mock(side_effect=[b'old', value])):
                    if isinstance(value, Exception):
                        with self.assertRaises(ValueError):
                            r.monitor('ktalk', ident)
                    else:
                        r.monitor('ktalk', ident)
                    child.kill.assert_called_once()
                    child.wait.assert_called_once()

    def test_rollback_does_not_touch_primary(self):
        with tempfile.TemporaryDirectory() as root:
            tmp = Path(root)
            units = tmp / 'units'
            units.mkdir()
            calls = []
            def ctl(*args, **kwargs):
                calls.append(args)
                return args[0] != 'cat'
            with patch.multiple(r, HOME=tmp, UNITS=units, STATE=tmp, BINARY=tmp/'bin', ME=tmp/'launcher',
                                ctl=ctl, active=lambda name: True, primary=mts, private=lambda f: f.read_bytes(),
                                RING=tmp/'ring', healthy=lambda p: False, binary=lambda: b'fixture'):
                r.RING.write_bytes(ring('a' * 64))
                path = units / r.service('ktalk')
                path.write_bytes(r.unit('ktalk'))
                r.conf('ktalk').write_bytes(b'old')
                with self.assertRaises(r.Stop):
                    r.install('ktalk', KT)
                self.assertEqual(r.conf('ktalk').read_bytes(), b'old')
                self.assertEqual(r.RING.read_bytes(), ring('a' * 64))
                self.assertTrue(all(r.MAIN not in c for c in calls))
                self.assertEqual(calls[-1], ('start', r.service('ktalk')))

if __name__ == '__main__':
    unittest.main()
