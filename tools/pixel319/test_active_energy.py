import unittest
from types import SimpleNamespace
from active_energy import PACKAGE, base_path, collect, digest, parse_battery, summarize

BAT = '''Current Battery Service state:
  AC powered: false
  USB powered: false
  Wireless powered: false
  Dock powered: false
  status: 3
  Charge counter: 4000000
  temperature: 321
'''
HASH = 'a' * 64


class EnergyTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_battery(BAT), {'temperature_c': 32.1, 'charge_uah': 4000000})

    def test_missing_charge(self):
        self.assertIsNone(parse_battery(BAT.replace('4000000', '-1'))['charge_uah'])
        self.assertIsNone(parse_battery(BAT.replace('  Charge counter: 4000000\n', ''))['charge_uah'])

    def test_power_and_simulation(self):
        for field in ('AC', 'USB', 'Wireless', 'Dock'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                parse_battery(BAT.replace(field + ' powered: false', field + ' powered: true'))
        for bad in (BAT.replace('status: 3', 'status: 2'), 'UPDATES STOPPED\n' + BAT,
                    BAT.replace('  USB powered: false\n', ''), BAT.replace('temperature: 321', 'temperature: nope')):
            with self.assertRaises(ValueError):
                parse_battery(bad)

    def test_package_identity(self):
        self.assertEqual(PACKAGE, 'org.proofkit.app.vpnflowpixel356')
        self.assertEqual(base_path('package:/data/app/base.apk\n'), '/data/app/base.apk')
        for bad in ('', 'package:/base.apk\npackage:/split.apk\n', 'package:relative/base.apk'):
            with self.assertRaises(ValueError):
                base_path(bad)
        self.assertEqual(digest(HASH.upper() + '  /base.apk'), HASH)
        with self.assertRaises(ValueError):
            digest('permission denied')

    def test_delta(self):
        samples = [dict(elapsed_s=t, temperature_c=c, charge_uah=q)
                   for t, c, q in [(0, 30, 4000000), (30, 34, 3990000), (60, 33, 3980000)]]
        result = summarize(samples)
        self.assertEqual(result['charge_uah_per_min'], 20000)
        self.assertEqual(result['max_sampled_c'], 34)
        samples[-1]['charge_uah'] = 4100000
        self.assertIsNone(summarize(samples)['charge_delta_uah'])
        samples[-1]['charge_uah'] = None
        self.assertIsNone(summarize(samples)['charge_delta_uah'])

    def test_mocked_collect_and_hash_guard(self):
        args = SimpleNamespace(apk_sha256=HASH, label='youtube-1080p', network='lte', duration=60, interval=30)
        now = [0]
        hashes = [HASH, HASH]
        def shell(*cmd):
            if cmd[0] == 'getprop':
                return {'ro.product.model': 'Pixel 10', 'ro.build.version.sdk': '37', 'ro.product.cpu.abi': 'arm64-v8a'}[cmd[1]]
            if cmd[:2] == ('pm', 'path'):
                self.assertEqual(cmd[2], PACKAGE)
                return 'package:/data/app/base.apk\n'
            if cmd[0] == 'sha256sum':
                return hashes.pop(0) + '  /data/app/base.apk'
            if cmd == ('dumpsys', 'battery'):
                return BAT.replace('4000000', str(4000000 - int(now[0]) * 100))
            self.fail(str(cmd))
        def sleep(t):
            now[0] += t
        result = collect(args, shell, lambda: now[0], sleep)
        self.assertEqual(result['summary']['charge_delta_uah'], 6000)
        self.assertEqual(len(result['samples']), 3)
        hashes[:] = [HASH, 'b' * 64]
        with self.assertRaisesRegex(ValueError, 'changed during run'):
            collect(args, shell, lambda: now[0], sleep)
        hashes[:] = ['b' * 64]
        with self.assertRaisesRegex(ValueError, 'does not match'):
            collect(args, shell, lambda: now[0], sleep)


if __name__ == '__main__':
    unittest.main()
