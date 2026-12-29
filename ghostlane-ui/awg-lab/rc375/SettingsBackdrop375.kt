package org.olcbox.app.ui.features.home

import kotlin.math.abs
import kotlin.math.pow

/** One continuous progress for all layers. Home controls are below the veil,
 * so their actual visible alpha is (1-s)^2, not their layer alpha alone.
 * The incoming content uses the complementary s^2 curve: no delayed gate,
 * no readable control/content overlap, and zero derivative at both ends. */
internal fun settingsBackdrop375(hidden:Float,moving:Boolean,widthPx:Float,dpPx:Float,
                                  blurCapable:Boolean,reduced:Boolean):SettingsBackdrop374 {
    val h=hidden.coerceIn(0f,1f)
    val o=1f-h
    val s=o*o*(3f-2f*o)
    val remain=1f-s
    val useBlur=moving && blurCapable && !reduced && o>0f && o<1f
    // Art blur rises and falls with the same material progress. Menu blur
    // ramps in while almost invisible, then smoothly decreases as it emerges.
    val art=if(useBlur)14f*dpPx*4f*s*remain else 0f
    val menu=if(useBlur)18f*dpPx*remain*(1f-remain.pow(10)) else 0f
    return SettingsBackdrop374(widthPx*h,s,remain,art,s*s,menu)
}

/** The finger still owns translation directly; only the finite settle is eased.
 * A short cancelled pull gets time to return without snapping the CTA/material. */
internal fun settingsSettleDuration375(remaining:Float):Int =
    (250f+210f*abs(remaining).coerceIn(0f,1f)).toInt()
