#!/usr/bin/env python3
"""VPN Flow clipboard-first UI and bounded liquid-glass polish. No native changes."""
import apply_theme

PATCHES = {
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt": [
    [
      "import androidx.compose.foundation.Canvas",
      "import androidx.compose.foundation.Canvas\nimport androidx.compose.animation.animateColorAsState\nimport androidx.compose.animation.core.animateFloatAsState\nimport androidx.compose.foundation.interaction.MutableInteractionSource\nimport androidx.compose.foundation.interaction.collectIsPressedAsState\nimport androidx.compose.foundation.layout.offset\nimport androidx.compose.animation.Crossfade\nimport multiplatform_app.sharedui.generated.resources.add_paste"
    ],
    [
      "empty -> stringResource(Res.string.flow_add_server)",
      "empty -> stringResource(Res.string.add_paste)"
    ],
    [
      "Text(stringResource(Res.string.flow_add_server))",
      "Text(stringResource(Res.string.add_paste))"
    ],
    [
      "                    } else if (board.showCustomLocation) {\n                        HomeRoomBoard(board, callbacks)\n                    }",
      "                    }"
    ],
    [
      "label = stringResource(Res.string.add_connection),\n                    onClick = callbacks.onAddClick,",
      "label = stringResource(if (LocalVpnFlowDashboard.current) Res.string.add_paste else Res.string.add_connection),\n                    onClick = callbacks.onAddClick,"
    ],
    [
      "    val lit = enabled && (active || busy || add)",
      "    val lit = enabled && (active || busy)"
    ],
    [
      "wave.animateTo(1f, tween(durationMillis = 420, easing = FastOutSlowInEasing))",
      "wave.animateTo(1f, tween(durationMillis = 560, easing = FastOutSlowInEasing))"
    ],
    [
      "    val light = if (lit) Color(0xFFFFA48C) else Color.White\n    val base = if (lit) orange else Color(0xFFFAFAFA)\n    val dark = if (lit) Color(0xFFE13D2B) else Color(0xFFECECEC)\n    val glyph = if (lit) Color.White else if (enabled) orange else Color(0xFFAAAAAA)",
      "    val light by animateColorAsState(if (lit) Color(0xFFFFAF91) else Color.White, tween(300))\n    val base by animateColorAsState(if (lit) orange else Color(0xFFF8F8FA), tween(300))\n    val dark by animateColorAsState(if (lit) Color(0xFFDB3926) else Color(0xFFE4E2E6), tween(300))\n    val glyph by animateColorAsState(if (lit) Color.White else if (enabled) orange else Color(0xFFAAAAAA), tween(220))"
    ],
    [
      "            // One brief, draw-only ripple. No blur, distortion shader or idle animation.\n            Canvas(Modifier.size(diameter)) {\n                val progress = wave.value\n                if (progress < 1f) {\n                    val fade = (1f - progress) * (1f - progress)\n                    val radius = size.minDimension * (0.12f + 0.46f * progress)\n                    drawCircle(if (lit) Color.White.copy(alpha = 0.25f * fade) else Color(0xFFFF563F).copy(alpha = 0.12f * fade),\n                        radius = radius, style = Stroke(3.dp.toPx()))\n                    drawCircle(Color.White.copy(alpha = 0.10f * fade),\n                        radius = radius + 4.dp.toPx(), style = Stroke(6.dp.toPx()))\n                }\n            }",
      "            // Full-face liquid light sweep, finite and clipped. No permanent ring.\n            Canvas(Modifier.size(diameter)) {\n                val d = size.minDimension\n                val held = pressGlow.value\n                if (held > 0f) {\n                    drawCircle(brush = Brush.radialGradient(\n                        colors = listOf(Color.White.copy(alpha = 0.44f * held), Color.Transparent),\n                        center = center, radius = d * 0.64f))\n                }\n                val progress = wave.value\n                if (progress < 1f) {\n                    val envelope = 1f - progress\n                    val x = d * (-0.75f + 2.5f * progress)\n                    val spread = d * 0.64f\n                    val tint = if (lit) Color.White else orange\n                    drawCircle(brush = Brush.linearGradient(\n                        colors = listOf(Color.Transparent, tint.copy(alpha = 0.09f * envelope),\n                            tint.copy(alpha = (if (lit) 0.52f else 0.24f) * envelope),\n                            tint.copy(alpha = 0.09f * envelope), Color.Transparent),\n                        start = Offset(x - spread, d * 0.12f),\n                        end = Offset(x + spread, d * 0.88f)))\n                    drawCircle(brush = Brush.radialGradient(\n                        colors = listOf(Color.White.copy(alpha = 0.32f * envelope), Color.Transparent),\n                        center = Offset(x, d * 0.43f), radius = d * 0.8f))\n                }\n            }"
    ],
    [
      "    val orange = Color(0xFFFF563F)\n    val lit",
      "    val orange = Color(0xFFFF563F)\n    val interaction = remember { MutableInteractionSource() }\n    val pressed by interaction.collectIsPressedAsState()\n    val pressGlow = animateFloatAsState(if (pressed) 1f else 0f, tween(120))\n    val lit"
    ],
    [
      "orange.copy(alpha = 0.14f), Color.Transparent",
      "orange.copy(alpha = 0.035f), Color.Transparent"
    ],
    [
      "Modifier.size(diameter).shadow(16.dp, CircleShape).clip(CircleShape)",
      "Modifier.size(diameter).shadow(6.dp, CircleShape, ambientColor = Color(0x18000000), spotColor = Color(0x22000000)).clip(CircleShape)"
    ],
    [
      ".border(1.dp, if (lit) Color.Transparent else Color(0xFFE5E5E5), CircleShape)\n                .clickable(enabled = enabled, role = Role.Button, onClickLabel = label)",
      ".border(1.dp, if (lit) Color(0x33FFFFFF) else Color(0xFFE5E5E5), CircleShape)\n                .clickable(interactionSource = interaction, indication = null, enabled = enabled, role = Role.Button, onClickLabel = label)"
    ],
    [
      "    Column(horizontalAlignment = Alignment.CenterHorizontally) {\n        Text(status, style = MaterialTheme.typography.titleMedium,\n            color = if (active) Color(0xFFFF563F) else Color(0xFF656565))\n        Spacer(Modifier.height(6.dp))\n        Text(if (active) value() else \"00:00\",\n            modifier = if (active) Modifier else Modifier.clearAndSetSemantics { },\n            style = MaterialTheme.typography.headlineSmall.copy(fontWeight = FontWeight.Medium),\n            color = if (active) Color(0xFF282828) else Color.Transparent,\n            maxLines = 1)",
      "    Column(Modifier.fillMaxWidth().offset(y = 4.dp), horizontalAlignment = Alignment.CenterHorizontally) {\n        Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,\n            style = MaterialTheme.typography.titleMedium,\n            color = if (active) Color(0xFFFF563F) else Color(0xFF656565))\n        Spacer(Modifier.height(6.dp))\n        Text(if (active) value() else \"00:00\",\n            modifier = Modifier.fillMaxWidth().then(if (active) Modifier else Modifier.clearAndSetSemantics { }),\n            textAlign = TextAlign.Center,\n            style = MaterialTheme.typography.headlineSmall.copy(fontWeight = FontWeight.Medium),\n            color = if (active) Color(0xFF282828) else Color.Transparent,\n            maxLines = 1)"
    ],
    [
      "            if (busy) {\n                FlowConnectingGlyph()\n            } else {\n                Canvas(Modifier.size(58.dp)) {\n                    val stroke = 3.dp.toPx()\n                    val center = Offset(size.width / 2f, size.height / 2f)\n                    if (add) {\n                        val half = size.width * 0.29f\n                        drawLine(glyph, Offset(center.x - half, center.y), Offset(center.x + half, center.y), stroke, StrokeCap.Round)\n                        drawLine(glyph, Offset(center.x, center.y - half), Offset(center.x, center.y + half), stroke, StrokeCap.Round)\n                    } else {\n                        val inset = size.width * 0.16f\n                        drawArc(glyph, -48f, 276f, false, Offset(inset, inset), Size(size.width - inset * 2, size.height - inset * 2), style = Stroke(stroke, cap = StrokeCap.Round))\n                        drawLine(glyph, Offset(center.x, size.height * 0.12f), Offset(center.x, size.height * 0.40f), stroke, StrokeCap.Round)\n                    }\n                }\n            }",
      "            Crossfade(targetState = busy, animationSpec = tween(260, easing = FastOutSlowInEasing),\n                modifier = Modifier.size(58.dp), label = \"flow-glyph\") { loading ->\n                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {\n                if (loading) {\n                FlowConnectingGlyph()\n            } else {\n                Canvas(Modifier.size(58.dp)) {\n                    val stroke = 3.8.dp.toPx()\n                    val center = Offset(size.width / 2f, size.height / 2f)\n                    if (add) {\n                        val half = size.width * 0.29f\n                        drawLine(glyph, Offset(center.x - half, center.y), Offset(center.x + half, center.y), stroke, StrokeCap.Round)\n                        drawLine(glyph, Offset(center.x, center.y - half), Offset(center.x, center.y + half), stroke, StrokeCap.Round)\n                    } else {\n                        val inset = size.width * 0.16f\n                        drawArc(glyph, -48f, 276f, false, Offset(inset, inset), Size(size.width - inset * 2, size.height - inset * 2), style = Stroke(stroke, cap = StrokeCap.Round))\n                        drawLine(glyph, Offset(center.x, size.height * 0.12f), Offset(center.x, size.height * 0.40f), stroke, StrokeCap.Round)\n                    }\n                }\n            }\n                }\n            }"
    ],
    [
      "    LaunchedEffect(tapSequence) {",
      "    var wasBusy by remember { mutableStateOf(busy) }\n    LaunchedEffect(busy, active) {\n        if (wasBusy && !busy && active) tapSequence++\n        wasBusy = busy\n    }\n    LaunchedEffect(tapSequence) {"
    ],
    [
      "            add(\n                PkHeaderAction(\n                    icon = PkIcons.History,\n                    label = stringResource(Res.string.settings_diagnostics),\n                    onClick = callbacks.onDiagnosticsClick\n                )\n            )",
      "            if (!LocalVpnFlowDashboard.current) add(\n                PkHeaderAction(\n                    icon = PkIcons.History,\n                    label = stringResource(Res.string.settings_diagnostics),\n                    onClick = callbacks.onDiagnosticsClick\n                )\n            )"
    ],
    [
      "        onBrandTap = callbacks.onBrandTap,\n        actions = buildList {",
      "        onBrandTap = callbacks.onBrandTap,\n        glassActions = LocalVpnFlowDashboard.current,\n        actions = buildList {"
    ]
  ],
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreen.kt": [
    [
      "    HomeScreenContent(\n        chrome = HomeChrome(",
      "    var clipboardImportInProgress by remember { mutableStateOf(false) }\n    fun pasteServerFromClipboard() {\n        if (clipboardImportInProgress) return\n        clipboardImportInProgress = true\n        onImportFromClipboardRequested(\n            {\n                clipboardImportInProgress = false\n                scope.launch { snackbarHostState.showSnackbar(getString(Res.string.imported_from_clipboard)) }\n            },\n            { message ->\n                clipboardImportInProgress = false\n                scope.launch { snackbarHostState.showSnackbar(message) }\n            }\n        )\n    }\n    HomeScreenContent(\n        chrome = HomeChrome("
    ],
    [
      "            onAddClick = { isAddSheetOpen = true },",
      "            onAddClick = { if (flowDashboard) pasteServerFromClipboard() else isAddSheetOpen = true },"
    ],
    [
      "                    ActionTarget.AddServerList -> isAddSheetOpen = true",
      "                    ActionTarget.AddServerList -> if (flowDashboard) pasteServerFromClipboard() else isAddSheetOpen = true"
    ],
    [
      "dismissButton = { TextButton(onClick = { confirmRemove = null }) { Text(stringResource(Res.string.action_cancel)) } }",
      "dismissButton = { TextButton(onClick = { confirmRemove = null }) { Text(stringResource(Res.string.action_cancel), color = MaterialTheme.colorScheme.onSurface) } }"
    ]
  ],
  "sharedUI/src/commonMain/composeResources/values/strings.xml": [
    [
      "<string name=\"add_paste\">Paste link or URI</string>",
      "<string name=\"add_paste\">Paste from clipboard</string>"
    ]
  ],
  "sharedUI/src/commonMain/composeResources/values-ru/strings.xml": [
    [
      "<string name=\"add_paste\">Вставить ссылку или URI</string>",
      "<string name=\"add_paste\">Вставить из буфера обмена</string>"
    ]
  ],
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenModel.kt": [
    [
      "            } catch (e: Exception) {\n                val message = e.message ?: getString(Res.string.import_failed)\n                _state.update {\n                    it.copy(\n                        canStartVpn = false,\n                        startBlockedReason = message\n                    )\n                }\n                onError(message)\n            }",
      "            } catch (e: CancellationException) {\n                throw e\n            } catch (e: Exception) {\n                // Import failure is not a failure of the already selected tunnel.\n                // Leave connection eligibility untouched; report the import error only.\n                onError(e.message ?: getString(Res.string.import_failed))\n            }"
    ]
  ],
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/kit/PkChrome.kt": [
    [
      "    iconModifier: Modifier = Modifier\n) {",
      "    iconModifier: Modifier = Modifier,\n    glass: Boolean = false\n) {"
    ],
    [
      ".background(if (LocalThemeIsDark.current.value) MaterialTheme.colorScheme.surfaceContainer else Color.Transparent)",
      ".background(if (glass) Color(0xFFF7F7F9) else if (LocalThemeIsDark.current.value) MaterialTheme.colorScheme.surfaceContainer else Color.Transparent)"
    ],
    [
      ".border(if (LocalThemeIsDark.current.value) 1.dp else 0.dp, if (LocalThemeIsDark.current.value) MaterialTheme.colorScheme.outlineVariant else Color.Transparent, RoundedCornerShape(corner.dp))",
      ".border(if (glass || LocalThemeIsDark.current.value) 1.dp else 0.dp, if (glass) Color(0xFFE9E9ED) else if (LocalThemeIsDark.current.value) MaterialTheme.colorScheme.outlineVariant else Color.Transparent, RoundedCornerShape(corner.dp))"
    ],
    [
      "    actions: List<PkHeaderAction>,\n    modifier: Modifier = Modifier\n) {",
      "    actions: List<PkHeaderAction>,\n    modifier: Modifier = Modifier,\n    glassActions: Boolean = false\n) {"
    ],
    [
      "                    tint = if (action.strong) MaterialTheme.colorScheme.onSurface else null",
      "                    tint = if (action.strong) MaterialTheme.colorScheme.onSurface else null,\n                    glass = glassActions"
    ]
  ],
  "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt": [
    [
      "            AnimatedContent(\n                targetState = route,\n                transitionSpec = {\n                    fadeIn(\n                        animationSpec = tween(\n                            durationMillis = 180,\n                            delayMillis = 60,\n                            easing = LinearOutSlowInEasing\n                        )\n                    ).togetherWith(\n                        fadeOut(\n                            animationSpec = tween(\n                                durationMillis = 90,\n                                easing = FastOutLinearInEasing\n                            )\n                        )\n                    ).using(\n                        SizeTransform(\n                            clip = false,\n                            sizeAnimationSpec = { _, _ ->\n                                tween(\n                                    durationMillis = 320,\n                                    easing = FastOutSlowInEasing\n                                )\n                            }\n                        )\n                    )\n                },\n                label = \"appSettingsRoute\"\n            ) { currentRoute ->\n",
      "            key(route) {\n                val currentRoute = route\n"
    ],
    [
      "import multiplatform_app.sharedui.generated.resources.app_logs_title",
      "import multiplatform_app.sharedui.generated.resources.app_logs_title\nimport multiplatform_app.sharedui.generated.resources.settings_diagnostics"
    ],
    [
      "            title = stringResource(Res.string.app_logs_title),\n            value = stringResource(Res.string.settings_app_log_value),",
      "            title = stringResource(Res.string.settings_diagnostics),\n            value = stringResource(Res.string.settings_app_log_value),"
    ]
  ],
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/locations/LocationViewModel.kt": [
    [
      "            locations.clear()\n            locations.addAll(nextLocations)\n            refusedLists = bundle.refusedLists",
      "            if (locations.toList() != nextLocations) {\n                locations.clear()\n                locations.addAll(nextLocations)\n            }\n            if (refusedLists != bundle.refusedLists) refusedLists = bundle.refusedLists"
    ]
  ]
}

def main():
    seen = set()
    for entry in apply_theme.FILES:
        rel, before, after = entry
        if rel not in PATCHES:
            continue
        for old, new in PATCHES[rel]:
            if after.count(old) != 1:
                raise SystemExit("Unexpected overlay anchor: " + rel)
            after = after.replace(old, new, 1)
        entry[2] = after
        seen.add(rel)
    if seen != set(PATCHES):
        raise SystemExit("Missing overlay targets")
    for rel in ("androidApp/src/main/res/drawable/vpnflow_launcher_fg.xml", "androidApp/src/main/res/drawable/vpnflow_launcher.xml"):
        apply_theme.NEW_FILES[rel] = apply_theme.NEW_FILES[rel].replace('android:strokeWidth="4"', 'android:strokeWidth="5.6"')
    apply_theme.main()

if __name__ == "__main__":
    main()
