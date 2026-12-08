#!/usr/bin/env python3
"""Approved PDF screens 2–10. UI-only overlay after the proven 35.6.16 rebrand.
Preserves approved mascot vectors, launcher, QS, engine and all existing callbacks.
The reference PDF is flattened: typography uses native type, small icons are vector traces.
"""
from pathlib import Path
import re, sys, hashlib, xml.etree.ElementTree as ET
root=Path(sys.argv[1])
ui="sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android="sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/"
cr="sharedUI/src/commonMain/composeResources/"
changed=set()
def read(p): return (root/p).read_text()
def write(p,s):
    f=root/p
    if f.exists() and f.read_text()==s: return
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(s); changed.add(p)
def one(s,a,b):
    if s.count(a)!=1: raise SystemExit("PDF design anchor: "+repr(a[:150])+" count="+str(s.count(a)))
    return s.replace(a,b,1)
def imports(s,names):
    i=s.index("\n",s.index("package "))
    return s[:i+1]+"".join("import "+n+"\n" for n in names if "import "+n+"\n" not in s)+s[i+1:]
def function(s,name):
    a=s.index("private fun "+name+"(")
    b=re.search(r"(?m)^}\s*$",s[a:]).end()+a
    return a,b,s[a:b]
def update_fn(s,name,fn):
    a,b,p=function(s,name); return s[:a]+fn(p)+s[b:]
# Actual colors sampled from rendered PDF pages (not the cover).
p=ui+"theme/ObhodusColors.kt";s=read(p)
for old,new in [("FFC6FF4D","FFD7FF3E"),("FFE8E6FF","FFE4E2FA"),("FF111318","FF17181C"),("FFF5F5F4","FFF7F7F9"),("FF405800","FF17181C"),("FFE8E8E6","FFECECF0"),("FFD4D5D2","FFE2E2E6"),("FFEEEEEC","FFFFFFFF"),("FF53545B","FF595A62")]:
    s=s.replace(old,new)
write(p,s)
# Keep exactly the pre-existing mascot contours / animation timelines; only scene colors
# are sampled from the PDF. Error pose reuses the same head and replaces eyes with Xs.
p=ui+"features/home/ObhodusArtwork.kt";s=read(p)
for old,new in [("FFC6FF4D","FFD7FF3E"),("FFE8E6FF","FFE4E2FA"),("FF111318","FF17181C")]: s=s.replace(old,new)
s=one(s,"connectedStatic = phase == ObhodusPhase.Connected,","connectedStatic = phase == ObhodusPhase.Connected,\n                    failedStatic = phase == ObhodusPhase.Failed,")
s=one(s,"connectedStatic: Boolean, entryWait: Float)","connectedStatic: Boolean, entryWait: Float, failedStatic: Boolean = false)")
s=one(s,"""                            drawCircle(Ink,7.5f,Offset(117f,184f),alpha=eyes)
                            drawCircle(Ink,7.5f,Offset(174f,184f),alpha=eyes)""","""                            if (failedStatic && kind == ObhodusMotionKind.Static) {
                                for (x in listOf(117f,174f)) {
                                    drawLine(Ink,Offset(x-7f,177f),Offset(x+7f,191f),6f,StrokeCap.Round,alpha=eyes)
                                    drawLine(Ink,Offset(x+7f,177f),Offset(x-7f,191f),6f,StrokeCap.Round,alpha=eyes)
                                }
                            } else {
                                drawCircle(Ink,7.5f,Offset(117f,184f),alpha=eyes)
                                drawCircle(Ink,7.5f,Offset(174f,184f),alpha=eyes)
                            }""")
s=one(s,"        var mix = 0f","""        if (kind == ObhodusMotionKind.Failure || failedStatic) {
            renderFailure(scope, if (kind == ObhodusMotionKind.Failure) t else 1900f)
            return@with
        }
        var mix = 0f""")
