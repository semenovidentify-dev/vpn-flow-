package org.olcbox.app.ui.activities

import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.layout.onGloballyPositioned

/** Report the actual visible measured artwork bounds, not a percent of the
 * display. The outer Android pointer recognizer uses this passive geometry;
 * neither art nor CTA creates a competing horizontal pointer handler. */
internal val LocalHomeSettingsArtworkBounds369=compositionLocalOf<(Rect)->Unit>{ { _:Rect -> } }
internal fun Modifier.reportHomeSettingsArtwork369(report:(Rect)->Unit)=onGloballyPositioned{
    report(it.boundsInRoot())
}
