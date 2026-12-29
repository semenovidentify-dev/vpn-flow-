#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,sys
ROOT=Path(__file__).resolve().parent
BASE='328eebcf73da0316d00129b5bea3d4f755c7d979'
H='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
R='sharedUI/src/commonMain/composeResources/files/optical_ripple'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify_source(p):
 s=p.read_text()
 assert 'LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)' in s
 assert '},blocked,globallyConfirmed)' in s
 assert 'rippleStage101(actual,oldStage,visible,reduce,ready)' in s
 assert 'if(portal.actual==RingMode37.Off){strip101(s.off);return@registeredFull37}' in s
 assert 'if(portal.actual==RingMode37.Pending)' in s and 'check(rippleMayShowLime101(portal.actual))' in s
 assert 'if(!portal.visible){staticOn101(s);return@registeredFull37}' in s
 assert 'snapshotFlow{session.pendingAtlas}.first{it!=null}' in s
 assert 'withContext(Dispatchers.Default)' in s and 'MotionDurationScale' in s
 assert 'while(isActive&&session.stage==RippleStage101.Pending)' in s
 assert 'while(isActive&&session.stage==RippleStage101.Finishing)' in s
 assert 'session.pendingAtlas=null;session.finishAtlas=null' in s and 'delay(33L)' in s
 assert 'imageResource(' not in s and 'MediaPlayer' not in s and 'ExoPlayer' not in s
 assert 'portal37_full_' not in s and 'portal37_frost_' not in s
 frost=s.split('internal fun PortalFrost37',1)[1]
 assert 'pendingMs' not in frost and 'finishMs' in frost
 assert s.count('loadRipple101(')==7 and s.count('decodeToImageBitmap()')==1
def main():
 target=Path(sys.argv[1]); receipt=Path(sys.argv[2])
 meta=json.loads((ROOT/'asset-receipt.json').read_text())
 assert meta['base']==BASE
 source=target/H/'FullPortal37.kt'
 assert sha(source)=='a83b1b6fd702f84a4b5257df01bf97b1782e62779f502fb63c87dcd4860e5bd5'
 entry=target/H/'HomeScreenContent.kt'
 assert sha(entry)=='428483e5caed8f51121e23ebdc53a8734f59460e1b74a7e0e29129bc463dfed3'
 e=entry.read_text()
 assert 'globallyConfirmed=routes.servicePhase==ObhodusPhase.Connected&&adaptive369?.active==true' in e
 assert 'FullPortalArtwork37(portal37,Modifier.matchParentSize().capturePortalBounds37' in e
 assert 'PortalFrost37(portal37,fullPortalBounds37,cardBounds37' in e
 files=['FullPortal37.kt','RipplePolicy101.kt']
 for n in files:
  p=ROOT/n; assert sha(p)==meta['source_sha256'][n]
  shutil.copyfile(p,target/H/n)
 verify_source(source)
 resources=target/R
 assert not resources.exists();resources.mkdir(parents=True)
 for name,info in meta['assets'].items():
  p=ROOT/'assets'/name
  assert p.stat().st_size==info['bytes'] and sha(p)==info['sha256']
  shutil.copyfile(p,resources/name)
 assert sha(entry)==meta['home_entry_sha256']
 receipt.write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
 print('OBHODUS101_EXACT_1_0_ENTRY_ONLY_RIPPLE_RESOURCE_SOURCE_PASS')
if __name__=='__main__':main()