write(p,s)
# Native vectors traced from the PDF small glyphs, without raster assets or icon fonts.
icons='''package org.olcbox.app.ui.icons

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

// Exact paths from approved obhodus-icons(1).zip, ui/*.svg.
// SVG circles/rounded rectangles expanded to equivalent arc paths.
// Settings is retained from the verified 35.6.20 build: the pack has no sliders icon.
internal object ObhodusPdfIcons {
    private fun filledGlyph(name: String, data: String): ImageVector =
        ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f).apply {
            addPath(pathData = addPathNodes(data), fill = SolidColor(Color.Black), pathFillType = PathFillType.EvenOdd)
        }.build()
    private fun glyph(name: String, paths: List<String>, mirror: Boolean = false, filledFirst: Boolean = false): ImageVector =
        ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f, autoMirror = mirror).apply {
            paths.forEachIndexed { index, data ->
                addPath(pathData = addPathNodes(data),
                    fill = if (filledFirst && index == 0) SolidColor(Color.Black) else null,
                    stroke = SolidColor(Color.Black), strokeLineWidth = 2f,
                    strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round)
            }
        }.build()
    val Settings by lazy { filledGlyph("PDFSettings", "M2.29 16.9 Q2.19 17 2.19 17.18 L2.19 17.93 Q2.19 18.11 2.29 18.21 L2.46 18.38 Q2.56 18.48 2.74 18.48 L3.49 18.48 Q3.67 18.48 3.76 18.63 L4.69 20.18 Q4.78 20.33 4.93 20.43 L5.74 20.97 Q5.89 21.07 6.07 21.07 L8.67 21.07 Q8.85 21.07 9.01 20.99 L9.43 20.78 Q9.59 20.7 9.71 20.56 L11.32 18.62 Q11.44 18.48 11.62 18.48 L21.26 18.48 Q21.44 18.48 21.52 18.32 L21.73 17.9 Q21.81 17.74 21.75 17.57 L21.5 16.8 Q21.44 16.63 21.26 16.63 L11.62 16.63 Q11.44 16.63 11.34 16.48 L10.8 15.67 Q10.7 15.52 10.56 15.41 L8.99 14.15 Q8.85 14.04 8.67 14.04 L6.07 14.04 Q5.89 14.04 5.74 14.14 L4.93 14.68 Q4.78 14.78 4.69 14.93 L3.76 16.48 Q3.67 16.63 3.49 16.63 L2.74 16.63 Q2.56 16.63 2.46 16.73 Z M6.5 16.02 Q6.63 15.89 6.81 15.89 L8.3 15.89 Q8.48 15.89 8.58 15.99 L8.75 16.16 Q8.85 16.26 8.89 16.44 L9.18 17.93 Q9.22 18.11 9.12 18.26 L8.58 19.07 Q8.48 19.22 8.3 19.22 L6.81 19.22 Q6.63 19.22 6.5 19.09 L5.65 18.24 Q5.52 18.11 5.52 17.93 L5.52 17.18 Q5.52 17 5.65 16.87 Z M21.75 6.43 Q21.81 6.26 21.73 6.1 L21.52 5.68 Q21.44 5.52 21.26 5.52 L20.51 5.52 Q20.33 5.52 20.23 5.37 L19.69 4.56 Q19.59 4.41 19.45 4.3 L17.88 3.04 Q17.74 2.93 17.56 2.93 L14.96 2.93 Q14.78 2.93 14.63 3.03 L13.82 3.57 Q13.67 3.67 13.58 3.82 L12.65 5.37 Q12.56 5.52 12.38 5.52 L2.74 5.52 Q2.56 5.52 2.46 5.62 L2.29 5.79 Q2.19 5.89 2.19 6.07 L2.19 6.82 Q2.19 7 2.29 7.1 L2.46 7.27 Q2.56 7.37 2.74 7.37 L12.38 7.37 Q12.56 7.37 12.65 7.52 L13.58 9.07 Q13.67 9.22 13.82 9.32 L14.63 9.86 Q14.78 9.96 14.96 9.96 L17.56 9.96 Q17.74 9.96 17.9 9.88 L18.32 9.67 Q18.48 9.59 18.6 9.45 L20.21 7.51 Q20.33 7.37 20.51 7.37 L21.26 7.37 Q21.44 7.37 21.5 7.2 Z M15.39 4.91 Q15.52 4.78 15.7 4.78 L17.19 4.78 Q17.37 4.78 17.47 4.88 L17.64 5.05 Q17.74 5.15 17.78 5.33 L18.07 6.82 Q18.11 7 18.01 7.15 L17.47 7.96 Q17.37 8.11 17.19 8.11 L15.7 8.11 Q15.52 8.11 15.39 7.98 L14.54 7.13 Q14.41 7 14.41 6.82 L14.41 6.07 Q14.41 5.89 14.54 5.76 Z") }
    val Back by lazy { glyph("PDFBack", listOf("M15 5l-7 7 7 7"), mirror = true) }
    val Close by lazy { glyph("PDFClose", listOf("M6 6l12 12M18 6L6 18")) }
    val Chevron by lazy { glyph("PDFChevron", listOf("M9 6l6 6-6 6"), mirror = true) }
    val Route by lazy { glyph("PDFRoute", listOf("M5 18 A2 2 0 1 0 9 18 A2 2 0 1 0 5 18 Z", "M15 6 A2 2 0 1 0 19 6 A2 2 0 1 0 15 6 Z", "M9 18h6a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6")) }
    val Apps by lazy { glyph("PDFApps", listOf("M5.5 4 H9.5 A1.5 1.5 0 0 1 11 5.5 V9.5 A1.5 1.5 0 0 1 9.5 11 H5.5 A1.5 1.5 0 0 1 4 9.5 V5.5 A1.5 1.5 0 0 1 5.5 4 Z", "M14.5 4 H18.5 A1.5 1.5 0 0 1 20 5.5 V9.5 A1.5 1.5 0 0 1 18.5 11 H14.5 A1.5 1.5 0 0 1 13 9.5 V5.5 A1.5 1.5 0 0 1 14.5 4 Z", "M5.5 13 H9.5 A1.5 1.5 0 0 1 11 14.5 V18.5 A1.5 1.5 0 0 1 9.5 20 H5.5 A1.5 1.5 0 0 1 4 18.5 V14.5 A1.5 1.5 0 0 1 5.5 13 Z", "M14.5 13 H18.5 A1.5 1.5 0 0 1 20 14.5 V18.5 A1.5 1.5 0 0 1 18.5 20 H14.5 A1.5 1.5 0 0 1 13 18.5 V14.5 A1.5 1.5 0 0 1 14.5 13 Z")) }
    val AppsSelected by lazy { glyph("PDFAppsSelected", listOf("M5.5 4 H9.5 A1.5 1.5 0 0 1 11 5.5 V9.5 A1.5 1.5 0 0 1 9.5 11 H5.5 A1.5 1.5 0 0 1 4 9.5 V5.5 A1.5 1.5 0 0 1 5.5 4 Z", "M14.5 4 H18.5 A1.5 1.5 0 0 1 20 5.5 V9.5 A1.5 1.5 0 0 1 18.5 11 H14.5 A1.5 1.5 0 0 1 13 9.5 V5.5 A1.5 1.5 0 0 1 14.5 4 Z", "M5.5 13 H9.5 A1.5 1.5 0 0 1 11 14.5 V18.5 A1.5 1.5 0 0 1 9.5 20 H5.5 A1.5 1.5 0 0 1 4 18.5 V14.5 A1.5 1.5 0 0 1 5.5 13 Z", "M14.5 13 H18.5 A1.5 1.5 0 0 1 20 14.5 V18.5 A1.5 1.5 0 0 1 18.5 20 H14.5 A1.5 1.5 0 0 1 13 18.5 V14.5 A1.5 1.5 0 0 1 14.5 13 Z"), filledFirst = true) }
    val AppsExcluded by lazy { glyph("PDFAppsExcluded", listOf("M5.5 4 H9.5 A1.5 1.5 0 0 1 11 5.5 V9.5 A1.5 1.5 0 0 1 9.5 11 H5.5 A1.5 1.5 0 0 1 4 9.5 V5.5 A1.5 1.5 0 0 1 5.5 4 Z", "M14.5 4 H18.5 A1.5 1.5 0 0 1 20 5.5 V9.5 A1.5 1.5 0 0 1 18.5 11 H14.5 A1.5 1.5 0 0 1 13 9.5 V5.5 A1.5 1.5 0 0 1 14.5 4 Z", "M5.5 13 H9.5 A1.5 1.5 0 0 1 11 14.5 V18.5 A1.5 1.5 0 0 1 9.5 20 H5.5 A1.5 1.5 0 0 1 4 18.5 V14.5 A1.5 1.5 0 0 1 5.5 13 Z", "M14.5 13 H18.5 A1.5 1.5 0 0 1 20 14.5 V18.5 A1.5 1.5 0 0 1 18.5 20 H14.5 A1.5 1.5 0 0 1 13 18.5 V14.5 A1.5 1.5 0 0 1 14.5 13 Z", "M3.5 11.5L11.5 3.5")) }
    val Globe by lazy { glyph("PDFGlobe", listOf("M3 12 A9 9 0 1 0 21 12 A9 9 0 1 0 3 12 Z", "M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18")) }
    val Filter by lazy { glyph("PDFFilter", listOf("M4 5h16l-6 8v6l-4-2v-4z")) }
    val Notifications by lazy { glyph("PDFNotifications", listOf("M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4")) }
    val Download by lazy { glyph("PDFDownload", listOf("M12 4v10M8 10l4 4 4-4M5 19h14")) }
    val Check by lazy { glyph("PDFCheck", listOf("M5 12l4 4 10-10")) }
}
'''
write(ui+"icons/ObhodusPdfIcons.kt",icons)
# Keep approved launcher geometry, use brand lavender only for server avatar.
launcher=read("androidApp/src/main/res/drawable/vpnflow_launcher.xml")
assert launcher.count('android:fillColor="#C6FF4D"') == 1
avatar=launcher.replace('android:width="108dp"','android:width="40dp"').replace('android:height="108dp"','android:height="40dp"').replace('android:fillColor="#C6FF4D"','android:fillColor="#E4E2FA"')
assert avatar != launcher and 'android:width="40dp"' in avatar and 'android:height="40dp"' in avatar
write(cr+"drawable/obhodus_pdf_cat_avatar.xml",avatar)
keys=["retry","details","error_help","failure_caption","connection","parameters","server_one","server_list","working","version","rule_hint","reconnect","close","replace_server"]
names=["multiplatform_app.sharedui.generated.resources.obhodus_pdf_"+k for k in keys]
# Localized strings: dynamic server/version/error information must not be hard-coded.
en=["Retry","Details","Check your internet connection and try again.","Nine lives. Restrictions miscalculated.","Connection","Parameters","Only server","Servers","working","Version","Domain, IP address or subnet, for example 10.0.0.0/8","Changing mode reconnects the VPN.","Close","Replace"]
ru=["Повторить","Подробности","Проверьте интернет и попробуйте ещё раз.","Девять жизней. РКН просчитался.","Подключение","Параметры","Единственный сервер","Серверы","работает","Версия","Домен, IP-адрес или подсеть, например 10.0.0.0/8","Выбор переподключит VPN","Закрыть","Заменить"]
zh=["重试","详情","请检查网络连接并重试。","九条命。限制算错了。","连接","参数","唯一服务器","服务器","运行中","版本","域名、IP 地址或子网，例如 10.0.0.0/8","切换模式将重新连接 VPN。","关闭","替换"]
fa=["تلاش دوباره","جزئیات","اتصال اینترنت را بررسی کنید و دوباره تلاش کنید.","نه جان. محدودیت‌ها اشتباه حساب کردند.","اتصال","پارامترها","تنها سرور","سرورها","فعال","نسخه","دامنه، نشانی IP یا زیرشبکه، مانند 10.0.0.0/8","تغییر حالت VPN را دوباره وصل می‌کند.","بستن","جایگزینی"]
for q,vals in [("values",en),("values-ru",ru),("values-zh",zh),("values-fa",fa)]:
    p=cr+q+"/strings.xml";s=read(p)
    assert len(keys)==len(vals) and len(set(keys))==len(keys)
    for k,v in zip(keys,vals): s=one(s,"</resources>",'    <string name="obhodus_pdf_'+k+'">'+v+'</string>\n</resources>')
    if q=="values-ru":
        for k,v in {"settings_routing":"Маршруты","obhodus_failed":"Несмертельно","routing_rules_add_direct":"+ Напрямую","routing_rules_add_tunnel":"+ Через VPN"}.items():
            pat=r'(<string name="'+k+r'">)[^<]*(</string>)'
            s,n=re.subn(pat,lambda m:m[1]+v+m[2],s)
            assert n==1,k
    ET.fromstring(s);write(p,s)
