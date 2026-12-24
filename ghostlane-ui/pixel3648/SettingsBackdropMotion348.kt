package org.olcbox.app.ui.activities

/** Bounded blur ramp shared by the actual settings transition and tests. */
internal object SettingsBackdropMotion348 {
    const val MAX_STEP = 8
    const val STEP_DP = 0.5f
    const val STIFFNESS = 900f

    fun step(hiddenFraction: Float): Int {
        if (!hiddenFraction.isFinite()) return 0
        val progress = 1f - hiddenFraction.coerceIn(0f, 1f)
        val eased = progress * progress * (3f - 2f * progress)
        return (eased * MAX_STEP + 0.5f).toInt().coerceIn(0, MAX_STEP)
    }
}
