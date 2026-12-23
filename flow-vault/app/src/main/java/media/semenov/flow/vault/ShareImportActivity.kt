package media.semenov.flow.vault

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.widget.Toast

/** Transient share target; no credential text is passed to the vault Activity or recents. */
class ShareImportActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val incoming = intent
        val secret = runCatching {
            val clip = incoming?.clipData
            val plainClip = clip == null || (clip.itemCount == 1 && clip.getItemAt(0).uri == null && clip.getItemAt(0).intent == null)
            if (savedInstanceState == null && incoming?.action == Intent.ACTION_SEND &&
                incoming.type == "text/plain" && incoming.data == null && plainClip && !incoming.hasExtra(Intent.EXTRA_STREAM))
                QuickImport.plainText(incoming.getCharSequenceExtra(Intent.EXTRA_TEXT))
            else null
        }.getOrNull()
        runCatching { incoming?.replaceExtras(Bundle()); incoming?.clipData = null; incoming?.data = null }
        setIntent(Intent(this, ShareImportActivity::class.java))
        if (secret == null) {
            Toast.makeText(this, "Поделитесь одним непустым текстовым ключом до 4096 символов.", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        val draft = ImportDraft(secret, QuickImport.suggest(secret),
            expiresAt = SystemClock.elapsedRealtime() + QuickImport.TTL_MS)
        val nonce = PendingImportReview.offer(draft)
        Handler(Looper.getMainLooper()).postDelayed({ PendingImportReview.expire(nonce) }, QuickImport.TTL_MS)
        try {
            startActivity(Intent(this, MainActivity::class.java).setAction(PendingImportReview.ACTION)
                .putExtra(PendingImportReview.TOKEN, nonce)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP))
        } catch (_: RuntimeException) {
            PendingImportReview.expire(nonce)
        } finally { finish() }
    }
}