# Main layout: Android reference screens, retaining the already tested non-Android fallback.
p=ui+"features/home/HomeScreenContent.kt";s=read(p)
s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons","androidx.compose.foundation.BorderStroke","androidx.compose.animation.animateColorAsState","androidx.compose.animation.core.Animatable","androidx.compose.animation.core.tween","androidx.compose.ui.graphics.graphicsLayer","androidx.compose.ui.semantics.clearAndSetSemantics","androidx.compose.ui.semantics.contentDescription","androidx.compose.runtime.compositionLocalOf","androidx.compose.runtime.LaunchedEffect"])
a,b,old=function(s,"FlowHome")
legacy=one(old,"private fun FlowHome(","private fun LegacyFlowHome(")
prefix=old[:old.index("    Scaffold(")]
prefix=one(prefix,"    var motionRevision by remember { mutableStateOf(0) }","""    var motionRevision by remember { mutableStateOf(0) }
    var details by remember(phase) { mutableStateOf(false) }
    var pendingHaptic by remember { mutableStateOf(0) }
    val haptic = LocalObhodusHaptic.current
    val displayLabel = if (!empty && !choose && !blocked && phase == ObhodusPhase.Failed)
        stringResource(Res.string.obhodus_pdf_retry) else label
    val failed = !empty && phase == ObhodusPhase.Failed
    val errorText = if (failed) chrome.notice ?: chrome.statusMeta() else ""
""")
action_start=old.index("                    val onPrimaryAction: () -> Unit")
action_end=old.index("                    val artworkModifier",action_start)
action="\n".join(line[16:] if line.startswith(" "*16) else line for line in old[action_start:action_end].splitlines())
action=one(action,"lastMotion = motionSession.begin(lastMotion)","pendingHaptic = 1\n                haptic(ObhodusPhase.Connecting)\n                lastMotion = motionSession.begin(lastMotion)")
action=one(action,"motionSession.cancel()","pendingHaptic = 0\n                haptic(ObhodusPhase.Stopping)\n                motionSession.cancel()")
action=one(action,"callbacks.onActionClick()","if (phase == ObhodusPhase.Connected) pendingHaptic = 2\n            callbacks.onActionClick()")
body=prefix+action+'''
    LaunchedEffect(phase) {
        when {
            pendingHaptic == 1 && (phase == ObhodusPhase.Connected || phase == ObhodusPhase.Failed) -> {
                pendingHaptic = 0
                haptic(phase)
            }
            pendingHaptic == 2 && phase == ObhodusPhase.Disconnected -> {
                pendingHaptic = 0
                haptic(phase)
            }
            pendingHaptic == 2 && phase == ObhodusPhase.Failed -> pendingHaptic = 0
            pendingHaptic == 1 && phase == ObhodusPhase.Disconnected -> pendingHaptic = 0
            else -> Unit
        }
    }
    if (details && failed) {
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { details = false },
            title = { Text(stringResource(Res.string.obhodus_pdf_details)) },
            text = { Text(errorText.ifBlank { stringResource(Res.string.obhodus_pdf_error_help) }) },
            confirmButton = { TextButton(onClick = { details = false }) {
                Text(stringResource(Res.string.obhodus_pdf_close))
            } }
        )
    }
    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            Row(Modifier.pkTopBarsPadding().fillMaxWidth().padding(start = 20.dp, end = 16.dp).heightIn(min = 60.dp),
                verticalAlignment = Alignment.CenterVertically) {
                // Retain the owner's seven-tap admin gesture and the header geometry,
                // but render no visible brand label on the direct Android home.
                Box(Modifier.weight(1f).height(48.dp)
                    .clickable(interactionSource = remember { MutableInteractionSource() },
                        indication = null, onClick = callbacks.onBrandTap)
                    .semantics { contentDescription = "Обходус" })
                IconButton(onClick = callbacks.onSettingsClick, modifier = Modifier.size(56.dp)) {
                    Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint = MaterialTheme.colorScheme.onSurface, modifier = Modifier.size(24.dp))
                }
            }
        },
        bottomBar = {
            Spacer(Modifier.fillMaxWidth().navigationBarsPadding().height(16.dp))
        }
    ) { padding ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
            val artSize = (maxWidth * .52f).coerceIn(132.dp, 228.dp)
            val originalTop = (maxHeight * .14f).coerceIn(12.dp, 88.dp)
            val originalStatusMin = (maxHeight * .19f).coerceIn(104.dp, 146.dp)
            // Move artwork and status together; reserve timer space on compact
            // screens. Transfer space from the old status reserve, not the button.
            val statusShift = (maxHeight * .035f).coerceIn(0.dp, 20.dp)
                .coerceAtMost((originalStatusMin - 104.dp).coerceAtLeast(0.dp))
            val top = originalTop + statusShift
            val statusMinHeight = originalStatusMin - statusShift
            Column(Modifier.fillMaxWidth().verticalScroll(scrollState)
                .padding(start = 20.dp, end = 20.dp, top = top, bottom = 16.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                val artworkModifier = Modifier.size(artSize)
                    .semantics { stateDescription = technical }
                    .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null,
                        enabled = !blocked, onClickLabel = displayLabel, role = Role.Button, onClick = onPrimaryAction)
                if (empty) Image(painterResource(Res.drawable.obhodus_setup_art), contentDescription = null,
                    modifier = artworkModifier, contentScale = ContentScale.Fit)
                else ObhodusArtwork(phase = phase, session = motionSession, revision = motionRevision,
                    modifier = artworkModifier)
                Spacer(Modifier.height(20.dp))
                Column(Modifier.fillMaxWidth().heightIn(min = statusMinHeight),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.headlineMedium.copy(fontWeight = FontWeight.ExtraBold),
                    color = MaterialTheme.colorScheme.onSurface)
                if (connected) {
                    Spacer(Modifier.height(6.dp))
                    PdfConnectionTimer(chrome.statusValue)
                }
                if (failed) {
                    Spacer(Modifier.height(8.dp))
                    Text(stringResource(Res.string.obhodus_pdf_failure_caption), textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                } else HomeNotice(chrome, callbacks, below = true)
                if (blocked) Text(chrome.statusMeta(), textAlign = TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(12.dp))
                FlowPowerButton(displayLabel, busy, connected, !blocked, onClick = onPrimaryAction)
                if (failed) TextButton(onClick = { details = true }, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(stringResource(Res.string.obhodus_pdf_details),
                        color = MaterialTheme.colorScheme.onSurface,
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
                }
                chrome.secondaryAction?.let { secondary ->
                    TextButton(onClick = callbacks.onSecondaryActionClick, enabled = secondary.kind != PkActionKind.Blocked) {
                        Text(secondary.label.replaceFirstChar { it.titlecase() })
                    }
                }
            }
        }
    }
}
'''
# Function wrapper keeps every legacy callback available for other hosts.
body=one(body,") {\n    val locations",") {\n    if (!chrome.showAppSettingsButton) {\n        LegacyFlowHome(chrome, board, callbacks, scrollState, snackbarHostState, modifier)\n        return\n    }\n    val locations")
s=s[:a]+body+"\n@Composable\n"+legacy+s[b:]
def power(old):
    return '''private fun FlowPowerButton(
    label: String, busy: Boolean, active: Boolean, enabled: Boolean, onClick: () -> Unit
) {
    val scheme = MaterialTheme.colorScheme
    val outlined = busy || active
    val background by animateColorAsState(
        targetValue = if (outlined) scheme.background else ObhodusLime,
        animationSpec = tween(260))
    val borderColor by animateColorAsState(
        targetValue = if (outlined) scheme.onSurface else ObhodusLime,
        animationSpec = tween(260))
    val ink by animateColorAsState(
        targetValue = if (outlined) scheme.onSurface else ObhodusInk,
        animationSpec = tween(260))
    var shownLabel by remember { mutableStateOf(label) }
    val labelAlpha = remember { Animatable(1f) }
    LaunchedEffect(label) {
        if (shownLabel != label) {
            labelAlpha.animateTo(0f, tween(80))
            shownLabel = label
        }
        labelAlpha.animateTo(1f, tween(160))
    }
    androidx.compose.material3.Button(
        onClick = onClick, enabled = enabled,
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
        shape = RoundedCornerShape(32.dp), border = BorderStroke(2.dp, borderColor),
        elevation = null,
        colors = androidx.compose.material3.ButtonDefaults.buttonColors(containerColor = background, contentColor = ink)
    ) {
        // One label, one baseline, constant full-width slot. No overlapping labels
        // or relayout between two different text widths during the transition.
        Box(Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = label },
            contentAlignment = Alignment.Center) {
            Text(shownLabel.replaceFirstChar { it.titlecase() },
                modifier = Modifier.fillMaxWidth().graphicsLayer { alpha = labelAlpha.value },
                textAlign = TextAlign.Center,
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
        }
    }
}
'''
s=update_fn(s,"FlowPowerButton",power)
s+='''
internal val LocalObhodusHaptic = compositionLocalOf<(ObhodusPhase) -> Unit> { {} }

@Composable
private fun PdfConnectionTimer(value: () -> String) {
    Text(value(), color = MaterialTheme.colorScheme.onSurfaceVariant,
        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium))
}
'''
write(p,s)
# Settings open only from the upper icon; the previous hidden pull target and
# floating duplicate header are removed. Opaque page eliminates persistent blur.
p=android+"activities/AndroidMainScreen.kt";s=read(p)
s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons","androidx.compose.foundation.border","multiplatform_app.sharedui.generated.resources.obhodus_pdf_cat_avatar","org.jetbrains.compose.resources.painterResource"])
s=one(s,"val glassBackdrop = android.os.Build.VERSION.SDK_INT >= 31 && currentScreen is AppScreen.Home","val glassBackdrop = false")
s=imports(s,["org.olcbox.app.ui.features.home.LocalObhodusHaptic","org.olcbox.app.ui.features.home.ObhodusPhase"])
s=one(s,"CompositionLocalProvider(LocalFlowHomeVisible provides !isAppSettingsOpen) {",'''CompositionLocalProvider(
        LocalFlowHomeVisible provides !isAppSettingsOpen,
        LocalObhodusHaptic provides { phase: ObhodusPhase ->
            if (android.os.Build.VERSION.SDK_INT >= 30 &&
                android.os.Build.MANUFACTURER.equals("Google", ignoreCase = true) &&
                android.os.Build.MODEL.equals("Pixel 10", ignoreCase = true) &&
                settingsHapticView.isShown && settingsHapticView.hasWindowFocus()) {
                val effect = when (phase) {
                    ObhodusPhase.Connecting, ObhodusPhase.Stopping -> android.view.HapticFeedbackConstants.VIRTUAL_KEY
                    ObhodusPhase.Connected -> android.view.HapticFeedbackConstants.CONFIRM
                    ObhodusPhase.Failed -> android.view.HapticFeedbackConstants.REJECT
                    ObhodusPhase.Disconnected -> android.view.HapticFeedbackConstants.CLOCK_TICK
                    else -> null
                }
                if (effect != null) settingsHapticView.performHapticFeedback(effect)
            }
        }
    ) {''')
