"""Deterministic, presentation-only patch of Android settings host."""
def one(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("Obhodus settings host anchor: " + repr(old[:120]) + " count=" + str(s.count(old)))
    return s.replace(old,new,1)

def patch_settings_host(s):
    names=[
        "androidx.compose.ui.platform.LocalView",
        "androidx.compose.foundation.background",
        "androidx.compose.foundation.clickable",
        "androidx.compose.foundation.layout.Column",
        "androidx.compose.foundation.layout.Row",
        "androidx.compose.foundation.layout.Spacer",
        "androidx.compose.foundation.layout.Arrangement",
        "androidx.compose.foundation.layout.fillMaxWidth",
        "androidx.compose.foundation.layout.height",
        "androidx.compose.foundation.layout.padding",
        "androidx.compose.foundation.layout.size",
        "androidx.compose.foundation.shape.RoundedCornerShape",
        "androidx.compose.material3.AlertDialog",
        "androidx.compose.material3.Icon",
        "androidx.compose.material3.IconButton",
        "androidx.compose.material3.MaterialTheme",
        "androidx.compose.material3.Text",
        "androidx.compose.material3.TextButton",
        "androidx.compose.ui.Alignment",
        "androidx.compose.ui.draw.clip",
        "androidx.compose.ui.text.font.FontWeight",
        "androidx.compose.ui.text.style.TextOverflow",
        "androidx.compose.ui.semantics.Role",
        "multiplatform_app.sharedui.generated.resources.flow_server",
        "multiplatform_app.sharedui.generated.resources.flow_add_server",
        "multiplatform_app.sharedui.generated.resources.remove_location_question",
        "multiplatform_app.sharedui.generated.resources.remove_location_body",
        "multiplatform_app.sharedui.generated.resources.action_remove",
        "multiplatform_app.sharedui.generated.resources.action_cancel",
        "multiplatform_app.sharedui.generated.resources.imported_from_clipboard",
        "multiplatform_app.sharedui.generated.resources.reconnecting_through",
        "multiplatform_app.sharedui.generated.resources.reconnecting_new_location",
        "org.olcbox.app.ui.features.home.components.locationDisplayParts",
        "org.olcbox.app.ui.icons.FlowSymbols",
    ]
    pos=s.index("\n",s.index("package "))
    s=s[:pos+1]+"".join("import "+n+"\n" for n in names if "import "+n+"\n" not in s)+s[pos+1:]
    s=one(s,"    var settingsMotionJob by remember { mutableStateOf<Job?>(null) }",
        "    var settingsMotionJob by remember { mutableStateOf<Job?>(null) }\n    val settingsDismissFromContent = remember { mutableStateOf(false) }\n    val settingsHapticView = LocalView.current")
    s=one(s,"val priority = opening || down.position.y <= 112.dp.toPx()",
        "val priority = opening || settingsDismissFromContent.value || down.position.y <= 112.dp.toPx()")
    s=one(s,"fun settleSettings(open: Boolean, releaseVelocity: Float = 0f) {",
        "fun settleSettings(open: Boolean, releaseVelocity: Float = 0f, hapticOnOpen: Boolean = false) {")
    s=one(s,"            settingsFraction.floatValue = if (open) 0f else 1f\n            if (!open) {",
        """            settingsFraction.floatValue = if (open) 0f else 1f
            if (open && hapticOnOpen)
                settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.VIRTUAL_KEY)
            if (!open) {""")
    s=one(s,"val finishPull by rememberUpdatedState<(Boolean, Float) -> Unit>({ open, velocity -> settleSettings(open, velocity) })",
        "val finishPull by rememberUpdatedState<(Boolean, Float, Boolean) -> Unit>({ open, velocity, haptic -> settleSettings(open, velocity, haptic) })")
    s=one(s,"            var dragging = false\n            var cancelled = false",
        "            var dragging = false\n            var hapticSent = false\n            var cancelled = false")
    s=one(s,"                    settingsFraction.floatValue = fraction",
        """                    // Slight resistance at the beginning, followed by a fast finite snap.
                    val progress = 1f - fraction
                    settingsFraction.floatValue = if (opening) 1f - progress * (0.65f + 0.35f * progress) else fraction
                    if (opening && !hapticSent && SettingsMotionPolicy.shouldCommit(
                            progress, -dy / 1.dp.toPx(), 0f, false)) {
                        hapticSent = true
                        settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)
                    }""")
    s=one(s,"finishPull(if (commit) opening else !opening, if (cancelled) 0f else velocityY / viewport)",
        "finishPull(if (commit) opening else !opening, if (cancelled) 0f else velocityY / viewport, opening && commit)")
    s=one(s,"            onDismiss = { settleSettings(false) },",
        """            onDismiss = { settleSettings(false) },
            onDismissGesturePriorityChanged = { settingsDismissFromContent.value = it },
            serverContent = {
                ObhodusSettingsServers(viewModel, locationViewModel,
                    enabled = !homeState.isVpnLoading,
                    onImported = { reloadLocationsAfterImport() })
            },""")
    s+="""

@Composable
private fun ObhodusSettingsServers(
    viewModel: HomeScreenViewModel,
    locationViewModel: LocationViewModel,
    enabled: Boolean,
    onImported: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val state by viewModel.state.collectAsStateWithLifecycle()
    val settings by viewModel.subscriptionSettings.collectAsStateWithLifecycle()
    val locations = locationViewModel.locations.toList()
    val selectedId = locationViewModel.selectedLocationId
    val scheme = MaterialTheme.colorScheme
    val importedText = stringResource(Res.string.imported_from_clipboard)
    var deletingId by remember { mutableStateOf<String?>(null) }
    var importing by remember { mutableStateOf(false) }
    val onLocationSelected: (String) -> Unit = { id ->
        // Same selection sequence as HomeScreen: disable automatic/lowest selection,
        // select, reload, restart only if running. No change to network configuration.
        viewModel.cancelAutomaticSelection()
        val wasConnected = state.isVpnConnected
        val target = locations.firstOrNull { it.storageId == id }
        val name = target?.let { locationDisplayParts(it).second }
        val knownSubscriptionUrls = locations.mapNotNull {
            it.subscriptionUrl?.trim()?.takeIf(String::isNotEmpty)
        }.toSet()
        val updated = settings.withLowestEnabled(target?.subscriptionUrl,
            enabled = false, knownSubscriptionUrls = knownSubscriptionUrls)
        viewModel.updateSubscriptionSettings(updated) {
            locationViewModel.selectLocation(id) {
                viewModel.loadCurrentConfig()
                viewModel.restartVpnIfRunning()
                if (wasConnected) scope.launch {
                    Toast.makeText(context,
                        name?.takeIf { it.isNotBlank() }?.let { getString(Res.string.reconnecting_through, it) }
                            ?: getString(Res.string.reconnecting_new_location), Toast.LENGTH_SHORT).show()
                }
            }
        }
    }
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp))
            .background(scheme.secondaryContainer).padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(stringResource(Res.string.flow_server), style = MaterialTheme.typography.labelLarge,
            color = scheme.onSecondaryContainer)
        locations.forEach { item ->
            androidx.compose.runtime.key(item.storageId) {
                val chosen = item.storageId == selectedId
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
                        .background(scheme.surfaceContainerLow).padding(start = 14.dp, end = 4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f)
                        .then(if (chosen) Modifier else Modifier.clickable(enabled = enabled, role = Role.Button) {
                            onLocationSelected(item.storageId)
                        }).padding(vertical = 12.dp)) {
                        Text(locationDisplayParts(item).second, style = MaterialTheme.typography.titleMedium,
                            fontWeight = if (chosen) FontWeight.SemiBold else FontWeight.Normal,
                            maxLines = 3, overflow = TextOverflow.Ellipsis, color = scheme.onSurface)
                        if (chosen && locations.size > 1)
                            Text("✓", color = scheme.primary, style = MaterialTheme.typography.labelMedium)
                    }
                    IconButton(onClick = { deletingId = item.storageId }, enabled = enabled,
                        modifier = Modifier.size(48.dp)) {
                        Icon(FlowSymbols.Delete, contentDescription = stringResource(Res.string.remove_location_question),
                            tint = scheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
                    }
                }
            }
        }
        TextButton(
            enabled = enabled && !importing,
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                importing = true
                viewModel.onPasteFromClipboard(
                    onComplete = {
                        importing = false
                        onImported()
                        Toast.makeText(context, importedText, Toast.LENGTH_SHORT).show()
                    },
                    onError = { message ->
                        importing = false
                        Toast.makeText(context, message, Toast.LENGTH_LONG).show()
                    }
                )
            }
        ) {
            Text(stringResource(Res.string.flow_add_server), color = scheme.onSecondaryContainer)
        }
    }
    deletingId?.let { id ->
        locations.firstOrNull { it.storageId == id }?.let { item ->
            AlertDialog(
                onDismissRequest = { deletingId = null },
                title = { Text(stringResource(Res.string.remove_location_question)) },
                text = { Text(stringResource(Res.string.remove_location_body, item.fullName)) },
                confirmButton = {
                    TextButton(onClick = {
                        deletingId = null
                        locationViewModel.deleteLocation(id) { viewModel.loadCurrentConfig() }
                    }) { Text(stringResource(Res.string.action_remove), color = scheme.error) }
                },
                dismissButton = {
                    TextButton(onClick = { deletingId = null }) { Text(stringResource(Res.string.action_cancel)) }
                }
            )
        }
    }
}
"""
    return s
