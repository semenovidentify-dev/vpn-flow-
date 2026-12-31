import os,pathlib,subprocess,tempfile,unittest,hashlib,shutil
class DeployTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        root=pathlib.Path(self.temp.name);self.root=root
        self.app=root/'app';self.state=root/'state';self.source=root/'source';self.fake=root/'bin'
        for p in (self.app,self.state,self.source,self.fake):p.mkdir()
        (self.state/'password').write_text('fixture');(self.state/'keys.txt').write_text('untouched')
        (self.app/'manager.py').write_text('old manager')
        (self.app/'awg_panel.py').write_text('old panel')
        (self.app/'awg_manager.py').write_text('unchanged backend')
        (self.app/'vendor').mkdir();(self.app/'vendor'/'keep.txt').write_text('vendor preserved')
        (self.state/'state-fixture').write_text('state preserved')
        (self.state/'awg-manager').mkdir();(self.state/'awg-manager'/'lock').touch()
        (self.state/'awg-manager'/'clients.json').write_text('private fixture')
        source=pathlib.Path(__file__).parent
        for f in ('manager.py','awg_panel.py','awg_manager.py','paired_access.py','paired_panel.py','SHA256SUMS.txt'): shutil.copyfile(source/f,self.source/f)
        shutil.copytree(source/'vendor',self.app/'vendor',dirs_exist_ok=True)
        script=(source/'deploy_awg_manager.sh').read_text().replace('APP=/opt/obhodus-manager','APP='+str(self.app)).replace('STATE=/var/lib/obhodus-manager','STATE='+str(self.state)).replace('/root/obhodus-manager-backup.',str(root/'backup.')).replace('[[ $EUID -eq 0 ]]','true')
        import re
        fixture24={'BASE31':'old base 31','PANEL31':'old panel 31','BACKEND31':'old backend 31','PAIRACCESS31':'old pairaccess 31','PAIRPANEL31':'old pairpanel 31','BASE30':'old base 30','PANEL30':'old panel 30','BACKEND30':'old backend 30','PAIRACCESS30':'old pairaccess 30','PAIRPANEL30':'old pairpanel 30','BASE29':'old base 29','PANEL29':'old panel 29','BACKEND29':'old backend 29','PAIRACCESS29':'old pairaccess 29','PAIRPANEL29':'old pairpanel 29','BASE28':'old base 28','PANEL28':'old panel 28','BACKEND28':'old backend 28','PAIRACCESS28':'old pairaccess 28','PAIRPANEL28':'old pairpanel 28','BASE27':'old base 27','PANEL27':'old panel 27','BACKEND27':'old backend 27','PAIRACCESS27':'old pairaccess 27','PAIRPANEL27':'old pairpanel 27','BASE25':'old manager 25','PANEL25':'old panel 25','BACKEND25':'old backend 25','PAIRACCESS25':'old pairs access 25','PAIRPANEL25':'old pairs panel 25','BASE24':'old manager 24','PANEL24':'old panel 24','BACKEND24':'old backend 24','PAIRACCESS24':'old pairs access','PAIRPANEL24':'old pairs panel'}
        for var,file in [('BASE23','manager.py'),('PANEL23','awg_panel.py'),('BACKEND23','awg_manager.py')]:
            script=re.sub(r"EXPECTED_"+var+r"='[0-9a-f]+'","EXPECTED_"+var+"='"+hashlib.sha256((self.app/file).read_bytes()).hexdigest()+"'",script)
        for var,value in fixture24.items():
            script=re.sub(r"EXPECTED_"+var+r"='[0-9a-f]+'","EXPECTED_"+var+"='"+hashlib.sha256(value.encode()).hexdigest()+"'",script)
        (self.source/'deploy_awg_manager.sh').write_text(script)
        sy='''#!/bin/sh
echo "systemctl $*" >> "$TEST_LOG"
if [ "$1" = show ]; then printf '%032d\n' 1;fi
exit 0
'''
        docker='''#!/bin/sh
echo "docker $*" >> "$TEST_LOG"
if [ "$1" = inspect ]; then
 case "$3" in *Running*) echo true;; *) echo fixture-id fixture-start;; esac
elif [ "$3" = sha256sum ]; then printf '%064d  /opt/amnezia/awg/awg0.conf\n' 1
elif [ "$3" = awg ]; then echo test-version
fi
exit 0
'''
        # For this fixture use real Python for package validation but mock only the HTTP health invocation.
        # Avoid consuming the first line of vendored QR smoke by invoking shell wrapper with explicit helper.
        python='''#!/bin/sh
if [ "$1" = "-" ] && [ "$#" = 1 ]; then
 tmp=$(mktemp); cat > "$tmp"
 if grep -q '^import base64,json,time,urllib.request' "$tmp"; then rm -f "$tmp"; exit "$HEALTH_FAILURE"; fi
 "$REAL_PYTHON" - < "$tmp"; r=$?; rm "$tmp"; exit "$r"
fi
exec "$REAL_PYTHON" "$@"
'''
        for name,body in [('systemctl',sy),('docker',docker),('python3',python)]:
            p=self.fake/name;p.write_text(body);p.chmod(0o755)
    def deploy(self,fail=0,script=None):
        import sys
        env=dict(os.environ,PATH=str(self.fake)+':'+os.environ['PATH'],TEST_LOG=str(self.root/'calls'),HEALTH_FAILURE=str(fail),REAL_PYTHON=sys.executable)
        return subprocess.run(['bash',str(script or self.source/'deploy_awg_manager.sh')],env=env,capture_output=True,text=True,timeout=25)
    def test_success_and_unchanged_core(self):
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('import awg_manager', (self.app/'manager.py').read_text())
        self.assertIn('Добавить пользователя',(self.app/'paired_panel.py').read_text());self.assertEqual((self.app/'vendor'/'keep.txt').read_text(),'vendor preserved');self.assertIn('def resume_create', (self.app/'awg_manager.py').read_text());self.assertTrue((self.app/'paired_access.py').exists());self.assertTrue((self.app/'paired_panel.py').exists());self.assertEqual((self.state/'state-fixture').read_text(),'state preserved');self.assertEqual((self.state/'awg-manager'/'clients.json').read_text(),'private fixture')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        logs=(self.root/'calls').read_text()
        self.assertNotIn('systemctl restart ghostlane',logs);self.assertNotIn('docker restart',logs)
    def test_failed_health_rollback(self):
        r=self.deploy(1);self.assertNotEqual(r.returncode,0);self.assertEqual((self.app/'manager.py').read_text(),'old manager')
        self.assertEqual((self.app/'awg_panel.py').read_text(),'old panel');self.assertEqual((self.app/'vendor'/'keep.txt').read_text(),'vendor preserved');self.assertEqual((self.app/'awg_manager.py').read_text(),'unchanged backend');self.assertFalse((self.app/'paired_access.py').exists());self.assertFalse((self.app/'paired_panel.py').exists())
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
    def test_wrong_base_no_writes(self):
        (self.app/'manager.py').write_text('unrecognized build');r=self.deploy()
        self.assertNotEqual(r.returncode,0);self.assertEqual((self.app/'manager.py').read_text(),'unrecognized build')
        self.assertFalse((self.root/'calls').exists())
    def test_wrong_panel_no_writes(self):
        (self.app/'awg_panel.py').write_text('unrecognized panel');r=self.deploy()
        self.assertNotEqual(r.returncode,0);self.assertEqual((self.app/'manager.py').read_text(),'old manager');self.assertFalse((self.root/'calls').exists())
    def test_tampered_package_no_writes(self):
        (self.source/'manager.py').write_text('tampered');r=self.deploy()
        self.assertNotEqual(r.returncode,0);self.assertEqual((self.app/'manager.py').read_text(),'old manager');self.assertFalse((self.root/'calls').exists())
    def prepare24(self):
        for name,value in [('manager.py','old manager 24'),('awg_panel.py','old panel 24'),('awg_manager.py','old backend 24'),('paired_access.py','old pairs access'),('paired_panel.py','old pairs panel')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
    def test_exact_31_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old base 31'),('awg_panel.py','old panel 31'),('awg_manager.py','old backend 31'),('paired_access.py','old pairaccess 31'),('paired_panel.py','old pairpanel 31')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('1.3.31',r.stdout);self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_30_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old base 30'),('awg_panel.py','old panel 30'),('awg_manager.py','old backend 30'),('paired_access.py','old pairaccess 30'),('paired_panel.py','old pairpanel 30')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('1.3.30',r.stdout);self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_29_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old base 29'),('awg_panel.py','old panel 29'),('awg_manager.py','old backend 29'),('paired_access.py','old pairaccess 29'),('paired_panel.py','old pairpanel 29')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('1.3.29',r.stdout);self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_28_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old base 28'),('awg_panel.py','old panel 28'),('awg_manager.py','old backend 28'),('paired_access.py','old pairaccess 28'),('paired_panel.py','old pairpanel 28')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('1.3.28',r.stdout);self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_27_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old base 27'),('awg_panel.py','old panel 27'),('awg_manager.py','old backend 27'),('paired_access.py','old pairaccess 27'),('paired_panel.py','old pairpanel 27')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertIn('1.3.27',r.stdout);self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_27_failed_health_rollback(self):
        old={'manager.py':'old base 27','awg_panel.py':'old panel 27','awg_manager.py':'old backend 27','paired_access.py':'old pairaccess 27','paired_panel.py':'old pairpanel 27'}
        for name,value in old.items():(self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy(1);self.assertNotEqual(r.returncode,0)
        self.assertEqual({name:(self.app/name).read_text() for name in old},old)
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def prepare_32_archive(self):
        import tarfile,re
        root=pathlib.Path(__file__).resolve().parent
        archive=root.parent.parent/'release-bundles'/'Obhodus-Manager-1.3.32.tar.gz'
        if not archive.is_file():self.skipTest('Original archive available in full repository CI')
        constants={'BASE':'manager.py','PANEL':'awg_panel.py','BACKEND':'awg_manager.py','PAIRACCESS':'paired_access.py','PAIRPANEL':'paired_panel.py'}
        original=(root/'deploy_awg_manager.sh').read_text()
        fixture=(self.source/'deploy_awg_manager.sh').read_text()
        with tarfile.open(archive,'r:gz') as bundle:
            for tag,name in constants.items():
                data=bundle.extractfile(name).read()
                sha=hashlib.sha256(data).hexdigest()
                self.assertIn("EXPECTED_"+tag+"32='"+sha+"'",original)
                fixture=re.sub(r"EXPECTED_"+tag+r"32='[0-9a-f]+'","EXPECTED_"+tag+"32='"+sha+"'",fixture)
                (self.app/name).write_bytes(data)
        (self.source/'deploy_awg_manager.sh').write_text(fixture)
        (self.state/'paired-users.json').write_text('existing paired state')
        return constants
    def test_actual_32_archive_install_and_idempotent_rerun(self):
        constants=self.prepare_32_archive()
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('1.3.32 → 1.3.33',r.stdout)
        for name in constants.values():self.assertEqual((self.app/name).read_bytes(),(self.source/name).read_bytes())
        calls=(self.root/'calls').read_text();backups=sorted(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('уже установлен',r.stdout)
        self.assertEqual(sorted(self.root.glob('backup.*')),backups)
        self.assertEqual((self.root/'calls').read_text()[len(calls):],'systemctl is-active --quiet obhodus-manager.service\n')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_actual_32_both_rollbacks_preserve_live_state_and_intervening_changes(self):
        files=self.prepare_32_archive()
        def code():return {f:(self.app/f).read_bytes() for f in files.values()}
        before=code()
        for f in ['apply.json','paired-deletions.json','paired-receipts.json']:
            (self.state/f).write_text('{}')
        state={f:(self.state/f).read_bytes() for f in ('apply.json','paired-users.json','paired-deletions.json','paired-receipts.json','keys.txt','awg-manager/clients.json')}
        r=self.deploy(1)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(code(),before)
        self.assertTrue(all((self.state/f).read_bytes()==v for f,v in state.items()))
        pre=set(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr)
        backup,=set(self.root.glob('backup.*'))-pre
        self.assertEqual(backup.stat().st_mode&0o077,0)
        for f,v in state.items():
            copy=backup/'state'/f
            self.assertEqual(copy.read_bytes(),v)
            self.assertEqual(copy.stat().st_mode&0o077,0)
        current=code(); self.assertNotEqual(current,before)
        for f in ('keys.txt','paired-users.json','awg-manager/clients.json'):
            state[f]=b'changed since deployment'
            (self.state/f).write_bytes(state[f])
        rollback=backup/'rollback.sh'
        r=self.deploy(1,rollback)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(code(),current)
        r=self.deploy(0,rollback);self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(code(),before)
        self.assertTrue(all((self.state/f).read_bytes()==v for f,v in state.items()))
        self.assertNotEqual(self.deploy(0,rollback).returncode,0)
        for line in (self.root/'calls').read_text().splitlines():
            if line.startswith(('systemctl stop','systemctl restart')):
                self.assertEqual(line.split()[-1],'obhodus-manager.service')
            self.assertFalse(line.startswith(('docker restart','docker stop')))
    def test_actual_31_archive_install_and_idempotent_rerun(self):
        import tarfile,re
        root=pathlib.Path(__file__).resolve().parent
        archive=root.parent.parent/'release-bundles'/'Obhodus-Manager-1.3.31.tar.gz'
        if not archive.is_file():self.skipTest('Original archive available in full repository CI')
        constants={'BASE':'manager.py','PANEL':'awg_panel.py','BACKEND':'awg_manager.py','PAIRACCESS':'paired_access.py','PAIRPANEL':'paired_panel.py'}
        original=(root/'deploy_awg_manager.sh').read_text()
        fixture=(self.source/'deploy_awg_manager.sh').read_text()
        with tarfile.open(archive,'r:gz') as bundle:
            for tag,name in constants.items():
                data=bundle.extractfile(name).read()
                sha=hashlib.sha256(data).hexdigest()
                self.assertIn("EXPECTED_"+tag+"31='"+sha+"'",original)
                fixture=re.sub(r"EXPECTED_"+tag+r"31='[0-9a-f]+'","EXPECTED_"+tag+"31='"+sha+"'",fixture)
                (self.app/name).write_bytes(data)
        (self.source/'deploy_awg_manager.sh').write_text(fixture)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('1.3.31 → 1.3.33',r.stdout)
        for name in constants.values():self.assertEqual((self.app/name).read_bytes(),(self.source/name).read_bytes())
        calls=(self.root/'calls').read_text();backups=sorted(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('уже установлен',r.stdout)
        self.assertEqual(sorted(self.root.glob('backup.*')),backups)
        self.assertEqual((self.root/'calls').read_text()[len(calls):],'systemctl is-active --quiet obhodus-manager.service\n')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_actual_30_archive_install_and_idempotent_rerun(self):
        import tarfile,re
        root=pathlib.Path(__file__).resolve().parent
        archive=root.parent.parent/'release-bundles'/'Obhodus-Manager-1.3.30.tar.gz'
        if not archive.is_file():self.skipTest('Original archive available in full repository CI')
        constants={'BASE':'manager.py','PANEL':'awg_panel.py','BACKEND':'awg_manager.py','PAIRACCESS':'paired_access.py','PAIRPANEL':'paired_panel.py'}
        original=(root/'deploy_awg_manager.sh').read_text()
        fixture=(self.source/'deploy_awg_manager.sh').read_text()
        with tarfile.open(archive,'r:gz') as bundle:
            for tag,name in constants.items():
                data=bundle.extractfile(name).read()
                sha=hashlib.sha256(data).hexdigest()
                self.assertIn("EXPECTED_"+tag+"30='"+sha+"'",original)
                fixture=re.sub(r"EXPECTED_"+tag+r"30='[0-9a-f]+'","EXPECTED_"+tag+"30='"+sha+"'",fixture)
                (self.app/name).write_bytes(data)
        (self.source/'deploy_awg_manager.sh').write_text(fixture)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('1.3.30 → 1.3.33',r.stdout)
        for name in constants.values():self.assertEqual((self.app/name).read_bytes(),(self.source/name).read_bytes())
        calls=(self.root/'calls').read_text();backups=sorted(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('уже установлен',r.stdout)
        self.assertEqual(sorted(self.root.glob('backup.*')),backups)
        self.assertEqual((self.root/'calls').read_text()[len(calls):],'systemctl is-active --quiet obhodus-manager.service\n')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_actual_29_archive_install_and_idempotent_rerun(self):
        import tarfile,re
        root=pathlib.Path(__file__).resolve().parent
        archive=root.parent.parent/'release-bundles'/'Obhodus-Manager-1.3.29.tar.gz'
        if not archive.is_file():self.skipTest('Original archive available in full repository CI')
        constants={'BASE':'manager.py','PANEL':'awg_panel.py','BACKEND':'awg_manager.py','PAIRACCESS':'paired_access.py','PAIRPANEL':'paired_panel.py'}
        original=(root/'deploy_awg_manager.sh').read_text()
        fixture=(self.source/'deploy_awg_manager.sh').read_text()
        with tarfile.open(archive,'r:gz') as bundle:
            for tag,name in constants.items():
                data=bundle.extractfile(name).read()
                sha=hashlib.sha256(data).hexdigest()
                self.assertIn("EXPECTED_"+tag+"29='"+sha+"'",original)
                fixture=re.sub(r"EXPECTED_"+tag+r"29='[0-9a-f]+'","EXPECTED_"+tag+"29='"+sha+"'",fixture)
                (self.app/name).write_bytes(data)
        (self.source/'deploy_awg_manager.sh').write_text(fixture)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('1.3.29 → 1.3.33',r.stdout)
        for name in constants.values():self.assertEqual((self.app/name).read_bytes(),(self.source/name).read_bytes())
        calls=(self.root/'calls').read_text();backups=sorted(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('уже установлен',r.stdout)
        self.assertEqual(sorted(self.root.glob('backup.*')),backups)
        self.assertEqual((self.root/'calls').read_text()[len(calls):],'systemctl is-active --quiet obhodus-manager.service\n')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_actual_27_archive_install_and_idempotent_rerun(self):
        import tarfile,re
        root=pathlib.Path(__file__).resolve().parent
        archive=root.parent.parent/'release-bundles'/'Obhodus-Manager-1.3.27.tar.gz'
        if not archive.is_file():self.skipTest('Original archive available in full repository CI')
        constants={'BASE':'manager.py','PANEL':'awg_panel.py','BACKEND':'awg_manager.py','PAIRACCESS':'paired_access.py','PAIRPANEL':'paired_panel.py'}
        original=(root/'deploy_awg_manager.sh').read_text()
        fixture=(self.source/'deploy_awg_manager.sh').read_text()
        with tarfile.open(archive,'r:gz') as bundle:
            for tag,name in constants.items():
                data=bundle.extractfile(name).read()
                sha=hashlib.sha256(data).hexdigest()
                self.assertIn("EXPECTED_"+tag+"27='"+sha+"'",original)
                fixture=re.sub(r"EXPECTED_"+tag+r"27='[0-9a-f]+'","EXPECTED_"+tag+"27='"+sha+"'",fixture)
                (self.app/name).write_bytes(data)
        (self.source/'deploy_awg_manager.sh').write_text(fixture)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('1.3.27 → 1.3.33',r.stdout)
        for name in constants.values():self.assertEqual((self.app/name).read_bytes(),(self.source/name).read_bytes())
        calls=(self.root/'calls').read_text();backups=sorted(self.root.glob('backup.*'))
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('уже установлен',r.stdout)
        self.assertEqual(sorted(self.root.glob('backup.*')),backups)
        self.assertEqual((self.root/'calls').read_text()[len(calls):],'systemctl is-active --quiet obhodus-manager.service\n')
        self.assertEqual((self.state/'keys.txt').read_text(),'untouched')
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_exact_25_upgrade_preserves_paired_and_template_state(self):
        for name,value in [('manager.py','old manager 25'),('awg_panel.py','old panel 25'),('awg_manager.py','old backend 25'),('paired_access.py','old pairs access 25'),('paired_panel.py','old pairs panel 25')]:
            (self.app/name).write_text(value)
        (self.state/'paired-users.json').write_text('existing paired state')
        r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state');self.assertEqual((self.state/'awg-manager'/'clients.json').read_text(),'private fixture')
    def test_exact_24_upgrade_preserves_paired_and_template_state(self):
        self.prepare24();r=self.deploy();self.assertEqual(r.returncode,0,r.stderr);self.assertIn('MANAGER 1.3.33 READY',r.stdout)
        self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state');self.assertEqual((self.state/'awg-manager'/'clients.json').read_text(),'private fixture')
    def test_exact_24_rollback_restores_all_five_files(self):
        self.prepare24();r=self.deploy(1);self.assertNotEqual(r.returncode,0)
        self.assertEqual((self.app/'paired_access.py').read_text(),'old pairs access');self.assertEqual((self.app/'paired_panel.py').read_text(),'old pairs panel');self.assertEqual((self.app/'manager.py').read_text(),'old manager 24');self.assertEqual((self.state/'paired-users.json').read_text(),'existing paired state')
    def test_mixed_base_is_rejected(self):
        self.prepare24();(self.app/'awg_panel.py').write_text('old panel');r=self.deploy();self.assertNotEqual(r.returncode,0);self.assertFalse((self.root/'calls').exists())
if __name__=='__main__':unittest.main()
