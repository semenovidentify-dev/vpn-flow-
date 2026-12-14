import json
from unittest import TestCase, main, mock

import energy

START = "1. power: baseline age_ms=0 battery_pct=80 charge_uah=3200000 charging_at_sample=false"
ROW = ("2. power: interval_ms=300000 interactive=false wake_lock=false tx_packets=7 "
       "rx_packets=9 tx_bytes=1200 rx_bytes=2400 age_ms=300000 battery_pct=79 "
       "charge_uah=3150000 charging_at_sample=false")
CARRIER = ("3. rtc: [INFO] carrier interval_ms=60000 ticks=240 relaxed=229 capped=212 skipped=3360 "
           "tx=240 tx_bytes=50000 empty=210 forced=30 refused=0 rx=601 peer_idle=600 control=0 "
           "other=1 kout=0 kin=0 retrans=0 repeat=0 drop=0")
BATTERY = """00000000-0000-0000-0000-000000000001
1000.20 9876.14
AC powered: false
USB powered: false
Wireless powered: false
Dock powered: false
status: 3
level: 75
scale: 100
temperature: 320
Charge counter: 4000000
"""


class Journal(TestCase):
    def test_strict_privacy_and_duplicate_section(self):
        r = energy.parse_journal(["irrelevant sensitive details", START, ROW, CARRIER,
                                  CARRIER + " token=sensitive", "--- tunnel diagnostics ---", CARRIER])
        self.assertNotIn("sensitive", json.dumps(r))
        self.assertEqual(r["rejected_lines"], 1)
        power, = r["segments"]
        self.assertEqual(power["device_mah_per_hour"], 600)
        self.assertEqual(power["device_percent_points_lost"], 1)
        self.assertEqual(power["tun"]["tx_bytes"], 1200)
        self.assertEqual(power["minutes"], 5)
        agg = r["carrier_all_complete_windows"]
        self.assertEqual(agg["seconds"], 60)
        self.assertEqual(agg["zero_kcp_windows"], 1)
        self.assertEqual(agg["rates_per_second"]["tx"], 4)

    def test_rates_time_weighted_not_mean(self):
        r = energy.parse_journal([CARRIER, CARRIER.replace("ms=60000", "ms=120000")])
        self.assertEqual(r["carrier_all_complete_windows"]["rates_per_second"]["tx"], 2.667)

    def test_valid_power_with_no_carrier(self):
        r = energy.parse_journal([START, ROW])
        self.assertIsNone(r["carrier_all_complete_windows"])
        self.assertEqual(r["segments"][0]["device_uah_lost"], 50000)

    def test_charge_increase_unknown_and_duplicate(self):
        for suffix in ("true", "unknown"):
            bad = ROW.replace("sample=false", "sample=" + suffix)
            self.assertIsNone(energy.parse_journal([START, bad])["segments"][0]["device_uah_lost"])
        for value in ("3300000", "3200000", "unknown", "0"):
            r = energy.parse_journal([START, ROW.replace("3150000", value)])
            self.assertIsNone(r["segments"][0]["device_mah_per_hour"])
        r = energy.parse_journal([START, ROW + " age_ms=500", CARRIER.replace("60000", "0")])
        self.assertEqual(r["rejected_lines"], 2)

    def test_truncation_or_reset_never_bridges(self):
        r = energy.parse_journal([ROW, START.replace("baseline", "counters_reset"),
                                  ROW.replace("age_ms=300000", "age_ms=900000")])
        self.assertEqual((r["gaps"], r["resets"]), (2, 1))
        self.assertTrue(all(x["device_mah_per_hour"] is None for x in r["segments"]))

    def test_held_lock_and_screen_are_endpoint_counts(self):
        end = ROW.replace("age_ms=300000", "age_ms=600000").replace("3150000", "3100000")
        end = end.replace("wake_lock=false", "wake_lock=true").replace("interactive=false", "interactive=true")
        r = energy.parse_journal([START, ROW, end, START, ROW])
        self.assertEqual(len(r["segments"]), 2)
        self.assertEqual(r["segments"][0]["screen_on_endpoints"], 1)
        self.assertEqual(r["segments"][0]["lock_held_endpoints"], 1)
        self.assertEqual(r["segments"][0]["device_mah_per_hour"], 600)


class Device(TestCase):
    def run_pair(self, a, b):
        with mock.patch.object(energy.subprocess, "check_output", side_effect=[a,b]) as read, \
                mock.patch.object(energy.time, "sleep") as pause:
            r = energy.battery_pair(5)
            self.assertEqual(read.call_count, 2)
            pause.assert_called_once_with(300)
            self.assertNotIn("00000000-", json.dumps(r))
            return r

    def test_synthetic_snapshots(self):
        end = BATTERY.replace("1000.20", "1300.20").replace("4000000", "3970000")
        r = self.run_pair(BATTERY, end)
        self.assertAlmostEqual(r["discharge_uah_per_min"], 6000)

    def test_reboot_sleep_power_and_simulation(self):
        end = BATTERY.replace("1000.20", "1300.20")
        for bad in (end.replace("000001", "000002"), BATTERY, end.replace("false", "true"),
                    end + "UPDATES STOPPED\n"):
            with self.assertRaises(ValueError):
                self.run_pair(BATTERY, bad)


if __name__ == "__main__":
    main()
