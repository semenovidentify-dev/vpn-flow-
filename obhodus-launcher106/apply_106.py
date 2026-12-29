#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,re,shutil,sys,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
BASE='02733023966bfc0cd1d4d7f9364b9235acd2fcd2'
A=Path('androidApp/src/main')
K=A/'kotlin/org/olcbox/app'
R=A/'res'
T=Path('androidApp/src/test/kotlin/org/olcbox/app')
S=Path('sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/AutomationReceiverSourceTest.kt')
N='{http://schemas.android.com/apk/res/android}'
DENSITIES={'mdpi':48,'hdpi':72,'xhdpi':96,'xxhdpi':144,'xxxhdpi':192}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def once(s,old,new):
 assert s.count(old)==1,old
 return s.replace(old,new)
def launch_gate(root):
 app=root.find('application'); assert app is not None
 assert not app.findall('activity-alias')
 launch=[]
 for c in app.findall('activity'):
  for f in c.findall('intent-filter'):
   if 'android.intent.category.LAUNCHER' in [e.get(N+'name') for e in f.findall('category')]:
    assert 'android.intent.action.MAIN' in [e.get(N+'name') for e in f.findall('action')]
    launch.append(c)
 assert len(launch)==1
 c=launch[0]
 assert c.get(N+'name') in ('.AppActivity','org.olcbox.app.AppActivity')
 assert c.get(N+'exported')=='true' and c.get(N+'enabled','true')=='true'
 assert c.get(N+'launchMode') in ('singleInstance','3')
 assert not any('SeasonalLauncher' in e.get(N+'name','') for e in app.iter())
 return app
def manifest(s):
 block=(ROOT/'seasonal-manifest-block.txt').read_text()
 t=once(s,block,'')
 t=once(t,'    <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />\n','')
 t=once(t,'android:roundIcon="@drawable/vpnflow_launcher"','android:roundIcon="@drawable/vpnflow_launcher_round"')
 t=once(t,'                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />','                <category android:name="android.intent.category.LAUNCHER" />\n                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />')
 launch_gate(ET.fromstring(t))
 return t
def tests(s):
 old=['org.olcbox.app.SeasonalLauncherNormal347','org.olcbox.app.SeasonalLauncherHoliday347','org.olcbox.app.SeasonalLauncherCutoffJob347']
 a=s.index('setOf(',s.index('fun theExportedComponentsAreExactlyTheKnownOnes'))
 b=s.index('),',a)+1
 expected=s[a:b]
 changed=expected
 for name in old:
  changed,n=re.subn(r',\s*"'+re.escape(name)+r'"','',changed)
  assert n==1,name
 t=s[:a]+changed+s[b:]
 a=t.index('    fun seasonalLauncherExposureIsPurposeLimited()')
 b=t.index('    @Test',a)
 t=t[:a]+'''    fun permanentLauncherIsSingleAndSeasonalComponentsAbsent() {
        val text = manifest()
        val tags = startTags(text)
        assertFalse(tags.any { "SeasonalLauncher" in nameOf(it) || it.startsWith("<activity-alias") })
        val entry = tags.single { nameOf(it) == ".AppActivity" }
        assertTrue("android:exported=\\\"true\\\"" in entry)
        assertFalse("android:enabled=\\\"false\\\"" in entry)
        val block = text.substring(text.indexOf(entry)).substringBefore("</activity>")
        assertEquals(1, Regex("android.intent.category.LAUNCHER").findAll(block).count())
        val components = text.substringAfter("<application")
        assertEquals(1, Regex("android.intent.category.LAUNCHER").findAll(components).count())
        assertTrue("android.intent.action.MAIN" in block && "android.intent.category.LEANBACK_LAUNCHER" in block)
        assertFalse("android.permission.SCHEDULE_EXACT_ALARM" in text || "android.permission.USE_EXACT_ALARM" in text)
    }

'''+t[b:]
 assert 'SeasonalLauncherNormal347' not in t and 'SeasonalLauncherHoliday347' not in t
 return t
def adaptive(mono):
 return '<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n    <background android:drawable="@drawable/vpnflow_launcher_bg"/>\n    <foreground android:drawable="@drawable/vpnflow_launcher_fg"/>\n'+('    <monochrome android:drawable="@drawable/obhodus_monochrome"/>\n' if mono else '')+'</adaptive-icon>\n'
