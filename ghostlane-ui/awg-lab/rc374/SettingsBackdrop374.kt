package org.olcbox.app.ui.features.home

/** A stationary material veil and two independently composited content layers.
 * Shared fraction is the real root drag/settle, never an independent clock. */
internal data class SettingsBackdrop374(
    val contentTranslationPx:Float,
    val backdropAlpha:Float,
    val homeControlsAlpha:Float,
    val artBlurPx:Float,
    val contentAlpha:Float,
    val contentBlurPx:Float
)
internal fun smooth374(start:Float,end:Float,value:Float):Float {
    val t=((value-start)/(end-start)).coerceIn(0f,1f)
    return t*t*(3f-2f*t)
}
internal fun settingsBackdrop374(hidden:Float,moving:Boolean,widthPx:Float,dpPx:Float,
                                  blurCapable:Boolean,reduced:Boolean):SettingsBackdrop374 {
    val h=hidden.coerceIn(0f,1f)
    val o=1f-h
    if(o<=0f)return SettingsBackdrop374(widthPx,0f,1f,0f,0f,0f)
    if(o>=1f)return SettingsBackdrop374(0f,1f,0f,0f,1f,0f)
    if(!moving||reduced)return SettingsBackdrop374(widthPx*h,1f,0f,0f,1f,0f)
    // Home controls disappear before the settings text begins to emerge.
    val veil=smooth374(0f,.72f,o)
    val controls=1f-smooth374(0f,.30f,o)
    val content=smooth374(.30f,1f,o)
    val artBlur=if(blurCapable)14f*dpPx*smooth374(0f,.32f,o)*(1f-smooth374(.62f,.90f,o)) else 0f
    val contentBlur=if(blurCapable&&content>0f)18f*dpPx*h else 0f
    return SettingsBackdrop374(widthPx*h,veil,controls,artBlur,content,contentBlur)
}
