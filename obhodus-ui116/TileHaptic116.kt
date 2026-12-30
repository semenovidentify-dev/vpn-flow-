package org.olcbox.app.vpn.service.engine

@Suppress("DEPRECATION")
internal fun runTileHaptic116(context:android.content.Context,accepted:Boolean,listening:Boolean,now:Long,last:Long?):Boolean {
    if(android.os.Build.VERSION.SDK_INT<29)return false
    return runCatching {
        val interactive=context.getSystemService(android.os.PowerManager::class.java)?.isInteractive==true
        val enabled=android.provider.Settings.System.getInt(context.contentResolver,android.provider.Settings.System.HAPTIC_FEEDBACK_ENABLED,1)>0
        if(!tileHapticAllowed116(accepted,listening,interactive,enabled,now,last))return@runCatching false
        val vibrator=(if(android.os.Build.VERSION.SDK_INT>=31)context.getSystemService(android.os.VibratorManager::class.java)?.defaultVibrator else context.getSystemService(android.os.Vibrator::class.java))?:return@runCatching false
        if(!vibrator.hasVibrator())return@runCatching false
        val effect=android.os.VibrationEffect.createPredefined(android.os.VibrationEffect.EFFECT_CLICK)
        if(android.os.Build.VERSION.SDK_INT>=33)vibrator.vibrate(effect,android.os.VibrationAttributes.Builder().setUsage(android.os.VibrationAttributes.USAGE_TOUCH).build())
        else vibrator.vibrate(effect,android.media.AudioAttributes.Builder().setUsage(android.media.AudioAttributes.USAGE_ASSISTANCE_SONIFICATION).setContentType(android.media.AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
        true
    }.getOrDefault(false)
}
