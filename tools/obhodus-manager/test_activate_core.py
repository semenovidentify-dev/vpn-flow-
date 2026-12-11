import json
import time
from unittest.mock import patch
import activate_core as ac
import manager as m
import unittest
import test_stage_core as staging
elf=staging.elf

class ActivationTests(unittest.TestCase):
    run_stage=staging.StageTests.run_stage
    def setUp(self):
        staging.StageTests.setUp(self)
        # The staging helper uses the same fixed directory in production.
        self.stage.rename(self.root/'core-staging')
        self.stage=self.root/'core-staging'
        self.folder=self.run_stage()
        self.candidate_hash=ac.sha256_file(self.folder/'candidate')
        for name,value in [('arm',None),('disarm',None),('run',None),('healthy',True)]:
            p=patch.object(ac,name,return_value=value)
            p.start()
            self.addCleanup(p.stop)
        for name,value in [('active',True),('resync',None)]:
            p=patch.object(m,name,return_value=value)
            p.start()
            self.addCleanup(p.stop)
    def test_trial_arms_before_replacing(self):
        ac.arm.side_effect=lambda deadline:self.assertEqual(ac.sha256_file(self.bin),self.old)
        ac.activate(self.folder.name)
        self.assertEqual(ac.sha256_file(self.bin),self.candidate_hash)
        self.assertEqual((m.STATE/'attached').read_text(),self.old)
        self.assertTrue(m.core_trial_pending())
        self.assertEqual(self.key.read_text(),'private keys')
    def test_rollback_restores_only_binary(self):
        ac.activate(self.folder.name)
        self.key.write_text('newer key state')
        (self.folder/'candidate').unlink()
        ac.rollback()
        self.assertEqual(ac.sha256_file(self.bin),self.old)
        self.assertEqual(self.key.read_text(),'newer key state')
        self.assertFalse(m.core_trial_pending())
    def test_confirm_requires_healthy_candidate(self):
        ac.activate(self.folder.name)
        ac.healthy.return_value=False
        with self.assertRaises(ValueError): ac.confirm()
        self.assertTrue(m.core_trial_pending())
        self.assertEqual((m.STATE/'attached').read_text(),self.old)
    def test_confirm_after_resync(self):
        ac.activate(self.folder.name)
        ac.confirm()
        m.resync.assert_called_once()
        self.assertEqual((m.STATE/'attached').read_text().strip(),self.candidate_hash)
        self.assertFalse(m.core_trial_pending())
    def test_no_switch_when_timer_fails(self):
        ac.arm.side_effect=ValueError('timer failed')
        with self.assertRaises(ValueError): ac.activate(self.folder.name)
        self.assertEqual(ac.sha256_file(self.bin),self.old)
        self.assertFalse(m.core_trial_pending())
    def test_start_failure_rolls_back(self):
        ac.run.side_effect=[ValueError('start failed'),None]
        with self.assertRaises(ValueError): ac.activate(self.folder.name)
        self.assertEqual(ac.sha256_file(self.bin),self.old)
        self.assertFalse(m.core_trial_pending())
    def test_expired_trial_cannot_confirm(self):
        ac.activate(self.folder.name)
        d=ac.pending()
        d['deadline']=int(time.time())-1
        m.atomic(ac.marker(),json.dumps(d))
        with self.assertRaises(ValueError): ac.confirm()
        self.assertTrue(m.core_trial_pending())
    def test_no_switch_if_config_changed(self):
        self.config.write_text('different config')
        with self.assertRaises(ValueError): ac.activate(self.folder.name)
        self.assertEqual(ac.sha256_file(self.bin),self.old)
        ac.arm.assert_not_called()
    def test_rollback_does_not_overwrite_unknown_binary(self):
        ac.activate(self.folder.name)
        self.bin.write_bytes(elf(marker=b'unknown'))
        with self.assertRaises(ValueError): ac.rollback()
        self.assertTrue(m.core_trial_pending())
        self.assertEqual(self.bin.read_bytes(),elf(marker=b'unknown'))
