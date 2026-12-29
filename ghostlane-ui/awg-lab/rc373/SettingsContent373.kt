package org.olcbox.app.ui.features.home

/** Full settings sheet, not merely its edge. Fraction comes from the same
 * pointer/settle state as translation, so reverse and cancelled gestures retrace. */
internal data class SettingsContent373(
    val translationPx: Float, val featherPx: Float,
    val sheetAlpha: Float, val contentBlurPx: Float
)

internal fun settingsContent373(
    hidden: Float, moving: Boolean, widthPx: Float, dpPx: Float,
    blurCapable: Boolean, reduced: Boolean
): SettingsContent373 {
    val h=hidden.coerceIn(0f,1f)
    val o=1f-h
    val inMotion=moving && !reduced && o>0f && o<1f
    val edge=settingsFeather372(h,moving,widthPx,dpPx,blurCapable,reduced).featherPx
    val alpha=when {
        o<=0f -> 0f
        !inMotion -> 1f
        else -> o * (0.65f + 0.35f*o)
    }
    // A single, clamped GPU blur of the entire settings sheet. At endpoints,
    // reduced motion and older Android there is no effect or forced offscreen layer.
    val blur=if(blurCapable && inMotion) 18f*dpPx*h else 0f
    return SettingsContent373(widthPx*h,edge,alpha,blur)
}
