import json
from unittest import TestCase, main

from incident import analyze

FAIL = "rtc: 2026/12/14 23:59:58 [pc] INFO: ICE connection state changed: failed"
OPEN = "rtc: 2026/12/15 00:00:05 session hidden opened (device=private)"
SUCCESS = "VPN transport reconnected — hidden"


def events(*lines):
    return [f"{i}. {s}" for i, s in enumerate(lines, 1)]


class Incident(TestCase):
    def test_partial_and_reconnect(self):
        logs = events(FAIL, "Network lost", "No upstream network; keeping tunnel alive",
                      "Retrying transport after no upstream network in 8s", OPEN, SUCCESS,
                      "Network lost", "rtc: 2026/12/")
        report = analyze(["Entries: 10"] + logs)
        self.assertFalse(report["numbering_matches"])
        self.assertEqual(report["partial_rtc"], 1)
        failure, = report["ice_failures"]
        self.assertEqual(failure["losses"], [dict(entry=2, selected=None)])
        self.assertEqual(failure["next_session_seconds"], 7)
        self.assertEqual(failure["retry_seconds"], [8])
        self.assertTrue(failure["vpn_reconnected"])
        for secret in ("hidden", "private"):
            self.assertNotIn(secret, json.dumps(report))

    def test_selected_and_incomplete(self):
        lines = events(FAIL, "Network lost selected=false t_ms=2045", "Network lost selected=true t_ms=2047",
                       "No upstream network", "No upstream network", OPEN, "--- something")
        r = analyze(["Entries: 7"] + lines + ["--- tunnel diagnostics ---", "8. " + SUCCESS])
        self.assertTrue(r["numbering_matches"])
        f, = r["ice_failures"]
        self.assertEqual([x["selected"] for x in f["losses"]], [False, True])
        self.assertEqual(f["no_upstream"], 2)
        self.assertFalse(f["vpn_reconnected"])

    def test_unrelated_errors_and_duplicate(self):
        line = "rtc: 2026/12/15 00:02:05 direct to hidden failed: i/o timeout"
        r = analyze(events(line, "Network lost"))
        self.assertEqual(r["direct_errors"], 1)
        self.assertEqual(r["ice_failures"], [])
        self.assertNotIn("hidden", json.dumps(r))
        with self.assertRaises(ValueError):
            analyze(events(FAIL) * 2)

    def test_gap_or_clock_rollback(self):
        for logs in [["1. " + FAIL, "3. " + OPEN, "4. " + SUCCESS],
                     events(FAIL, OPEN.replace("12/15", "12/14")), events(FAIL, "VPN stopped", OPEN)]:
            f, = analyze(logs)["ice_failures"]
            self.assertIsNone(f["next_session_seconds"])

    def test_two_distinct_failures(self):
        a, b = analyze(events(FAIL, OPEN, SUCCESS, FAIL))["ice_failures"]
        self.assertTrue(a["vpn_reconnected"])
        self.assertIsNone(b["next_session_seconds"])
        self.assertFalse(b["vpn_reconnected"])


if __name__ == "__main__":
    main()
