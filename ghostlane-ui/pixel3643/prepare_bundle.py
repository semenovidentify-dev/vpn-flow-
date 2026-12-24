#!/usr/bin/env python3
"""343: a single strict dual-room account, persisted in one location transaction."""
from pathlib import Path
import sys
ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
COMMON = ROOT / "sharedUI/src/commonMain/kotlin/org/olcbox/app"
ANDROID = ROOT / "sharedUI/src/androidMain/kotlin/org/olcbox/app"
TEST = ROOT / "sharedUI/src/commonTest/kotlin/org/olcbox/app"

def one(s,a,b):
    assert s.count(a) == 1, (a[:180], s.count(a))
    return s.replace(a,b,1)

def write(p,s):
    p.write_text(s)

# Shared model: both rooms are a single serialized entry, one secret.
p=COMMON/"net/BundleUri343.kt"
assert not p.exists()
write(p, (HERE/"BundleUri343.kt").read_text())
p=COMMON/"data/model/LocationConfig.kt"
s=p.read_text()
s=one(s,"import org.olcbox.app.net.LinkParser", "import org.olcbox.app.net.LinkParser\nimport org.olcbox.app.net.BundleUri343")
s=one(s,"    val failoverRoomIds: List<String> = emptyList()\n) {",
    """    val failoverRoomIds: List<String> = emptyList(),
    @SerialName("bundle_ktalk_room")
    val bundleKtalkRoom: String? = null
) {""")
s=one(s,"        LocationKind.Olcrtc -> id.isNotBlank() && key.isNotBlank()",
    "        LocationKind.Olcrtc -> id.isNotBlank() && key.isNotBlank() && (bundleKtalkRoom == null || BundleUri343.valid(this))")
s=one(s,"    val rawLink: String? = null\n) {\n    val location: LocationConfig",
    "    val rawLink: String? = null,\n    @SerialName(\"bundle_ktalk_room\")\n    val bundleKtalkRoom: String? = null\n) {\n    val location: LocationConfig")
s=one(s,"                failoverRoomIds = failoverRooms",
    "                failoverRoomIds = failoverRooms,\n                bundleKtalkRoom = bundleKtalkRoom")
assert s.count("failoverRooms = config.failoverRoomIds,") == 2
s=s.replace("failoverRooms = config.failoverRoomIds,", "failoverRooms = config.failoverRoomIds,\n                bundleKtalkRoom = config.bundleKtalkRoom,")
write(p,s)

# Route both initial paste and the existing compare-and-swap replacement through
# the identical all-or-nothing parser. Do not fetch a bundle over HTTP.
p=COMMON/"data/datasource/LocationsDatasource.kt"
s=p.read_text()
s=one(s,"import org.olcbox.app.net.LinkParser","import org.olcbox.app.net.LinkParser\nimport org.olcbox.app.net.BundleUri343")
anchor = """        // Scheme dispatch: a subscription body may mix olcrtc:// lines with"""
s=one(s,anchor,"""        if (text.contains("olcrtc-bundle:", ignoreCase = true)) {
            if (subscriptionUrl != null) return null
            val location = BundleUri343.parse(text) ?: return null
            val entry = LocationEntry.from("imported_${location.storageSlug()}", location)
            return ParsedImport(LocationBundleV4(activeLocationId = entry.storageId, locations = listOf(entry)), ImportMode.Additive)
        }
""" + anchor)
write(p,s)

# Do not silently drop the second endpoint when a combined account is shared.
p=COMMON/"data/share/ConfigShareService.kt"
s=p.read_text()
s=one(s,"        val normalized = config.normalized()","        val normalized = config.normalized()\n        if (normalized.bundleKtalkRoom != null) return org.olcbox.app.net.BundleUri343.format(normalized)")
write(p,s)

# Direct tap and wrapped links use the same parser. The custom scheme is owned
# by the new app only; no web request is made with either room or the key.
p=COMMON/"net/ImportLink.kt"
s=p.read_text()
s=one(s,"        val lower = text.lowercase()","        if (text.startsWith(BundleUri343.PREFIX)) return text.takeIf { BundleUri343.parse(it) != null }\n        val lower = text.lowercase()")
write(p,s)
p=ROOT/"androidApp/src/main/AndroidManifest.xml"
s=p.read_text()
anchor="            <intent-filter android:autoVerify=\"true\">"
s=one(s,anchor,"""            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="olcrtc-bundle" android:host="v1" />
            </intent-filter>
""" + anchor)
write(p,s)

# Full new credential is treated as sensitive in diagnostic logs.
p=COMMON/"log/LogScrubber.kt"
s=p.read_text()
s=one(s,'        out = CRYPT_LINK.replace(out, "<link>")',
    '        out = BUNDLE_LINK_343.replace(out, "<link>")\n        out = CRYPT_LINK.replace(out, "<link>")')
s=one(s,'        private val UUID = Regex(',r'''        private val BUNDLE_LINK_343 = Regex("""(?i)olcrtc-bundle://[^\s]+""")
        private val UUID = Regex(''')
write(p,s)

