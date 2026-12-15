#!/usr/bin/env python3
"""333: one-time initial Android app exclusions, after all existing overlays."""
from pathlib import Path
import re
import sys

BASE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/"
def one(s, old, new):
    assert s.count(old) == 1, (old[:120], s.count(old))
    return s.replace(old, new, 1)
def add_import(s, name):
    line = "import " + name + "\n"
    if line in s:
        return s
    at = s.index("\n", s.index("package ")) + 1
    return s[:at] + line + s[at:]

def apply(root):
    root = Path(root).resolve()
    pending = {}
    p = root / (BASE + "data/VpnPrefDataStore.kt")
    s = p.read_text()
    for name in ("android.content.pm.PackageManager",
                 "androidx.datastore.preferences.core.edit",
                 "kotlinx.coroutines.flow.first",
                 "org.olcbox.app.vpn.AndroidSplitTunnelMode"):
        s = add_import(s, name)
    assert "readWithFreshSplitDefaults" not in s
    s += '''
// Exact official package IDs only. Never match an application name or prefix.
// New installs receive these as ordinary editable app exclusions, not a second
// routing policy. The existing per-app TUN builder remains the only enforcer.
internal val ObhodusInitialBypassPackages = setOf(
    "ru.oneme.app",                  // MAX
    "com.vkontakte.android",         // VK
    "ru.yandex.taxi",                // Yandex Go
    "ru.sberbankmobile",             // SberBank
    "com.idamob.tinkoff.android",     // T-Bank
    "ru.vtb24.mobilebanking.android"  // VTB
)

internal fun initialBypassPackages(
    freshInstall: Boolean,
    emptyPreferences: Boolean,
    installed: Set<String>
): Set<String> = if (freshInstall && emptyPreferences)
    ObhodusInitialBypassPackages.intersect(installed) else emptySet()

/**
 * Used before manager hydration AND by the service's existing lazy fallback
 * (Quick Settings, system start, or an early in-app start). Never reseed a
 * nonempty store; this preserves modes, removed ticks, and explicit empty lists.
 * An update with an empty store also retains the old AllApps default.
 */
internal suspend fun Context.readWithFreshSplitDefaults(): Preferences {
    val context = applicationContext
    val store = context.vpnPrefDataStore
    val before = store.data.first()
    if (before.asMap().isNotEmpty()) return before

    val pm = context.packageManager
    @Suppress("DEPRECATION")
    val fresh = try {
        val own = pm.getPackageInfo(context.packageName, 0)
        own.firstInstallTime > 0L && own.firstInstallTime == own.lastUpdateTime
    } catch (_: PackageManager.NameNotFoundException) {
        false
    } catch (_: SecurityException) {
        false
    }
    if (!fresh) return before

    @Suppress("DEPRECATION")
    val installed = ObhodusInitialBypassPackages.filterTo(mutableSetOf()) { pkg ->
        try {
            pm.getApplicationInfo(pkg, 0)
            true
        } catch (_: PackageManager.NameNotFoundException) {
            false
        } catch (_: SecurityException) {
            false
        }
    }
    val defaults = initialBypassPackages(fresh, true, installed)
    // Recheck inside the atomic transaction: a user edit or another initializer
    // may have won since the first read. Empty results are persisted too.
    return store.edit { preferences ->
        if (preferences.asMap().isEmpty()) {
            preferences[KEY_ANDROID_SPLIT_TUNNEL_MODE] =
                (if (defaults.isEmpty()) AndroidSplitTunnelMode.AllApps
                 else AndroidSplitTunnelMode.BypassSelected).value
            preferences[KEY_ANDROID_SPLIT_TUNNEL_BYPASS_APPS] = defaults
        }
    }
}
'''
    pending[p] = s

    p = root / (BASE + "AndroidVpnManager.kt")
    s = p.read_text()
    assert "settingsHydrated" in s, "require shipped hydration guard"
    s = add_import(s, "org.olcbox.app.vpn.data.readWithFreshSplitDefaults")
    s = one(s, "            ensureProxySettings()\n",
            "            appContext.readWithFreshSplitDefaults()\n            ensureProxySettings()\n")
    pending[p] = s

    p = root / (BASE + "service/OlcboxVpnService.kt")
    s = p.read_text()
    s = add_import(s, "org.olcbox.app.vpn.data.readWithFreshSplitDefaults")
    # Replace only the preference read in loadStartOptions, not other reads.
    a = s.index("    private fun loadStartOptions(intent: Intent): StartOptions {")
    b = s.index("\n    private fun ", a + 1)
    part = s[a:b]
    assert "by lazy(LazyThreadSafetyMode.NONE)" in part
    part = one(part, "runBlocking { applicationContext.vpnPrefDataStore.data.first() }",
               "runBlocking { applicationContext.readWithFreshSplitDefaults() }")
    s = s[:a] + part + s[b:]
    assert "builder.addDisallowedApplication(targetPackage)" in s
    pending[p] = s
    for p,s in pending.items():
        imports = re.findall(r"(?m)^import (.*)$", s)
        assert len(imports) == len(set(imports)), p
    for p,s in pending.items():
        p.write_text(s)
        print("OBHODUS_333_INITIAL_BYPASS_SCOPE", p.relative_to(root))
    print("OBHODUS_333_INITIAL_BYPASS_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <fully prepared 332+333 app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