def assets():
 p=ROOT/'assets'; receipt=json.loads((p/'receipt.json').read_text()); assert receipt['approved']=='04-double'
 files={R/'drawable-xxxhdpi/vpnflow_launcher_bg.png':'adaptive-background.png',R/'drawable-xxxhdpi/vpnflow_launcher_fg.png':'adaptive-foreground.png',R/'drawable/obhodus_monochrome.xml':'adaptive-monochrome.xml'}
 for density in DENSITIES:
  for suffix,shape in (('','square'),('_round','round')):
   files[R/f'drawable-{density}/vpnflow_launcher{suffix}.png']=f'legacy-density/{density}/legacy-{shape}.png'
 for src in list(files.values())+['approved-04-double.svg']:
  assert sha(p/src)==receipt['hashes'][src],src
 return files
def main():
 target=Path(sys.argv[1]);out=Path(sys.argv[2])
 files=assets()
 changed={}; removed={}
 def replace(path,new):
  p=target/path;assert p.is_file();before=sha(p);p.write_text(new(p.read_text()));changed[str(path)]=[before,sha(p)]
 def delete(path):
  p=target/path;assert p.is_file(),path;removed[str(path)]=sha(p);p.unlink()
 replace(A/'AndroidManifest.xml',manifest)
 def activity(s):
  old='        SeasonalLauncherController347.onEntry(applicationContext)\n'
  assert s.count(old)==2
  return s.replace(old,'')
 replace(K/'AppActivity.kt',activity)
 replace(K/'App.kt',lambda s:once(s,'        appContext = applicationContext\n','        appContext = applicationContext\n        PermanentLauncherMigration106.cleanup(applicationContext)\n'))
 replace(S,tests)
 for path in [K/'SeasonalLauncher347.kt',K/'SeasonalLauncherPolicy347.kt',T/'SeasonalLauncherPolicy347Test.kt',R/'drawable-nodpi/seasonal_launcher_raster_347.jpg',R/'drawable-v26/seasonal_launcher_347.xml',R/'drawable/seasonal_launcher_347.xml',R/'values-v33/seasonal_launcher_347.xml',R/'values/seasonal_launcher_347.xml',R/'drawable/vpnflow_launcher.xml',R/'drawable-v26/vpnflow_launcher.xml',R/'drawable-v33/vpnflow_launcher.xml',R/'drawable/vpnflow_launcher_bg.xml',R/'drawable/vpnflow_launcher_fg.xml',R/'drawable/obhodus_monochrome.xml']:
  delete(path)
 added={}
 def copy(path,src):
  p=target/path;assert not p.exists(),path;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,p);added[str(path)]=sha(p)
 for name in ('PermanentLauncherMigration106.kt','LauncherMigrationPolicy106.kt'):copy(K/name,ROOT/name)
 copy(T/'LauncherMigrationPolicy106Test.kt',ROOT/'LauncherMigrationPolicy106Test.kt')
 for path,src in files.items():copy(path,ROOT/'assets'/src)
 for api in (26,33):
  for suffix in ('','_round'):
   path=R/f'drawable-anydpi-v{api}/vpnflow_launcher{suffix}.xml'
   p=target/path;assert not p.exists();p.parent.mkdir(parents=True,exist_ok=True);p.write_text(adaptive(api==33));added[str(path)]=sha(p)
 assert not any('seasonal_launcher' in p.name for p in (target/R).rglob('*'))
 assert not any('SeasonalLauncher' in p.name for p in (target/A/'kotlin').rglob('*'))
 # Independent scope guard: no scheduling/component mutations introduced.
 m=(target/K/'PermanentLauncherMigration106.kt').read_text()
 assert 'getPendingJob(LauncherMigrationPolicy106.oldJobId)' in m and 'scheduler?.cancel(job.id)' in m and 'deleteSharedPreferences(LauncherMigrationPolicy106.oldPreferences)' in m
 assert not any(x in m for x in ('schedule(', 'cancelAll(', 'setComponentEnabledSetting','AlarmManager','delay('))
 out.write_text(json.dumps({'schema':1,'base':BASE,'version':'1.0.6','version_code':101015,'approved':'04-double','changed':changed,'removed':removed,'added':added,'legacy_job_id':34710,'one_permanent_launcher':True,'no_new_background_schedule':True},sort_keys=True,indent=2)+'\n')
 print('OBHODUS106_SINGLE_PERMANENT_APP_ACTIVITY_AND_EXACT_ASSETS_SOURCE_PASS')
if __name__=='__main__':main()
