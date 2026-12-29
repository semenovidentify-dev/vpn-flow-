package org.olcbox.app.ui.features.home

/** Direct Android home no longer displays elapsed time. Other existing
 * dashboards keep their own timer; service timestamps/diagnostics stay live. */
internal fun homeDurationTick378(connected:Boolean,flowDashboard:Boolean,homeVisible:Boolean,
                                 directAdaptive:Boolean):Boolean=
    connected && !directAdaptive && (!flowDashboard || homeVisible)

/** Keep existing active Stop and available Start style, extend the same lime
 * to actionable setup only. Disabled, system-managed, Wait and Cancel stay neutral. */
internal fun homeCtaAccent378(raised:Boolean,enabled:Boolean,choice:AdaptiveChoice369,
                              setup:SetupPresentation376):Boolean=
    enabled && (choice.active || raised && (choice.action==AdaptiveAction369.Start ||
        choice.action==AdaptiveAction369.Configure || setup==SetupPresentation376.ConfigureVpn))

internal fun homeStatusHeight378(touchDp:Float,fontScale:Float):Float =
    touchDp*maxOf(1f,fontScale)

/** Press feedback changes only a small foreground-independent background tone.
 * It never changes size, route, text or animation while at rest. Compose handles
 * the platform motion duration scale (zero snaps the finite tween). */
internal fun homePressDuration378(pressed:Boolean):Int=if(pressed)90 else 130
internal fun homePressTone378(enabled:Boolean,fraction:Float):Float =
    if(enabled) .075f*fraction.coerceIn(0f,1f) else 0f