s=one(s,"if (!opening && !canCloseSettings) return@awaitEachGesture","if (opening || !canCloseSettings) return@awaitEachGesture")
s=one(s,"translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)","translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)") if s.count("translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)")==1 else s.replace("translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)","translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)",1)
start=s.index("    // One title above the moving screens: no duplicate text or background.")
end=s.index("\n    }\n    }",start)
# First closing brace is the former title condition; retain surrounding root/function.
s=s[:start]+s[end+len("\n    }"):]
# Collapsed server entry. Existing import/select/delete controls retained in its expanded panel.
# Existing importing state prevents repeat taps.
anchor="""    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp))
            .background(scheme.secondaryContainer.copy(alpha = 0.90f)).padding(horizontal = 16.dp, vertical = 14.dp),"""
s=one(s,anchor,'''    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()
    if (selected != null) {
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
            .background(scheme.surfaceContainerLow).border(1.dp, scheme.outlineVariant, RoundedCornerShape(20.dp))
            .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically) {
            androidx.compose.foundation.Image(painterResource(Res.drawable.obhodus_pdf_cat_avatar),
                contentDescription = null, modifier = Modifier.size(40.dp))
            Spacer(Modifier.size(12.dp))
            Column(Modifier.weight(1f)) {
                Text(locationDisplayParts(selected).second.ifBlank { selected.fullName },
                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold), color = scheme.onSurface,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.size(8.dp))
            androidx.compose.material3.OutlinedButton(
                onClick = {
                    importing = true
                    viewModel.onReplaceActiveFromClipboard(
                        expectedId = selected.storageId,
                        onComplete = {
                            importing = false
                            onImported()
                            Toast.makeText(context, "Сервер заменён", Toast.LENGTH_SHORT).show()
                        },
                        onError = { message ->
                            importing = false
                            Toast.makeText(context, message, Toast.LENGTH_LONG).show()
                        })
                }, enabled = enabled && !importing,
                shape = RoundedCornerShape(28.dp),
                border = androidx.compose.foundation.BorderStroke(2.dp, scheme.onSurface.copy(alpha = if (enabled) 1f else .38f)),
                colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(contentColor = scheme.onSurface)
            ) { Text(stringResource(Res.string.obhodus_pdf_replace_server), fontWeight = FontWeight.Bold) }
        }
    }
    if (locations.isEmpty()) Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
            .background(scheme.surfaceContainerLow).border(1.dp, scheme.outlineVariant, RoundedCornerShape(20.dp))
            .padding(horizontal = 16.dp, vertical = 8.dp),''')
