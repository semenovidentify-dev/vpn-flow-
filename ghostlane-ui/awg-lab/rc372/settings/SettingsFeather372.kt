package org.olcbox.app.ui.features.home

import kotlin.math.PI
import kotlin.math.sin

/** Visual state only; settings gesture owns the same fraction in both directions. */
internal data class SettingsFeather372(
    val translationPx: Float, val homeAlpha: Float, val homeBlurPx: Float,
    val featherPx: Float, val sheetAlpha: Float
)

internal fun settingsFeather372(
    hidden: Float, moving: Boolean, widthPx: Float, dpPx: Float,
    blurCapable: Boolean, reduced: Boolean
): SettingsFeather372 {
    val h = hidden.coerceIn(0f, 1f)
    val o = 1f - h
    val inMotion = moving && !reduced && o > 0f && o < 1f
    val envelope = if (inMotion) sin(PI * o).toFloat().coerceIn(0f, 1f) else 0f
    val smooth = o * o * (3f - 2f * o)
    // Peak softness in the middle; both endpoints have precisely zero blur and feather.
    // No tint/dimming of the underlying artwork; offscreen only during transition.
    return SettingsFeather372(
        widthPx * h, 1f, if (blurCapable) 5f * dpPx * envelope else 0f,
        minOf(widthPx * o, 22f * dpPx * envelope),
        if (inMotion) .86f + .14f * smooth else 1f
    )
}
