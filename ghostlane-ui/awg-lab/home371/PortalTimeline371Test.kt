package org.olcbox.app.ui.features.home

fun main() {
    var count=0
    for(phase in ObhodusPhase.entries) for(blocked in listOf(false,true)) for(beat in -2..99) {
        val frame=portalFrame371(phase,blocked,beat)
        check((frame==PortalFrame371.On)==(phase==ObhodusPhase.Connected&&!blocked))
        if(blocked||phase in listOf(ObhodusPhase.Disconnected,ObhodusPhase.Stopping,ObhodusPhase.Failed))check(frame==PortalFrame371.Off)
        if(portalPending371(phase,blocked)){
            check(frame==when {beat<0->PortalFrame371.Off;beat==0->PortalFrame371.First;beat==1->PortalFrame371.Second;else->PortalFrame371.Hold})
        }
        count++
    }
    check(PortalBeatMillis371 in 500L..1200L)
    println("AWG371_PORTAL_TRUTHFUL_BOUNDED_PHASE_MATRIX_PASS $count")
    check(!primaryDragReject371(0f,0f,8f,1))
    check(!primaryDragReject371(3f,4f,8f,1))
    for(sign in listOf(-1f,1f)) {
        check(primaryDragReject371(sign*300f,0f,8f,1))
        check(primaryDragReject371(0f,sign*300f,8f,1))
        check(primaryDragReject371(sign*6f,sign*6f,8f,1))
        check(primaryDragReject371(sign*8f,0f,8f,1))
    }
    check(primaryDragReject371(0f,0f,8f,2))
    println("AWG371_PRIMARY_DRAG_GUARD_MATRIX_PASS")
}