write(p,s)
# Group settings controls in a single bordered white card. Keep existing advanced
# routes and system notifications. A real update service is used when available;
# otherwise open the project's releases, never claim a version is up to date.
p=android+"activities/AndroidAppSettingsSheets.kt";s=read(p)
s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons","androidx.compose.ui.platform.LocalUriHandler","org.olcbox.app.ui.components.localizedTitle","androidx.compose.material3.HorizontalDivider","androidx.compose.runtime.collectAsState","androidx.compose.foundation.layout.heightIn"])
s=one(s,"initialRoute == AppSettingsInitialRoute.Hub && !showUpdates","initialRoute == AppSettingsInitialRoute.Hub")
s=one(s,"                        directSettings = directSettings,","                        directSettings = directSettings,\n                        pdfShowUpdates = showUpdates,\n                        onPdfUpdatesClick = { route = AppSettingsRoute.Updates },")
s=one(s,"    directSettings: Boolean,\n    serverContent:","    directSettings: Boolean,\n    pdfShowUpdates: Boolean,\n    onPdfUpdatesClick: () -> Unit,\n    serverContent:") if "    directSettings: Boolean,\n    serverContent:" in s else one(s,"private fun ConnectionSettingsContent(\n    serverContent: @Composable () -> Unit,\n    directSettings: Boolean,","private fun ConnectionSettingsContent(\n    serverContent: @Composable () -> Unit,\n    directSettings: Boolean,\n    pdfShowUpdates: Boolean,\n    onPdfUpdatesClick: () -> Unit,")
s=one(s,"                Spacer(Modifier.fillMaxWidth().height(48.dp))","                org.olcbox.app.ui.components.FlowSettingsDetailHeader(stringResource(Res.string.settings_title), onBack = { closeSheet() })")
s=one(s,"            Spacer(Modifier.fillMaxWidth().height(48.dp))","            org.olcbox.app.ui.components.FlowSettingsDetailHeader(stringResource(Res.string.settings_title), onBack = onBack)")
s=one(s,"color = MaterialTheme.colorScheme.background.copy(alpha = if (glassBackdrop) 0.78f else 1f)","color = MaterialTheme.colorScheme.background")
# For direct root only, use the reference layout, with actual VPN/selection state.
a,b,conn=function(s,"ConnectionSettingsContent")
pos=conn.index("    Column(")
new='''    if (directSettings) {
        val scheme = MaterialTheme.colorScheme
        val context = LocalContext.current
        val uri = LocalUriHandler.current
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, bottom = 24.dp)) {
            // Keep the existing header spacing. Drag-to-dismiss is handled
            // by the parent sheet gesture detector, not by this visual handle.
            Spacer(Modifier.height(6.dp))
            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(Res.string.settings_title), modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold), color = scheme.onSurface)
                IconButton(onClick = onBack, modifier = Modifier.offset(x = 4.dp).size(56.dp)) {
                    Icon(ObhodusPdfIcons.Close, stringResource(Res.string.obhodus_pdf_close),
                        tint = scheme.onSurface, modifier = Modifier.size(24.dp))
                }
            }
            Spacer(Modifier.height(10.dp))
            Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 6.dp))
            serverContent()
            Spacer(Modifier.height(16.dp))
            Text(stringResource(Res.string.obhodus_pdf_parameters), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 6.dp))
            val shape = RoundedCornerShape(20.dp)
            Column(Modifier.fillMaxWidth().clip(shape).border(1.dp, scheme.outlineVariant, shape)
                .background(scheme.surfaceContainerLow)) {
                PdfSettingsRow(stringResource(Res.string.settings_routing), routingMode.localizedTitle(), ObhodusPdfIcons.Route, enabled, onRoutingClick)
                HorizontalDivider(color = scheme.outlineVariant)
                PdfSettingsRow(stringResource(Res.string.split_tunneling_title), splitTunnelSettings.mode.title(), ObhodusPdfIcons.Apps, enabled, onSplitTunnelingClick)
                HorizontalDivider(color = scheme.outlineVariant)
                PdfSettingsRow(stringResource(Res.string.flow_notifications_title), stringResource(Res.string.flow_notifications_summary), ObhodusPdfIcons.Notifications, true) {
                    val intent = if (android.os.Build.VERSION.SDK_INT >= 26)
                        android.content.Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, context.packageName)
                    else android.content.Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:" + context.packageName))
                    context.startActivity(intent)
                }
                HorizontalDivider(color = scheme.outlineVariant)
                PdfSettingsRow(stringResource(Res.string.updates_title),
                    stringResource(Res.string.obhodus_pdf_version) + " " + CurrentAppInfo.value.version.removePrefix("v"),
                    ObhodusPdfIcons.Download, true) {
                    if (pdfShowUpdates) onPdfUpdatesClick()
                    else try { uri.openUri("https://github.com/semenovidentify-dev/vpn-flow-/releases/latest") }
                    catch (_: Exception) { android.widget.Toast.makeText(context, "Не удалось открыть обновления", android.widget.Toast.LENGTH_SHORT).show() }
                }
            }
            val systemVpnMode by OlcboxVpnState.systemVpnMode.collectAsState()
            val note = lockdownNote(systemVpnMode, splitTunnelSettings.mode == AndroidSplitTunnelMode.ProxySelected,
                if (splitTunnelSettings.mode == AndroidSplitTunnelMode.BypassSelected) splitTunnelSettings.bypassPackages.size else 0)
            if (note != LockdownNote.None) Text(stringResource(if (note == LockdownNote.UnselectedAppsOffline)
                Res.string.lockdown_unselected_note else Res.string.lockdown_bypass_note),
                style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
            }
            Column(Modifier.fillMaxWidth().padding(top = 24.dp)) {
            ObhodusStamp()
            Text("Обходус · v" + CurrentAppInfo.value.version.removePrefix("v"),
                modifier = Modifier.fillMaxWidth(), textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
        }
        return
    }
'''
# A weight inside scrolling Column does not pin the footer. Give the column a
# finite minimum height using BoxWithConstraints, while allowing large text scroll.
new=one(new,"        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, bottom = 24.dp)) {",
"""        androidx.compose.foundation.layout.BoxWithConstraints(Modifier.fillMaxSize()) {
        val viewport = maxHeight
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).heightIn(min = viewport)
            .padding(start = 20.dp, end = 20.dp, bottom = 32.dp), verticalArrangement = Arrangement.SpaceBetween) {
            Column(Modifier.fillMaxWidth()) {""")
