import os
import pathlib
import subprocess
import tempfile
import unittest

class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.app=self.root/'app'
        self.state=self.root/'state'
        self.source=self.root/'source'
        self.fake=self.root/'bin'
        for p in (self.app,self.state,self.source,self.fake): p.mkdir()
        (self.state/'password').write_text('test password')
        (self.state/'keys.txt').write_text('unchanged key state')
        (self.app/'manager.py').write_text('old manager')
        for f in ('manager.py','stage_core.py','activate_core.py','telegram_alerts.py'):
            (self.source/f).write_text('new '+f)
        script=pathlib.Path(__file__).with_name('deploy_manager.sh').read_text()
        # Test fixture only: substitute isolated directories and root guard.
        script=script.replace('APP=/opt/obhodus-manager','APP='+str(self.app))
        script=script.replace('STATE=/var/lib/obhodus-manager','STATE='+str(self.state))
        script=script.replace('/root/obhodus-manager-backup.',str(self.root/'backup.'))
        script=script.replace('[[ $EUID -eq 0 ]]','true')
        (self.source/'deploy_manager.sh').write_text(script)
        systemctl='''#!/bin/bash
echo "$*" >> "$TEST_LOG"
if [[ "$1" == show ]]; then printf '%032d\\n' 1; fi
exit 0
'''
        python='''#!/bin/bash
if [[ "$1" == "-" ]]; then
    cat >/dev/null
    exit "$HEALTH_FAILURE"
fi
exit 0
'''
        for name,body in (('systemctl',systemctl),('python3',python)):
            path=self.fake/name
            path.write_text(body)
            path.chmod(0o755)
    def deploy(self,fail=0):
        env=dict(os.environ,PATH=str(self.fake)+':'+os.environ['PATH'],
                 TEST_LOG=str(self.root/'calls'),HEALTH_FAILURE=str(fail))
        return subprocess.run(['bash',str(self.source/'deploy_manager.sh')],env=env,capture_output=True,text=True,timeout=15)
    def assert_core_untouched(self):
        calls=(self.root/'calls').read_text()
        self.assertNotIn('restart ghostlane-mts',calls)
        self.assertNotIn('stop ghostlane-mts',calls)
        self.assertNotIn('restart obhodus-reserve-ktalk',calls)
        self.assertNotIn('stop obhodus-reserve-ktalk',calls)
        self.assertEqual((self.state/'keys.txt').read_text(),'unchanged key state')
    def test_successful_manager_deployment(self):
        result=self.deploy()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('MANAGER READY',result.stdout)
        self.assertEqual((self.app/'manager.py').read_text(),'new manager.py')
        self.assertEqual((self.app/'telegram_alerts.py').read_text(),'new telegram_alerts.py')
        self.assert_core_untouched()
    def test_failed_health_restores_previous_manager(self):
        result=self.deploy(1)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual((self.app/'manager.py').read_text(),'old manager')
        self.assertFalse((self.app/'activate_core.py').exists())
        self.assertFalse((self.app/'stage_core.py').exists())
        self.assertFalse((self.app/'telegram_alerts.py').exists())
        self.assert_core_untouched()
    def test_pending_core_trial_refuses_deployment(self):
        (self.state/'core-trial.json').write_text('{}')
        result=self.deploy()
        self.assertNotEqual(result.returncode,0)
        self.assertEqual((self.app/'manager.py').read_text(),'old manager')
        self.assert_core_untouched()

if __name__=='__main__': unittest.main()
