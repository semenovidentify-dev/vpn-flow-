package media.semenov.flow.vault

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import java.security.MessageDigest

/** Exact current signing certificate set; a changed/missing signature is never trusted by default. */
data class TrustedAppIdentity private constructor(val packageName: String, val certificates: List<String>) {
    fun matches(other: TrustedAppIdentity?) = other != null && packageName == other.packageName &&
        certificates == other.certificates
    override fun toString() = "TrustedAppIdentity(redacted)"

    companion object {
        fun create(packageName: String, fingerprints: List<String>): TrustedAppIdentity? {
            if (!QuickImport.validPackage(packageName) || fingerprints.size !in 1..16 ||
                fingerprints.any { !Regex("[0-9a-f]{64}").matches(it) } ||
                fingerprints.distinct().size != fingerprints.size) return null
            return TrustedAppIdentity(packageName, fingerprints.sorted())
        }
    }
}

/** Package visibility may prevent lookup: do not request broad visibility, and fail closed. */
@Suppress("DEPRECATION")
internal fun installedIdentity(context: Context, packageName: String): TrustedAppIdentity? = runCatching {
    if (!QuickImport.validPackage(packageName)) return@runCatching null
    val pm = context.packageManager
    val info = if (Build.VERSION.SDK_INT >= 33)
        pm.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES.toLong()))
    else pm.getPackageInfo(packageName, PackageManager.GET_SIGNING_CERTIFICATES)
    if (info.packageName != packageName) return@runCatching null
    val signers = info.signingInfo?.apkContentsSigners ?: return@runCatching null
    val prints = signers.map { signature ->
        MessageDigest.getInstance("SHA-256").digest(signature.toByteArray()).joinToString("") {
            "%02x".format(it.toInt() and 0xff)
        }
    }
    TrustedAppIdentity.create(packageName, prints)
}.getOrNull()