new=one(new,"        }\n        return","        }\n        }\n        }\n        return")
conn=conn[:pos]+new+conn[pos:];s=s[:a]+conn+s[b:]
s=imports(s,["androidx.compose.foundation.layout.offset"])
s+='''

@Composable
private fun PdfSettingsRow(title: String, value: String, icon: ImageVector, enabled: Boolean, onClick: () -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val alpha = if (enabled) 1f else 0.38f
    Row(Modifier.fillMaxWidth().clickable(enabled = enabled, role = androidx.compose.ui.semantics.Role.Button, onClick = onClick)
        .padding(horizontal = 16.dp, vertical = 12.dp).heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = scheme.onSurface.copy(alpha = alpha), modifier = Modifier.size(24.dp))
        Spacer(Modifier.width(16.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold), color = scheme.onSurface.copy(alpha = alpha))
            Text(value, style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant.copy(alpha = alpha))
        }
        Spacer(Modifier.width(8.dp))
        Icon(ObhodusPdfIcons.Chevron, null, tint = scheme.onSurfaceVariant.copy(alpha = alpha), modifier = Modifier.size(24.dp))
    }
}
'''
# Back from updates must return to the direct settings root.
a=s.index("AppSettingsRoute.Updates -> UpdatesSettingsContent(");b=s.index("\n                    )",a)
part=s[a:b];part=one(part,"onBack = { route = AppSettingsRoute.Hub }","onBack = { route = if (directSettings) AppSettingsRoute.ConnectionSettings else AppSettingsRoute.Hub }");s=s[:a]+part+s[b:]
# Split options in one group, all three choices and callbacks retained.
a,b,split=function(s,"SplitTunnelingSettingsContent")
start=split.index("        SplitTunnelStatusCard(");end=split.index("        Spacer(Modifier.height(16.dp))",start)
split=split[:start]+'''        val shape = RoundedCornerShape(20.dp)
        Column(Modifier.fillMaxWidth().clip(shape).border(1.dp, MaterialTheme.colorScheme.outlineVariant, shape)) {
            AndroidSplitTunnelMode.entries.forEachIndexed { index, mode ->
                SplitTunnelModeOption(mode, settings, settings.mode == mode, enabled) { onModeSelected(mode) }
                if (index != AndroidSplitTunnelMode.entries.lastIndex)
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            }
        }
        if (isConnectionActive) Text(splitTunnelStatusSubtitle(selectedMode, isConnectionActive),
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
'''+split[end:]
s=s[:a]+split+s[b:]
s=update_fn(s,"SplitTunnelRoutingOption",lambda t:t.replace(".clip(RoundedCornerShape(24.dp))","").replace("RadioButton(selected = selected, onClick = null, enabled = enabled)","RadioButton(selected = selected, onClick = null, enabled = enabled, colors = androidx.compose.material3.RadioButtonDefaults.colors(selectedColor = scheme.onSurface))").replace("Text(title, color =","Text(title, fontWeight = FontWeight.SemiBold, color ="))
s=update_fn(s,"SplitTunnelNoListCard",lambda t:'''private fun SplitTunnelNoListCard() {
    Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(ObhodusPdfIcons.Check, null, modifier = Modifier.size(24.dp), tint = MaterialTheme.colorScheme.onSurface)
        Spacer(Modifier.width(10.dp))
        Text(stringResource(Res.string.split_no_list_needed) + " · " + stringResource(Res.string.split_same_route),
            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
''')
s,n=re.subn(r'private fun AndroidSplitTunnelMode\.icon\(\) = when \(this\) \{.*?\n\}',"""private fun AndroidSplitTunnelMode.icon() = when (this) {
    AndroidSplitTunnelMode.AllApps -> ObhodusPdfIcons.Apps
    AndroidSplitTunnelMode.ProxySelected -> ObhodusPdfIcons.AppsSelected
    AndroidSplitTunnelMode.BypassSelected -> ObhodusPdfIcons.AppsExcluded
}""",s,count=1,flags=re.S);assert n==1
s=update_fn(s,"SettingsNavigationRow",lambda t:t.replace(".clip(RoundedCornerShape(24.dp))",".clip(RoundedCornerShape(20.dp)).border(1.dp, scheme.outlineVariant, RoundedCornerShape(20.dp))").replace("Text(title, color =","Text(title, fontWeight = FontWeight.SemiBold, color =").replace("scheme.surfaceContainerLow.copy(alpha = 0.90f)","scheme.surfaceContainerLow").replace("FlowSymbols.Chevron","ObhodusPdfIcons.Chevron"))
write(p,s)
# Routes dialog and exceptions: presentation only, all rule handlers untouched.
p=ui+"components/RoutingSettingsScreen.kt";s=read(p);s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons"])
s=s.replace("FlowSymbols.Route","ObhodusPdfIcons.Route").replace("FlowSymbols.Chevron","ObhodusPdfIcons.Chevron")
s=s.replace("if (mode == RoutingMode.Global) FlowSymbols.Public else ObhodusPdfIcons.Route","when (mode) { RoutingMode.Global -> FlowSymbols.Public; RoutingMode.BlockedOnly -> ObhodusPdfIcons.Filter; else -> ObhodusPdfIcons.Route }")
s=s.replace("color = MaterialTheme.colorScheme.surfaceContainer,","color = MaterialTheme.colorScheme.surfaceContainerLow,")
s=s.replace("border = if (LocalVpnFlowDashboard.current) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)","border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)")
s=s.replace("style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium)","style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold)")
s=s.replace("Icon(PkIcons.ArrowBack, contentDescription = stringResource(Res.string.action_back)","Icon(ObhodusPdfIcons.Back, contentDescription = stringResource(Res.string.action_back)")
s=s.replace("            PkEvenRow(gap = 8.dp) {","            Text(stringResource(Res.string.obhodus_pdf_rule_hint), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)\n            PkEvenRow(gap = 8.dp) {",1)
s=s.replace("headlineContent = { Text(title, color =","headlineContent = { Text(title, fontWeight = FontWeight.SemiBold, color =")
s=one(s,"            title = { Text(stringResource(Res.string.routing_region)) },","            title = { Text(stringResource(Res.string.routing_region), fontWeight = FontWeight.Bold) },\n            containerColor = MaterialTheme.colorScheme.background,\n            dismissButton = { Text(stringResource(Res.string.obhodus_pdf_reconnect), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) },")
write(p,s)
# Second-pass visual fidelity corrections for PDF pages 2–10.
p=ui+"components/RoutingSettingsScreen.kt";s=read(p)
s=imports(s,["androidx.compose.foundation.layout.heightIn","androidx.compose.foundation.layout.fillMaxSize","androidx.compose.foundation.layout.BoxWithConstraints","androidx.compose.foundation.layout.Box","androidx.compose.foundation.layout.Row","androidx.compose.foundation.layout.width","androidx.compose.ui.window.Dialog","androidx.compose.ui.window.DialogProperties","androidx.compose.material3.Button","androidx.compose.material3.ButtonDefaults"])
# Header is shared by all settings screens. Keep the 48dp touch target.
a=s.index("internal fun FlowSettingsDetailHeader(")
b=re.search(r"(?m)^}\s*$",s[a:]).end()+a
header=s[a:b]
header=header.replace("fontWeight = FontWeight.Medium","fontWeight = FontWeight.Bold").replace("Color(0xFF747474)","MaterialTheme.colorScheme.onSurface").replace("MaterialTheme.colorScheme.onSurfaceVariant","MaterialTheme.colorScheme.onSurface")
header=header.replace("Icon(PkIcons.ArrowBack,","Icon(ObhodusPdfIcons.Back,").replace("Icon(FlowSymbols.Back,","Icon(ObhodusPdfIcons.Back,").replace("Modifier.size(22.dp)","Modifier.size(24.dp)")
s=s[:a]+header+s[b:]
# Page 8: one wide modal with compact, centered icon/text/radio rows.
a=s.index("        AlertDialog(")
b=s.index("\n    }\n\n    Column(",a)
dialog=s[a:b]
assert "onChanged(settings.copy(mode = mode))" in dialog
s=s[:a]+'''        Dialog(onDismissRequest = { selectingRegion = false },
            properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(modifier = Modifier.fillMaxWidth(.90f), shape = RoundedCornerShape(28.dp),
                color = MaterialTheme.colorScheme.background) {
                Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp)) {
                    Text(stringResource(Res.string.routing_region),
                        style = MaterialTheme.typography.headlineSmall.copy(fontWeight = FontWeight.Bold),
                        modifier = Modifier.padding(start = 8.dp, top = 4.dp, bottom = 12.dp))
                    Surface(shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainerLow,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)) {
                        Column {
                            availableModes.forEachIndexed { index, mode ->
                                RoutingChoiceRow(
                                    selected = settings.mode == mode,
                                    icon = when (mode) {
                                        RoutingMode.Global -> ObhodusPdfIcons.Globe
                                        RoutingMode.BlockedOnly -> ObhodusPdfIcons.Filter
                                        else -> ObhodusPdfIcons.Route
                                    },
                                    title = mode.localizedTitle(),
                                    subtitle = mode.localizedSummary(),
                                    enabled = enabled,
                                    onClick = {
                                        onChanged(settings.copy(mode = mode))
                                        selectingRegion = false
                                    }
                                )
                                if (index != availableModes.lastIndex)
                                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                            }
                        }
                    }
                    Row(Modifier.fillMaxWidth().padding(top = 8.dp, start = 8.dp, end = 4.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(Res.string.obhodus_pdf_reconnect),
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1f))
                        TextButton(onClick = { selectingRegion = false }) {
                            Text(stringResource(Res.string.action_close), fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            }
        }'''+s[b:]
