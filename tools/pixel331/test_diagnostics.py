import csv
import json
from pathlib import Path
import sys
import unittest

import paired

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import energy


def power(pct, raw, age, temp=None, state="suspect_scale", tag="baseline"):
    prefix = f"{tag} " if age == 0 or tag == "counters_reset" else (
        "interval_ms=300000 interactive=true wake_lock=false tx_packets=3 rx_packets=4 tx_bytes=10 rx_bytes=30 ")
    approved = raw if temp is None or state == "plausible" else "unknown"
    extra = "" if temp is None else f" charge_raw={raw} charge_status={state} temp_deci_c={temp}"
    return (f"power: {prefix}age_ms={age} battery_pct={pct} charge_uah={approved} "
            f"charging_at_sample=false{extra}")


def idle(**changes):
    values = dict.fromkeys(energy.IDLE, 0)
    values.update(interval_ms=60031, ticks=200, relaxed=4, wait=110, data=70, writer=16,
                  other=14, foreign=6, dst=8, queued=65, flight=65, wack=12, rdata=8,
                  ack=1, rep=3, mix=2, rgate=4)
    values.update(changes)
    return "rtc: idle331 " + " ".join(f"{k}={v}" for k, v in values.items())


class Watchdog(unittest.TestCase):
    def test_api33_legacy_330_excludes_wrong_scale_but_preserves_screen_and_tun(self):
        rows = [power(p, v, i*300000) for i, (p, v) in enumerate([(12,500),(10,424),(8,346),(7,280)])]
        s, = energy.parse_journal(rows)["segments"]
        self.assertIsNone(s["device_uah_lost"])
        self.assertIsNone(s["device_mah_per_hour"])
        self.assertEqual(s["device_percent_points_lost"], 5)
        self.assertEqual(s["flags"], ["charge_suspect_scale"])
        self.assertEqual(s["tun"]["rx_bytes"], 90)
        self.assertEqual((s["screen_on_endpoints"], s["lock_held_endpoints"]), (3, 0))
        self.assertIsNone(s["battery_temp_delta_c"])

    def test_api37_single_reading_no_rate(self):
        s, = energy.parse_journal([power(79,3785000,0)])["segments"]
        self.assertEqual(s["battery_samples"][0]["status"], "plausible")
        self.assertEqual(s["windows"], 0)
        self.assertIsNone(s["device_mah_per_hour"])

    def test_current_fields_and_signed_temp_independent_of_charge(self):
        for v in ("unknown", "500"):
            kind = "missing" if v == "unknown" else "suspect_scale"
            s, = energy.parse_journal([power(12,v,0,-12,kind), power(10,424,300000,293)])["segments"]
            self.assertIsNone(s["device_mah_per_hour"])
            self.assertEqual(s["battery_temp_delta_c"], 30.5)
            self.assertEqual(s["battery_samples"][1]["temp_c"], 29.3)

    def test_unknown_temperature_and_reset(self):
        rows = [power(79,3785000,0,323,"plausible"), power(78,3735000,300000,"unknown","plausible"),
                power(77,3690000,600000,345,"plausible","counters_reset")]
        first, last = energy.parse_journal(rows)["segments"]
        self.assertIsNone(first["battery_temp_delta_c"])
        self.assertEqual(first["device_uah_lost"], 50000)
        self.assertIsNone(last["device_uah_lost"])

    def test_unreliable_levels_limits_and_sentinels(self):
        for p, q, label in [(1, 15000, "unverified"), (None, 200000, "unverified"),
                            (100, 2147483647, "suspect_scale"), (10,-1,"missing"),
                            (99,-2147483648,"missing"), (78,0,"missing"), (100,30000000,"plausible")]:
            self.assertEqual(energy.battery.counter_status(q, p), label)
        parsed = energy.battery.parse("level: 12\nscale: 100\nCharge counter: 500")
        self.assertIsNone(parsed["charge_uah"])

    def test_malformed_and_wrong_labels_rejected(self):
        ok = power(12,500,0,233)
        for bad in (ok.rsplit(" ",1)[0], ok+" temp_deci_c=270", ok.replace("233","-401"),
                    ok.replace("unknown","500"), ok.replace("suspect_scale","plausible"),
                    ok.replace("suspect_scale","private"), ok + " secret=sensitive"):
            r = energy.parse_journal([bad])
            self.assertEqual(r["rejected_lines"], 1, bad)
            self.assertNotIn("sensitive", json.dumps(r))

    def test_idle_without_carrier_validates_subsets_and_totals(self):
        r = energy.parse_journal([idle(), idle(), "--- tunnel diagnostics ---", idle()])
        summary = r["idle_all_complete_windows"]
        self.assertIsNone(r["carrier_all_complete_windows"])
        self.assertEqual(summary["windows"],2)
        self.assertEqual(summary["first_blocker_ticks"]["wait"],220)
        self.assertEqual(summary["dwell_interruptions"]["rdata"],16)
        self.assertEqual(summary["other_frames"]["dst"],16)
        self.assertEqual(summary["subsets"]["rep"],6)

    def test_reject_incomplete_or_inconsistent_idle_without_bridging_loss(self):
        for bad in (idle(other=55), idle(rep=9), idle(queued=71), idle(wack=17), idle(ticks=8),
                    idle(rgate=98), idle() + " bad=1", idle().rsplit(" ",1)[0]):
            r = energy.parse_journal([power(75,3100000,0), bad, power(74,3050000,300000)])
            self.assertEqual(r["rejected_lines"], 1)
            self.assertIsNone(r["idle_all_complete_windows"])
            self.assertEqual(r["segments"][0]["windows"], 1)


class SenderPairs(unittest.TestCase):
    def test_delivered_bytes_match_but_late_link_regresses(self):
        with paired.SOURCE.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        summary = paired.summarize(rows[::-1])
        self.assertEqual(summary[-1]["virtual_us"]["increases"], 7)
        self.assertEqual(summary[-1]["carrier_bytes"]["increases"], 0)
        self.assertEqual(summary[4]["remote_rto"]["increases"], 7)
        for invalid in [rows[:-1], rows+[rows[-1]], [dict(rows[0],useful="1")]+rows[1:]]:
            with self.assertRaises(ValueError):
                paired.summarize(invalid)


if __name__ == "__main__":
    unittest.main()
