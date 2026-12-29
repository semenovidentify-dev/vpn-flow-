#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).parent
BASE='9b91add77cc5823259365b340df5ade5d905f827'
E=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rep(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
def control(s):
 s=rep(s,'import android.content.Intent\n','import android.content.Intent\nimport android.os.SystemClock\nimport kotlinx.coroutines.flow.MutableStateFlow\nimport kotlinx.coroutines.flow.asStateFlow\n')
 s=rep(s,'    private val pending=java.util.concurrent.atomic.AtomicLong()\n    fun release(token:Long){if(token!=0L)pending.compareAndSet(token,0L)}',
 '''    // Same CAS admission token and service release: expose the accepted dispatch
    // route to the tile without polling or publishing a false connected phase.
    private val pending=MutableStateFlow<StartDispatch107?>(null)
    val startDispatch107=pending.asStateFlow()
    fun release(token:Long){
        val current=pending.value
        if(token!=0L&&current?.token==token)pending.compareAndSet(current,null)
    }''')
 s=rep(s,'        if(!pending.compareAndSet(0L,token))return false',
 '''        val dispatch=StartDispatch107(token,if(wifi)AdaptiveRoute369.Wifi else AdaptiveRoute369.Lte,
            SystemClock.elapsedRealtime()+TILE_DISPATCH_WINDOW_107,globalPhase(OlcboxVpnState.status.value)==ObhodusPhase.Failed)
        if(!pending.compareAndSet(null,dispatch))return false''')
 return s
def main():
 t=Path(sys.argv[1]);out=Path(sys.argv[2])
 files={E/'AdaptiveTile369.kt':'70c94ec1963f782ff14d45ac93be14ccfb525691c0efbd7f06a8d4e340f8c25a',E/'AdaptiveRouteControl369.kt':'29ec8d2d7bc045a339cc35f0309cb1e2721cf7655d19fb68b8816eceea622916'}
 for p,h in files.items():assert sha(t/p)==h,(p,sha(t/p),h)
 tile=t/E/'AdaptiveTile369.kt';ctrl=t/E/'AdaptiveRouteControl369.kt'
 ctrl.write_text(control(ctrl.read_text()));tile.write_bytes((ROOT/tile.name).read_bytes())
 p=t/E/'TilePresentation107.kt';assert not p.exists();p.write_bytes((ROOT/p.name).read_bytes())
 # Preserve the route admission, release, actual owner and stop service paths.
 c=ctrl.read_text()
 assert c.count('val ok=AwgControlLab.request(context,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE,adaptiveToken=token)')==1
 assert c.count('if(!ok)release(token)')==1 and c.count('action=OlcboxVpnActions.ACTION_STOP_VPN')==1
 assert 'if(!canStart(context,wifi))return false' in c and 'pending.compareAndSet(null,dispatch)' in c
 s=tile.read_text();assert 'tile.updateTile()' in s and 'TileState107.Unavailable->Tile.STATE_UNAVAILABLE' in s and s.rstrip().endswith('renderNow107()\n }\n}')
 assert 'override fun onStopListening(){release();super.onStopListening()}' in s and 'listening?.cancel()' in s
 assert s.count('delay(')==1 and 'while(' not in s and 'Timer(' not in s
 out.write_text(json.dumps({'schema':1,'base':BASE,'version':'1.0.7','version_code':101016,'before':{str(k):v for k,v in files.items()},'after':{str(k):sha(t/k) for k in [*files,E/'TilePresentation107.kt']},'dispatch_gap_ms':4000,'same_cas_token_service_admission':True,'gray_real_pending':True,'visible_only_single_deadline':True,'no_vpn_service_or_manifest_change':True},sort_keys=True,indent=2)+'\n')
 print('OBHODUS107_EXACT_QS_PENDING_PRESENTATION_SOURCE_PASS')
if __name__=='__main__':main()