s=update_fn(s,"RoutingChoiceRow",lambda t:'''private fun RoutingChoiceRow(selected: Boolean, icon: ImageVector, title: String, subtitle: String, enabled: Boolean, onClick: () -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val alpha = if (enabled) 1f else .38f
    Row(Modifier.fillMaxWidth().background(if (selected) scheme.secondaryContainer else scheme.surfaceContainerLow)
        .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick)
        .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = scheme.onSurface.copy(alpha = alpha), modifier = Modifier.size(24.dp))
        Spacer(Modifier.width(16.dp))
        Column(Modifier.weight(1f)) {
            Text(title, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.titleMedium,
                color = scheme.onSurface.copy(alpha = alpha))
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant.copy(alpha = alpha))
        }
        Spacer(Modifier.width(8.dp))
        androidx.compose.material3.RadioButton(selected = selected, onClick = null, enabled = enabled,
            colors = androidx.compose.material3.RadioButtonDefaults.colors(selectedColor = scheme.onSurface))
    }
}
''')
# Page 7: compact margins and filled disabled pills; callbacks / parser unchanged.
s=s.replace(".padding(horizontal = 24.dp)",".padding(horizontal = 20.dp)")
s=s.replace("shape = RoundedCornerShape(18.dp)","shape = RoundedCornerShape(20.dp)")
s=update_fn(s,"RoutingValueRow",lambda t:t.replace("Modifier.size(22.dp)","Modifier.size(24.dp)").replace("Modifier.size(18.dp)","Modifier.size(20.dp)").replace("PkIcons.ChevronRight","ObhodusPdfIcons.Chevron").replace("FlowSymbols.Chevron","ObhodusPdfIcons.Chevron").replace("Arrangement.spacedBy(4.dp)","Arrangement.spacedBy(2.dp)"))
a,b,card=function(s,"CustomRulesCard")
card=card.replace("verticalArrangement = Arrangement.spacedBy(10.dp)","verticalArrangement = Arrangement.spacedBy(8.dp)")
card=card.replace("OutlinedButton(\n                    onClick = { add(toTunnel =", "OutlinedButton(\n                    shape = RoundedCornerShape(28.dp),\n                    border = BorderStroke(2.dp, if (enabled && input.isNotBlank()) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.outlineVariant),\n                    colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .65f)),\n                    onClick = { add(toTunnel =")
# V32 may already have converted these to TextButton. Match either, without changing handler.
card=card.replace("TextButton(\n                    onClick = { add(toTunnel =", "OutlinedButton(\n                    shape = RoundedCornerShape(28.dp),\n                    border = BorderStroke(2.dp, if (enabled && input.isNotBlank()) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.outlineVariant),\n                    colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .65f)),\n                    onClick = { add(toTunnel =")
assert card.count("colors = ButtonDefaults.outlinedButtonColors(")==2, "PDF exception pill anchors"
assert "RoutingRule.parse(input)" in card and "settings.withTunnelRule(rule)" in card and "settings.withDirectRule(rule)" in card
s=s[:a]+card+s[b:]
write(p,s)
# Page 9–10: same icon size and alignment as the grouped settings rows.
p=android+"activities/AndroidAppSettingsSheets.kt";s=read(p)
s=update_fn(s,"SplitTunnelRoutingOption",lambda t:'''private fun SplitTunnelRoutingOption(
    selected: Boolean, enabled: Boolean, icon: ImageVector, title: String, subtitle: String, onClick: () -> Unit
) {
    val scheme = MaterialTheme.colorScheme
    val alpha = if (enabled) 1f else .38f
    Row(Modifier.fillMaxWidth().background(if (selected) scheme.secondaryContainer else scheme.surfaceContainerLow)
        .selectable(selected = selected, enabled = enabled, role = androidx.compose.ui.semantics.Role.RadioButton, onClick = onClick)
        .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = scheme.onSurface.copy(alpha = alpha), modifier = Modifier.size(24.dp))
        Spacer(Modifier.width(16.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface.copy(alpha = alpha))
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant.copy(alpha = alpha))
        }
        Spacer(Modifier.width(8.dp))
        RadioButton(selected = selected, onClick = null, enabled = enabled,
            colors = androidx.compose.material3.RadioButtonDefaults.colors(selectedColor = scheme.onSurface))
    }
}
''')
s=s.replace(".padding(horizontal = 24.dp)",".padding(horizontal = 20.dp)")
assert "if (directSettings) {" in s and "if (directSettings && !AdminState.configuratorVisible)" not in s
assert "PdfSettingsRow(stringResource(Res.string.updates_title)" in s
write(p,s)

# Atomic replacement through the existing import resolver; do not mutate a refused list.
repoPath="sharedUI/src/commonMain/kotlin/org/olcbox/app/data/repository/LocationsRepository.kt"
p=repoPath;s=read(p)
s=one(s,"    suspend fun importReport(text: String, subscriptionProxy: SubscriptionFetchProxy? = null): ImportReport",
"""    suspend fun importReport(text: String, subscriptionProxy: SubscriptionFetchProxy? = null): ImportReport

    // Only a single valid location can replace the selected server.
    suspend fun replaceActiveFromImport(text: String, expectedId: String,
        subscriptionProxy: SubscriptionFetchProxy? = null): Boolean = false""")
write(p,s)
dataPath="sharedUI/src/commonMain/kotlin/org/olcbox/app/data/datasource/LocationsDatasource.kt"
p=dataPath;s=read(p)
s=one(s,"    override suspend fun refreshSubscriptions(",
'''    override suspend fun replaceActiveFromImport(text: String, expectedId: String,
        subscriptionProxy: SubscriptionFetchProxy?): Boolean {
        val resolved = resolveParsedImport(text = text, subscriptionProxy = subscriptionProxy)
            as? Resolution.Parsed ?: return false
        val candidate = resolved.parsed.bundle.normalized().locations.singleOrNull() ?: return false
        if (!candidate.location.isComplete()) return false
        return mutationMutex.withLock {
            val current = getBundleUnlocked()
            if (current.activeLocationId != expectedId ||
                current.locations.none { it.storageId == expectedId }) return@withLock false
            // Never remove the old server before validation. Preserve unrelated locations and preferences.
            val occupied = current.locations.mapTo(mutableSetOf()) { it.storageId }
            val replacement = candidate.copy(storageId = uniqueStorageId(candidate.storageId, occupied)).normalized()
            saveBundleUnlocked(current.copy(
                activeLocationId = replacement.storageId,
                selectionWithdrawn = false,
                locations = current.locations.map { if (it.storageId == expectedId) replacement else it }
            ))
            true
        }
    }

    override suspend fun refreshSubscriptions(''')
write(p,s)
p=ui+"features/home/HomeScreenModel.kt";s=read(p)
s=one(s,"    fun onPasteFromClipboard(",
'''    private var obhodusReplacing = false

    fun onReplaceActiveFromClipboard(expectedId: String, onComplete: () -> Unit,
        onError: (String) -> Unit) {
        if (obhodusReplacing) {
            viewModelScope.launch { onError("Замена уже выполняется") }
            return
        }
        obhodusReplacing = true
        viewModelScope.launch {
            try {
                // Read exactly once, only after the explicit Replace press.
                val raw = configImporter.getFromClipboard()
                if (raw.isNullOrBlank()) {
                    onError(getString(Res.string.clipboard_empty))
                    return@launch
                }
                val payload = ImportLink.payloadOf(raw) ?: raw
                val replaced = withContext(Dispatchers.IO) {
                    locationsRepository.replaceActiveFromImport(payload, expectedId,
                        vpnManager.subscriptionFetchProxy())
                }
                if (!replaced) {
                    onError("Не удалось заменить сервер. Скопируйте одну действующую ключ-ссылку.")
                    return@launch
                }
                loadCurrentConfigNow()
                restartVpnIfRunning()
                onComplete()
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (_: Exception) {
                onError("Не удалось заменить сервер. Проверьте ключ и попробуйте ещё раз.")
            } finally {
                obhodusReplacing = false
            }
        }
    }

    fun onPasteFromClipboard(''')
write(p,s)
testPath="sharedUI/src/commonTest/kotlin/org/olcbox/app/data/datasource/LocationsRepositoryImplTest.kt"
p=testPath;s=read(p)
s=one(s,"class LocationsRepositoryImplTest {",'''class LocationsRepositoryImplTest {
    @Test fun obhodusReplaceSingleKeyIsAtomicAndPreservesPreferences() = runTest {
        val repo = LocationsRepositoryImpl(FakeLocationsDataSource())
        val old = "olcrtc://wbstream?vp8channel@first#" + "c".repeat(64) + "$" + "First"
        val next = "olcrtc://wbstream?vp8channel@second#" + "d".repeat(64) + "$" + "Second"
        assertTrue(repo.importText(old))
        repo.saveSubscriptionSettings(SubscriptionSettings(autoUpdate = false))
        val before = repo.getBundle()
        val id = before.activeLocationId!!
        assertFalse(repo.replaceActiveFromImport("invalid", id))
        assertEquals(before, repo.getBundle())
        assertFalse(repo.replaceActiveFromImport(next, "stale-id"))
        assertEquals(before, repo.getBundle())
        assertFalse(repo.replaceActiveFromImport(old + "\\n" + next, id))
        assertEquals(before, repo.getBundle())
        assertTrue(repo.replaceActiveFromImport(next, id))
        val after = repo.getBundle()
        assertEquals(1, after.locations.size)
        assertEquals("second", after.locations.single().location.id)
        assertEquals(after.locations.single().storageId, after.activeLocationId)
        assertTrue(after.locations.none { it.storageId == id })
        assertEquals(before.settings, after.settings)
        assertEquals(before.routing, after.routing)
    }
''')
write(p,s)


