import unittest,subprocess
from unittest.mock import Mock
from ip_sync import Problem
from watch_ip import reconcile
class WatchTest(unittest.TestCase):
    def test_initial_and_new_ip_trigger(self):
        t=Mock(); self.assertEqual(reconcile(None,lambda:"8.8.8.8",t),"8.8.8.8")
        self.assertEqual(reconcile("8.8.8.8",lambda:"8.8.4.4",t),"8.8.4.4");self.assertEqual(t.call_count,2)
    def test_same_ip_no_trigger(self):
        t=Mock();self.assertEqual(reconcile("8.8.8.8",lambda:"8.8.8.8",t),"8.8.8.8");t.assert_not_called()
    def test_transient_route_loss(self):
        t=Mock();self.assertEqual(reconcile("8.8.8.8",Mock(side_effect=Problem("no route")),t),"8.8.8.8");t.assert_not_called()
    def test_trigger_failed_keeps_previous(self):
        self.assertEqual(reconcile("8.8.8.8",lambda:"8.8.4.4",Mock(side_effect=subprocess.TimeoutExpired("systemctl",8))),"8.8.8.8")
if __name__=="__main__":unittest.main()
