package media.semenov.flow.vault

import java.io.File

/** A lone AtomicFile .new is an interrupted first write, not proof of a fresh vault.
 * Preserve it for recovery; do not promote possibly partial ciphertext or overwrite it.
 * With a committed base/legacy backup, Android AtomicFile performs normal recovery. */
internal object AtomicStorageState {
    fun hasCommitted(base: File): Boolean {
        if (base.exists() || File(base.path + ".bak").exists()) return true
        check(!File(base.path + ".new").exists()) { "Interrupted atomic write; recovery required" }
        return false
    }
}