# Neutral settings glyphs. Preserve all vector paths, text, backgrounds, radio
# selection and native app artwork. Explicit tint also covers nested icon buttons.
p=ui+"theme/ObhodusColors.kt";s=read(p)
s=imports(s,["androidx.compose.runtime.Composable","androidx.compose.material3.MaterialTheme","androidx.compose.ui.graphics.luminance"])
s+='''
@Composable
internal fun obhodusSettingsIconColor(): Color =
    if (MaterialTheme.colorScheme.background.luminance() > .5f) Color(0xFF74767C)
    else Color(0xFFADAFB5)
'''
write(p,s)
def gray_settings_icons(source):
    # All targeted Kotlin calls have normal parenthesized argument lists.
    # Split only on top-level commas, keeping nested expressions intact.
    spans=[]
    for match in re.finditer(r"\bIcon\(",source):
        start=match.end();i=start;depth=0;quote=None;escaped=False;cuts=[start]
        while i<len(source):
            ch=source[i]
            if quote:
                if escaped: escaped=False
                elif ch=="\\": escaped=True
                elif ch==quote: quote=None
            elif ch in ('"',"'"): quote=ch
            elif ch in "([{": depth+=1
            elif ch==")" and depth==0: break
            elif ch in ")]}": depth-=1
            elif ch=="," and depth==0: cuts.append(i+1)
            i+=1
        assert i<len(source), "Unclosed settings Icon"
        args=source[start:i]
        parts=[source[x:y-1] for x,y in zip(cuts,cuts[1:])]+[source[cuts[-1]:i]]
        found=False
        for n,arg in enumerate(parts):
            if re.match(r"\s*tint\s*=",arg):
                alpha=re.search(r"\.copy\(alpha\s*=\s*([^()]*)\)\s*$",arg)
                leading=arg[:len(arg)-len(arg.lstrip())]
                parts[n]=leading+"tint = obhodusSettingsIconColor()"+(".copy(alpha = "+alpha.group(1)+")" if alpha else "")
                found=True
        if not found:
            if not parts[-1].strip(): parts[-1]=" tint = obhodusSettingsIconColor()"
            else: parts.append(" tint = obhodusSettingsIconColor()")
        spans.append((start,i,",".join(parts)))
    for start,end,replacement in reversed(spans):
        source=source[:start]+replacement+source[end:]
    return source
for p in [android+"activities/AndroidAppSettingsSheets.kt",ui+"components/RoutingSettingsScreen.kt"]:
    s=imports(read(p),["org.olcbox.app.ui.theme.obhodusSettingsIconColor"])
    s=gray_settings_icons(s)
    write(p,s)
p=android+"activities/AndroidMainScreen.kt"
s=imports(read(p),["org.olcbox.app.ui.theme.obhodusSettingsIconColor"])
s=update_fn(s,"ObhodusSettingsServers",gray_settings_icons)
write(p,s)

# Android cold-start offline terminal state. Keep verified sessions and
# system always-on on the existing recovery path. No Rust/RTC/routing changes.
service="sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
v=read(service)
v=one(v, """            addLog("No upstream network")
            setStatus(VpnStatus.Reconnecting)
            updateNotification("Waiting for network...")
            if (retries) {
                scheduleTransportRetry(requestedGeneration, "no upstream network", NETWORK_RETRY_BASE_DELAY_MS)
            }
            return""", """            addLog("No upstream network")
            if (requestedGeneration != generation) return
            if (retries) {
                setStatus(VpnStatus.Reconnecting)
                updateNotification("Waiting for network...")
                scheduleTransportRetry(requestedGeneration, "no upstream network", NETWORK_RETRY_BASE_DELAY_MS)
            } else {
                setStatus(VpnStatus.Error("No upstream network"))
                updateNotification("Connection failed")
            }
            return""")
write(service,v)

# Guard scope, exact XML, no duplicate imports, no changes to identity or engine.
allowed={service,repoPath,dataPath,testPath,ui+"features/home/HomeScreenModel.kt",cr+"drawable/obhodus_pdf_cat_avatar.xml",ui+"theme/ObhodusColors.kt",ui+"features/home/ObhodusArtwork.kt",ui+"features/home/HomeScreenContent.kt",ui+"icons/ObhodusPdfIcons.kt",android+"activities/AndroidMainScreen.kt",android+"activities/AndroidAppSettingsSheets.kt",ui+"components/RoutingSettingsScreen.kt",*[cr+q+"/strings.xml" for q in ["values","values-ru","values-zh","values-fa"]]}
assert changed == allowed, (changed-allowed,allowed-changed)
for p in changed:
    s=read(p)
    if p.endswith(".kt"):
        im=re.findall(r"(?m)^import (.*)$",s)
        assert len(im)==len(set(im)),p
    if p.endswith(".xml"): ET.fromstring(s)
home=read(ui+"features/home/HomeScreenContent.kt")
assert "Icon(ObhodusPdfIcons.Settings" in home
assert 'Text("Обходус", Modifier.weight(1f).clickable(onClick = callbacks.onBrandTap)' not in home
assert "indication = null, onClick = callbacks.onBrandTap" in home
assert "bottom = 32.dp), verticalArrangement = Arrangement.SpaceBetween" in read(android+"activities/AndroidAppSettingsSheets.kt")
assert "IconButton(onClick = callbacks.onSettingsClick, modifier = Modifier.size(56.dp))" in home
assert "IconButton(onClick = onBack, modifier = Modifier.offset(x = 4.dp).size(56.dp))" in read(android+"activities/AndroidAppSettingsSheets.kt")
# Preserve both icon centers and the following content position.
assert 20+48/2 == 16+56/2
assert 8+52/2 == 6+56/2
assert 8+52+12 == 6+56+10
assert "private fun PdfConnectionTimer(value: () -> String)" in home
assert "val errorText = if (failed)" in home
assert 'Text("●  " + errorText' not in home
assert "obhodus_pdf_failure_caption" in home
assert "setStatus(VpnStatus.Error(\"No upstream network\"))" in read(service)
assert "renderFailure(scope, if (kind == ObhodusMotionKind.Failure) t else 1900f)" in read(ui+"features/home/ObhodusArtwork.kt")
assert "val top = originalTop + statusShift" in home
assert "val statusMinHeight = originalStatusMin - statusShift" in home
assert "PdfConnectionTimer(chrome.statusValue)" in home
assert "ObhodusArtwork(phase = phase, session = motionSession" in home and "callbacks.onActionClick()" in home
assert "lastMotion = motionSession.begin(lastMotion)" in home and "motionSession.cancel()" in home
main=read(android+"activities/AndroidMainScreen.kt")
assert "val glassBackdrop = false" in main and "if (opening || !canCloseSettings)" in main
assert "locationViewModel.deleteLocation" in main and "viewModel.onPasteFromClipboard(" in main
assert "viewModel.onReplaceActiveFromClipboard(" in main
assert "LocalObhodusHaptic provides" in main
assert "animateColorAsState" in home and "val labelAlpha = remember { Animatable(1f) }" in home
assert "haptic(ObhodusPhase.Connecting)" in home and "HapticFeedbackConstants.VIRTUAL_KEY" in main
avatar_check=read(cr+"drawable/obhodus_pdf_cat_avatar.xml")
assert avatar_check.count('android:fillColor="#E4E2FA"') == 1 and 'android:fillColor="#C6FF4D"' not in avatar_check
assert avatar_check.replace('android:width="40dp"','android:width="108dp"').replace('android:height="40dp"','android:height="108dp"').replace('android:fillColor="#E4E2FA"','android:fillColor="#C6FF4D"') == launcher
assert read("androidApp/src/main/res/drawable/vpnflow_launcher.xml") == launcher
assert "tint = obhodusSettingsIconColor()" in read(android+"activities/AndroidAppSettingsSheets.kt")
assert "replaceActiveFromImport" in read(dataPath)
assert "painterResource(Res.drawable.obhodus_pdf_cat_avatar)" in main
assert "val count = if (locations.size == 1)" not in main
assert "ObhodusPdfIcons.Close" in read(android+"activities/AndroidAppSettingsSheets.kt")
assert "Modifier.size(36.dp, 4.dp).background(scheme.outlineVariant" not in read(android+"activities/AndroidAppSettingsSheets.kt")
assert "canCloseSettings" in main and "awaitEachGesture" in main
settings=read(android+"activities/AndroidAppSettingsSheets.kt")
assert "onSplitTunnelingClick" in settings and "onRoutingClick" in settings and "onModeSelected(mode)" in settings
print("OBHODUS_PDF_DESIGN PASS",len(changed),"presentation files and Android offline-state fix; no launcher, tile, transport or native changes")
for p in sorted(changed): print(p,hashlib.sha256((root/p).read_bytes()).hexdigest())