# Same profile isolation as 341. Bundle rooms immutable to prevent one key
# being paired with an unrelated manually entered room. A different bundle
# has a different settings identity; its mode defaults to automatic.
p=ANDROID/"vpn/ReserveSettings338.kt"
s=p.read_text()
s=one(s,"internal class ReserveSettings338(context: Context, base: LocationConfig)", "internal class ReserveSettings338(context: Context, private val base: LocationConfig)")
s=one(s,'        .digest((base.key.lowercase() + "|" + base.id).toByteArray())',
    '        .digest((base.key.lowercase() + "|" + base.id + (base.bundleKtalkRoom?.let { "|" + it } ?: "")).toByteArray())')
s=one(s,'    val mode get() = ReservePlan338.availableMode(prefs.getString("mode", "auto"), rooms())',
    '''    val mode get() = ReservePlan338.availableMode(prefs.getString("mode", "auto"), rooms())
    fun listen(onChanged: () -> Unit): () -> Unit {
        val listener = android.content.SharedPreferences.OnSharedPreferenceChangeListener { _, _ -> onChanged() }
        prefs.registerOnSharedPreferenceChangeListener(listener)
        return { prefs.unregisterOnSharedPreferenceChangeListener(listener) }
    }''')
s=one(s,'    fun rooms(): Map<String, String> = listOf("ktalk", "dion").mapNotNull { provider ->',
    '    fun rooms(): Map<String, String> = base.bundleKtalkRoom?.let { mapOf("ktalk" to it) } ?: listOf("ktalk", "dion").mapNotNull { provider ->')
s=one(s,"    fun save(provider: String, room: String) {", "    fun save(provider: String, room: String) {\n        require(base.bundleKtalkRoom == null)")
s=one(s,"    fun remove(provider: String) {", "    fun remove(provider: String) {\n        require(base.bundleKtalkRoom == null)")
s=one(s,"    var mode by remember(store) { mutableStateOf(store.mode) }",
    """    var mode by remember(store) { mutableStateOf(store.mode) }
    DisposableEffect(store) {
        val remove = store.listen { rooms = store.rooms(); mode = store.mode }
        onDispose { remove() }
    }""")
a=s.index("                Column(verticalArrangement = Arrangement.spacedBy(4.dp))")
b=s.index("\n            }\n        }\n    }\n}",a)
# The previous manual reserve path remains for an already imported standalone
# profile; a combined account exposes only the three modes and no room editing.
s=s[:a]+"""                if (profile.bundleKtalkRoom != null) {
                    BundleChoices343(profile, enabled)
                } else {
"""+s[a:b]+"""
                }"""+s[b:]
s += '''

/** Shared radio controls on the account and method detail pages. */
@Composable
internal fun BundleChoices343(base: LocationConfig, enabled: Boolean) {
    val profile = remember(base) { base.normalized() }
    if (profile.bundleKtalkRoom == null || !ReservePlan338.eligible(profile)) return
    val context = LocalContext.current
    val store = remember(context, profile) { ReserveSettings338(context, profile) }
    var mode by remember(store) { mutableStateOf(store.mode) }
    DisposableEffect(store) {
        val remove = store.listen { mode = store.mode }
        onDispose { remove() }
    }
    val scheme = MaterialTheme.colorScheme
    Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = scheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().padding(16.dp).selectableGroup()) {
            for ((key, title) in listOf(
                ReservePlan338.MTS to "МТС Линк",
                ReservePlan338.TALK to "Контур.Толк",
                ReservePlan338.AUTO to "Автоматически",
            )) {
                val selected = key == mode
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(
                    selected = selected, enabled = enabled, role = Role.RadioButton,
                    onClick = { store.choose(key); mode = store.mode }),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ObhodusChoiceIndicator(selected = selected, enabled = enabled)
                    Text(title, style = MaterialTheme.typography.bodyLarge, color = scheme.onSurface)
                }
            }
        }
    }
}
'''
write(p,s)

# Directly place the simple radio controls in the account screen. Preserve
# the existing replacement callback/expectedId and root method row.
p=ANDROID/"ui/activities/AndroidMainScreen.kt"
s=p.read_text()
anchor="                    if (selected.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {"
s=one(s,anchor,"""                    val bundleProfile343 = selected.config?.normalized()
                    if (bundleProfile343?.bundleKtalkRoom != null) {
                        org.olcbox.app.vpn.BundleChoices343(bundleProfile343, enabled && !importing)
                    } else if (selected.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {""")
write(p,s)

# Add test cases beside the exact repository's prior atomic replacement test.
p=TEST/"data/datasource/LocationsRepositoryImplTest.kt"
s=p.read_text()
s=one(s,"class LocationsRepositoryImplTest {\n","class LocationsRepositoryImplTest {\n"+(HERE/"BundleRepositoryTests343.txt").read_text()+"\n")
write(p,s)
p=TEST/"log/JournalExportPrivacyTest.kt"
s=p.read_text()
s=one(s,"class JournalExportPrivacyTest {\n",'''class JournalExportPrivacyTest {
    @Test fun journalMasksCombinedKey343() {
        val uri = "olcrtc-bundle://v1?mts=private&ktalk=private&key=" + "a".repeat(64) + "&name=private"
        val clean = LogScrubber.default.scrub("import=" + uri)
        assertFalse(clean.contains("private"))
        assertFalse(clean.contains("a".repeat(64)))
        assertTrue(clean.contains("<link>"))
    }
''')
write(p,s)
print("OBHODUS_343_ATOMIC_BUNDLE_SOURCE PASS")
