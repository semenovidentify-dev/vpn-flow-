#!/usr/bin/env python3
"""Restore the original four scenarios plus failure/reverse, on real observed UI states."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src"
p=root/"commonMain/kotlin/org/olcbox/app/ui/features/home/ObhodusMotion.kt"
s=p.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old))
 s=s.replace(old,new,1)
replace("    private var selected: ObhodusScenario? = null","    private var selected: ObhodusScenario? = null\n    private var lastAutoScenario = -1")
replace("        selected = ObhodusScenario.entries[pick]","        selected = ObhodusScenario.entries[pick]\n        lastAutoScenario = pick")
replace("fun observe(phase: ObhodusPhase, visible: Boolean): ObhodusMotionPlan","fun observe(phase: ObhodusPhase, visible: Boolean, autoMotion: Boolean = false): ObhodusMotionPlan")
replace("        val scenario = selected","        // A visible dual-route transport may begin via a tile or a service-state change.\n        // Never start animation on background/resume or a repeated same-state callback.\n        if(autoMotion && continuouslyVisible && phase==ObhodusPhase.Connecting && old!=phase && selected==null) begin(lastAutoScenario)\n        val scenario = selected")
p.write_text(s)
p=root/"commonMain/kotlin/org/olcbox/app/ui/features/home/ObhodusArtwork.kt"
s=p.read_text()
replace("    modifier: Modifier = Modifier\n) {","    modifier: Modifier = Modifier,\n    autoMotion: Boolean = false\n) {")
replace("    LaunchedEffect(phase, visible, revision, session) {","    LaunchedEffect(phase, visible, revision, session, autoMotion) {")
replace("        val next = session.observe(phase, visible)","        val next = session.observe(phase, visible, autoMotion)")
p.write_text(s)
p=root/"commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusMotionTest.kt"
s=p.read_text()
at=s.index("    @Test fun noImmediateRepeatsAndAllFourScenarios()")
s=s[:at]+'''    @Test fun dualRouteObservedTransitionsRestoreOriginalAnimations() {
        val session = fresh()
        var last: ObhodusScenario? = null
        repeat(40) {
            val waiting=session.observe(connecting,true,autoMotion=true)
            assertEquals(ObhodusMotionKind.Waiting,waiting.kind)
            assertNotEquals(last,waiting.scenario)
            last=waiting.scenario
            assertEquals(waiting,session.observe(connecting,true,autoMotion=true))
            if(it%2==0){
                assertEquals(ObhodusMotionKind.Success,session.observe(connected,true,autoMotion=true).kind)
                assertEquals(ObhodusMotionKind.Static,session.observe(connected,true,autoMotion=true).kind)
                assertEquals(ObhodusMotionKind.Reverse,session.observe(idle,true,autoMotion=true).kind)
            }else{
                assertEquals(ObhodusMotionKind.Failure,session.observe(ObhodusPhase.Failed,true,autoMotion=true).kind)
                assertEquals(ObhodusMotionKind.Static,session.observe(ObhodusPhase.Failed,true,autoMotion=true).kind)
                session.observe(idle,true,autoMotion=true)
            }
        }
        val background=fresh()
        assertEquals(ObhodusMotionKind.Static,background.observe(connecting,false,autoMotion=true).kind)
        assertEquals(ObhodusMotionKind.Static,background.observe(connecting,true,autoMotion=true).kind)
        assertEquals(ObhodusMotionKind.Static,background.observe(connected,true,autoMotion=true).kind)
    }

'''+s[at:]
p.write_text(s)
print("AWG_RESTORE_ORIGINAL_FOUR_MOTIONS_SUCCESS_FAILURE_REVERSE_AND_VISIBILITY_TEST")
