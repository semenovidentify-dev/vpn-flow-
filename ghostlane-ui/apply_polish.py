#!/usr/bin/env python3
"""VPN Flow clipboard-first UI and bounded liquid-glass polish. No native changes."""
import apply_theme

PATCHES = {
  "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt": [
    [
      "import androidx.compose.foundation.Canvas",
      "import androidx.compose.foundation.Canvas\nimport androidx.compose.animation.animateColorAsState\nimport androidx.compose.animation.core.animateFloatAsState\nimport androidx.compose.foundation.interaction.MutableInteractionSource\nimport androidx.compose.foundation.interaction.collectIsPressedAsState\nimport androidx.compose.foundation.layout.offset\nimport androidx.compose.ui.graphics.Path\nimport multiplatform_app.sharedui.generated.resources.add_paste"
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
      "wave.animateTo(1f, tween(durationMillis = 680, easing = FastOutSlowInEasing))"
    ],
    [
      "    val light = if (lit) Color(0xFFFFA48C) else Color.White\n    val base = if (lit) orange else Color(0xFFFAFAFA)\n    val dark = if (lit) Color(0xFFE13D2B) else Color(0xFFECECEC)\n    val glyph = if (lit) Color.White else if (enabled) orange else Color(0xFFAAAAAA)",
      "    val light by animateColorAsState(if (lit) Color(0xFFFFAF91) else Color.White, tween(300))\n    val base by animateColorAsState(if (lit) orange else Color(0xFFF8F8FA), tween(300))\n    val dark by animateColorAsState(if (lit) Color(0xFFDB3926) else Color(0xFFE4E2E6), tween(300))\n    val glyph by animateColorAsState(if (lit) Color.White else if (enabled) orange else Color(0xFFAAAAAA), tween(220))"
    ],
    [
      "            // One brief, draw-only ripple. No blur, distortion shader or idle animation.\n            Canvas(Modifier.size(diameter)) {\n                val progress = wave.value\n                if (progress < 1f) {\n                    val fade = (1f - progress) * (1f - progress)\n                    val radius = size.minDimension * (0.12f + 0.46f * progress)\n                    drawCircle(if (lit) Color.White.copy(alpha = 0.25f * fade) else Color(0xFFFF563F).copy(alpha = 0.12f * fade),\n                        radius = radius, style = Stroke(3.dp.toPx()))\n                    drawCircle(Color.White.copy(alpha = 0.10f * fade),\n                        radius = radius + 4.dp.toPx(), style = Stroke(6.dp.toPx()))\n                }\n            }",
      "            // Short refracted caustic: draw-only, clipped to the fixed\n            // hit target. No background capture, blur or perpetual idle animation.\n            Canvas(Modifier.size(diameter)) {\n                val d = size.minDimension\n                // No permanent arcs or secondary borders; only an internal press glow.\n                if (pressGlow.value > 0f) {\n                    drawCircle(brush = Brush.radialGradient(\n                        colors = listOf(Color.White.copy(alpha = 0.24f * pressGlow.value), Color.Transparent),\n                        center = center, radius = d * 0.43f), radius = d * 0.43f)\n                }\n                val progress = wave.value\n                if (progress < 1f) {\n                    val fade = (1f - progress) * (1f - progress)\n                    val y = d * (-0.22f + 1.44f * progress)\n                    val bend = d * (0.16f + 0.09f * fade)\n                    // Two offset, curved light layers mimic spectral glass refraction.\n                    for (layer in 0..2) {\n                        val shift = (layer - 1) * d * 0.025f * fade\n                        val ribbon = Path().apply {\n                            moveTo(-d * 0.1f, y + shift)\n                            cubicTo(d * 0.24f, y - bend + shift,\n                                d * 0.63f, y + bend + shift, d * 1.1f, y - d * 0.09f + shift)\n                        }\n                        val tint = when (layer) {\n                            0 -> Color(0xFFFF8F76).copy(alpha = 0.50f * fade)\n                            1 -> Color.White.copy(alpha = 0.80f * fade)\n                            else -> Color(0xFFFFD6B5).copy(alpha = 0.48f * fade)\n                        }\n                        drawPath(ribbon, tint, style = Stroke(d * (if (layer == 1) 0.045f else 0.065f), cap = StrokeCap.Round))\n                    }\n                    // A soft light bloom instead of concentric strokes at the rim.\n                    drawCircle(brush = Brush.radialGradient(\n                        colors = listOf(Color.White.copy(alpha = 0.18f * fade), Color.Transparent),\n                        center = center, radius = d * (0.14f + 0.29f * progress)),\n                        radius = d * (0.14f + 0.29f * progress))\n                }\n            }"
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
    apply_theme.main()

if __name__ == "__main__":
    main()
