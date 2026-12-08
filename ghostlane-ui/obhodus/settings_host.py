"""Deterministic, presentation-only patch of Android settings host."""
def one(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("Obhodus settings host anchor: " + repr(old[:120]) + " count=" + str(s.count(old)))
    return s.replace(old,new,1)

def patch_settings_host(s):
    names=[
        "androidx.compose.ui.platform.LocalView",
        "androidx.compose.foundation.layout.Box",
        "androidx.compose.foundation.layout.WindowInsets",
        "androidx.compose.foundation.layout.navigationBars",
        "androidx.compose.foundation.layout.statusBars",
        "androidx.compose.foundation.layout.statusBarsPadding",
        "androidx.compose.ui.layout.onSizeChanged",
        "androidx.compose.ui.platform.LocalDensity",
        "androidx.compose.foundation.interaction.MutableInteractionSource",
        "androidx.compose.ui.semantics.semantics",
        "androidx.compose.ui.semantics.heading",
        "androidx.compose.material.icons.Icons",
        "androidx.compose.material.icons.filled.Add",
        "multiplatform_app.sharedui.generated.resources.settings_title",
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
        "multiplatform_app.sharedui.generated.resources.obhodus_remove_server",
        "multiplatform_app.sharedui.generated.resources.obhodus_keep_server",
        "multiplatform_app.sharedui.generated.resources.action_remove",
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
    s=one(s,"    val settingsHapticView = LocalView.current",
        """    val settingsHapticView = LocalView.current
    var sharedSettingsTitleVisible by remember { mutableStateOf(true) }
    var settingsViewportHeight by remember { mutableStateOf(0) }
    val sharedTitleDensity = LocalDensity.current
    val sharedTitleTopInset = WindowInsets.statusBars.getTop(sharedTitleDensity)
    val sharedTitleBottomInset = WindowInsets.navigationBars.getBottom(sharedTitleDensity)""")
    # Real hardware backdrop blur: keep only the underlying home on API 31+.
    # LocalFlowHomeVisible remains false while settings are mounted.
    s=one(s,"    if (!isAppSettingsOpen || settingsMoving) {",
        """    val glassBackdrop = android.os.Build.VERSION.SDK_INT >= 31 && currentScreen is AppScreen.Home
    if (!isAppSettingsOpen || settingsMoving || glassBackdrop) {""")
    s=one(s,"val radius = with(blurDensity) { step.dp.toPx() }",
        "val radius = with(blurDensity) { (step * 5).dp.toPx() }")
    s=one(s,"    Box(Modifier.fillMaxSize().pointerInput(Unit) {",
        "    Box(Modifier.fillMaxSize().onSizeChanged { settingsViewportHeight = it.height }.pointerInput(Unit) {")
    s=one(s,"        if (opening) appSettingsInitialRoute = AppSettingsInitialRoute.Hub",
        """        if (opening) {
            appSettingsInitialRoute = AppSettingsInitialRoute.Hub
            sharedSettingsTitleVisible = true
        }""")
    # Pull from the lower affordance, without hijacking gestures on the mascot.
    s=one(s,"            val viewport = size.height.toFloat().coerceAtLeast(1f)",
        """            val viewport = size.height.toFloat().coerceAtLeast(1f)
            if (opening && down.position.y < viewport - 128.dp.toPx())
                return@awaitEachGesture""")
    s=one(s,"stiffness = 1600f,","stiffness = 720f,")
    s=one(s,"            translationY = size.height * settingsFraction.floatValue",
        """            // Title leads the pull; the full screen follows only after the first short travel.
            val progress = 1f - settingsFraction.floatValue.coerceIn(0f,1f)
            val sheetProgress = ((progress - .10f) / .90f).coerceIn(0f,1f)
            translationY = size.height * (1f - sheetProgress)""")
    s=one(s,"val priority = opening || down.position.y <= 112.dp.toPx()",
        "val priority = opening || settingsDismissFromContent.value || down.position.y <= 112.dp.toPx()")
    s=one(s,"fun settleSettings(open: Boolean, releaseVelocity: Float = 0f) {",
        "fun settleSettings(open: Boolean, releaseVelocity: Float = 0f, hapticOnOpen: Boolean = false) {")
    s=one(s,"            settingsFraction.floatValue = if (open) 0f else 1f\n            if (!open) {",
        """            settingsFraction.floatValue = if (open) 0f else 1f
            if (!open) {""")
    s=one(s,"        settingsMotionJob?.cancel()\n        settingsMoving = true",
        """        settingsMotionJob?.cancel()
        // A fast flick or tap that bypasses the drag threshold still gets one tick.
        if (open && hapticOnOpen)
            settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)
        settingsMoving = true""")
    s=one(s,"val finishPull by rememberUpdatedState<(Boolean, Float) -> Unit>({ open, velocity -> settleSettings(open, velocity) })",
        "val finishPull by rememberUpdatedState<(Boolean, Float, Boolean) -> Unit>({ open, velocity, haptic -> settleSettings(open, velocity, haptic) })")
    s=one(s,"            var dragging = false\n            var cancelled = false",
        "            var dragging = false\n            var hapticSent = false\n            var cancelled = false")
    s=one(s,"                    settingsFraction.floatValue = fraction",
        """                    // Pull-to-action: the label follows the finger with light resistance.
                    val progress = 1f - fraction
                    settingsFraction.floatValue = if (opening) 1f - progress * (0.78f + 0.22f * progress) else fraction
                    if (opening && !hapticSent && SettingsMotionPolicy.shouldCommit(
                            progress, -dy / 1.dp.toPx(), 0f, false)) {
                        hapticSent = true
                        settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)
                    }""")
    s=one(s,"finishPull(if (commit) opening else !opening, if (cancelled) 0f else velocityY / viewport)",
        "finishPull(if (commit) opening else !opening, if (cancelled) 0f else velocityY / viewport, opening && commit && !hapticSent)")
    s=one(s,"            onDismiss = { settleSettings(false) },",
        """            onDismiss = { settleSettings(false) },
            onDismissGesturePriorityChanged = { settingsDismissFromContent.value = it },
            onSharedTitleVisibilityChanged = { sharedSettingsTitleVisible = it },
            glassBackdrop = glassBackdrop,
            serverContent = {
                ObhodusSettingsServers(viewModel, locationViewModel,
                    enabled = !homeState.isVpnLoading,
                    onImported = { reloadLocationsAfterImport() })
            },""")
    s=one(s,"""                vpnManager.setSplitTunnelApps(list, packages)
                markSplitTunnelChanged()
            }
        )
        }
    }
    }""", """                vpnManager.setSplitTunnelApps(list, packages)
                markSplitTunnelChanged()
            }
        )
        }
    }
    // One title above the moving screens: no duplicate text or background.
    if (currentScreen is AppScreen.Home &&
        (!isAppSettingsOpen || sharedSettingsTitleVisible)) {
        val closed = !isAppSettingsOpen
        val titleInteraction = remember { MutableInteractionSource() }
        val titleStyle = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium)
        Box(
            Modifier.align(Alignment.TopCenter).statusBarsPadding().padding(top = 26.dp)
                .height(44.dp).graphicsLayer {
                    val f = settingsFraction.floatValue.coerceIn(0f,1f)
                    val distance = settingsViewportHeight - sharedTitleBottomInset -
                        sharedTitleTopInset - 72.dp.toPx()
                    translationY = distance.coerceAtLeast(0f) * f
                }
                .then(if (closed) Modifier.clickable(interactionSource = titleInteraction,
                    indication = null, role = Role.Button, onClick = {
                        sharedSettingsTitleVisible = true
                        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
                        settleSettings(true, hapticOnOpen = true)
                    }) else Modifier.semantics { heading() }),
            contentAlignment = Alignment.Center
        ) {
            Text(stringResource(Res.string.settings_title),
                modifier = Modifier.graphicsLayer {
                    val f = settingsFraction.floatValue.coerceIn(0f,1f)
                    val progress = 1f - f
                    // A small size change during the pull, then smoothly morph to titleLarge.
                    val early = (progress / .12f).coerceIn(0f,1f)
                    val late = ((progress - .12f) / .88f).coerceIn(0f,1f)
                    scaleX = .58f + .12f * early + .30f * late
                    scaleY = scaleX
                },
                style = titleStyle, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Box(Modifier.align(Alignment.TopCenter).size(28.dp, 3.dp)
                .graphicsLayer { alpha = ((settingsFraction.floatValue - .70f) / .30f).coerceIn(0f,1f) }
                .background(MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(2.dp)))
        }
    }
    }""")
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
            .background(scheme.secondaryContainer.copy(alpha = 0.90f)).padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(Res.string.flow_server), modifier = Modifier.weight(1f),
                style = MaterialTheme.typography.labelLarge, color = scheme.onSecondaryContainer)
            IconButton(
                enabled = enabled && !importing,
                modifier = Modifier.size(48.dp),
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
                Icon(Icons.Default.Add, contentDescription = stringResource(Res.string.flow_add_server),
                    tint = scheme.onSecondaryContainer, modifier = Modifier.size(20.dp))
            }
        }
        locations.forEach { item ->
            androidx.compose.runtime.key(item.storageId) {
                val chosen = item.storageId == selectedId
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
                        .background(scheme.surfaceContainerLow.copy(alpha = 0.92f)).padding(start = 14.dp, end = 4.dp),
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
                        Icon(FlowSymbols.Delete, contentDescription = stringResource(Res.string.obhodus_remove_server),
                            tint = scheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
                    }
                }
            }
        }

    }
    deletingId?.let { id ->
        locations.firstOrNull { it.storageId == id }?.let { item ->
            AlertDialog(
                onDismissRequest = { deletingId = null },
                title = { Text(stringResource(Res.string.obhodus_remove_server)) },
                text = { Text(locationDisplayParts(item).second.ifBlank { item.fullName },
                    style = MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.Medium),
                    color = scheme.onSurfaceVariant) },
                confirmButton = {
                    TextButton(onClick = {
                        deletingId = null
                        locationViewModel.deleteLocation(id) { viewModel.loadCurrentConfig() }
                    }) { Text(stringResource(Res.string.action_remove), color = scheme.error) }
                },
                dismissButton = {
                    TextButton(onClick = { deletingId = null }) { Text(stringResource(Res.string.obhodus_keep_server), color = scheme.onSurfaceVariant) }
                }
            )
        }
    }
}
"""
    return s
