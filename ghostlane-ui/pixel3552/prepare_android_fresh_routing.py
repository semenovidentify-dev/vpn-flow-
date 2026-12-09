#!/usr/bin/env python3
"""311 Android-only first-use routing default; preserve all stored choices."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
for name, old, new in [
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/data/datasource/LocationsDatasource.kt", "    suspend fun loadLegacyActiveLocationId(): String?\n", "    suspend fun loadLegacyActiveLocationId(): String?\n    /** Platform-specific default only when neither a bundle nor legacy locations exist. */\n    suspend fun freshRoutingSettings(): RoutingSettings = RoutingSettings()\n"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/data/datasource/LocationsDatasource.kt", "        return stored ?: legacy\n", "        // Never reinterpret a persisted mode or a migrated legacy profile.\n        // Only a genuinely new store may choose a platform-specific default.\n        return stored ?: legacy.copy(routing = dataSource.freshRoutingSettings())\n"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/data/datasource/LocationsDataSourceImpl.kt", "import org.olcbox.app.data.model.LocationBundleV4\n", "import org.olcbox.app.data.model.LocationBundleV4\nimport org.olcbox.app.data.model.RoutingMode\nimport org.olcbox.app.data.model.RoutingSettings\n"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/data/datasource/LocationsDataSourceImpl.kt", "    override suspend fun loadLegacyLocations(): List<Pair<String, String>> = withContext(Dispatchers.IO) {", "    override suspend fun freshRoutingSettings(): RoutingSettings = withContext(Dispatchers.IO) {\n        // A corrupt or older on-disk bundle must not silently become split\n        // routing. Stay Global if any prior configuration is present.\n        val dir = context.filesDir\n        val existing = listOf(LOCATIONS_BUNDLE_FILE_NAME, LEGACY_LOCATIONS_BUNDLE_FILE_NAME,\n            ACTIVE_LOCATION_CONFIG_FILE_NAME, \"hysteria.yaml\").any { File(dir, it).exists() } ||\n            dir.listFiles()?.any { it.name.startsWith(\"hysteria_settings_\") && it.name.endsWith(\".json\") } != false\n        if (existing || loadLegacyActiveLocationId() != null) RoutingSettings()\n        else RoutingSettings(mode = RoutingMode.BypassRussia)\n    }\n\n    override suspend fun loadLegacyLocations(): List<Pair<String, String>> = withContext(Dispatchers.IO) {"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/data/datasource/RoutingSettingsTest.kt", "    @Test fun savedModeComesBack() = runTest {", "    @Test fun obhodusFreshDefaultDoesNotOverrideSavedOrMigratedModes() = runTest {\n        val fresh = RoutingSettings(RoutingMode.BypassRussia)\n        val source = MemoryLocationsDataSource(freshRouting = fresh)\n        val repo = LocationsRepositoryImpl(source)\n        assertEquals(RoutingMode.BypassRussia, repo.getRoutingSettings().mode)\n        repo.saveRoutingSettings(RoutingSettings(RoutingMode.Global))\n        assertEquals(RoutingMode.Global, LocationsRepositoryImpl(source).getRoutingSettings().mode)\n        val legacy = MemoryLocationsDataSource(\n            legacy = listOf(\"old\" to \"\"\"{\"name\":\"Old\",\"server\":\"room-old\",\"password\":\"key-old\",\"turn\":{\"type\":\"wbstream\"}}\"\"\"),\n            freshRouting = fresh\n        )\n        val adopted = LocationsRepositoryImpl(legacy).getBundle()\n        assertTrue(adopted.locations.isNotEmpty())\n        assertEquals(RoutingMode.Global, adopted.routing.mode)\n    }\n\n    @Test fun savedModeComesBack() = runTest {"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/data/datasource/RoutingSettingsTest.kt", "    private val legacy: List<Pair<String, String>> = emptyList()\n) : LocationsDataSource {", "    private val legacy: List<Pair<String, String>> = emptyList(),\n    private val freshRouting: RoutingSettings = RoutingSettings()\n) : LocationsDataSource {\n    override suspend fun freshRoutingSettings(): RoutingSettings = freshRouting"),
]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected routing default anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
print("OBHODUS_FRESH_ROUTING_SOURCE PASS")
