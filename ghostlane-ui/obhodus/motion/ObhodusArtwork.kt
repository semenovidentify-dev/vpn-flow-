package org.olcbox.app.ui.features.home

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.vector.PathParser
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.delay
import kotlin.coroutines.coroutineContext
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin
import kotlin.time.TimeSource

@Composable
internal fun ObhodusArtwork(
    phase: ObhodusPhase,
    session: ObhodusMotionSession,
    revision: Int,
    modifier: Modifier = Modifier
) {
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val lifecycleState by lifecycle.currentStateFlow.collectAsState()
    val visible = LocalFlowHomeVisible.current && lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    var plan by remember { mutableStateOf(ObhodusMotionPlan(ObhodusMotionKind.Static)) }
    val frame = remember { mutableFloatStateOf(0f) }
    val geometry = remember { ObhodusGeometry() }
    val lastWaiting = remember { WaitingSnapshot() }
    val entry = remember { mutableFloatStateOf(-1f) }
    // Key changes cancel the prior animation. A frame's state is read only in
    // Canvas draw, not in composition. No work is scheduled in static states.
    LaunchedEffect(phase, visible, revision, session) {
        val next = session.observe(phase, visible)
        val scale = coroutineContext[MotionDurationScale]
        if (!visible || next.kind == ObhodusMotionKind.Static ||
            (scale?.scaleFactor ?: 1f) <= 0f) {
            lastWaiting.scenario = null
            plan = ObhodusMotionPlan(ObhodusMotionKind.Static)
            return@LaunchedEffect
        }
        val scenario = next.scenario ?: return@LaunchedEffect
        entry.floatValue = if (next.kind == ObhodusMotionKind.Success && lastWaiting.scenario == scenario)
            lastWaiting.ms else -1f
        lastWaiting.scenario = null
        frame.floatValue = 0f
        plan = next
        try {
            if (next.kind == ObhodusMotionKind.Waiting) {
                val clock = TimeSource.Monotonic.markNow()
                while (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                    val speed = scale?.scaleFactor ?: 1f
                    if (speed <= 0f) break
                    val t = (clock.elapsedNow().inWholeMilliseconds / speed.coerceAtLeast(1f))
                    // Preserve entrance before wrapping the repeating part.
                    lastWaiting.scenario = scenario
                    lastWaiting.ms = t
                    frame.floatValue = t
                    delay(34L)
                }
            } else {
                val duration = when (next.kind) {
                    ObhodusMotionKind.Reverse -> 260f
                    ObhodusMotionKind.Failure -> 1900f
                    else -> scenario.finishMs.toFloat()
                }
                var previous = withFrameNanos { it }
                var elapsed = 0f
                while (elapsed < duration && lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                    val speed = scale?.scaleFactor ?: 1f
                    if (speed <= 0f) break
                    val now = withFrameNanos { it }
                    elapsed += ((now - previous) / 1_000_000f) / speed
                    previous = now
                    frame.floatValue = elapsed.coerceAtMost(duration)
                }
            }
        } finally {
            if (next.kind != ObhodusMotionKind.Waiting)
                plan = ObhodusMotionPlan(ObhodusMotionKind.Static)
        }
    }

    val valid = visible && when (plan.kind) {
        ObhodusMotionKind.Waiting -> phase == ObhodusPhase.Connecting || phase == ObhodusPhase.Connected
        ObhodusMotionKind.Success -> phase == ObhodusPhase.Connected
        ObhodusMotionKind.Reverse -> phase == ObhodusPhase.Stopping || phase == ObhodusPhase.Disconnected
        ObhodusMotionKind.Failure -> phase == ObhodusPhase.Failed
        ObhodusMotionKind.Static -> false
    }
    // One Canvas, one geometry, including the idle and final connected frames.
    // In static state no animation frame clock or periodic state updates are active.
    val scenario = plan.scenario ?: ObhodusScenario.Barrier
    val kind = if (valid) plan.kind else ObhodusMotionKind.Static
    Canvas(modifier) {
        val factor = minOf(size.width, size.height) / 320f
        translate((size.width - 320f * factor) / 2f, (size.height - 320f * factor) / 2f) {
            scale(factor, factor, Offset.Zero) {
                geometry.render(this, scenario, kind,
                    if (kind == ObhodusMotionKind.Static) 0f else frame.floatValue,
                    connectedStatic = phase == ObhodusPhase.Connected,
                    entryWait = if (kind == ObhodusMotionKind.Success) entry.floatValue else -1f)
            }
        }
    }
}

private class WaitingSnapshot {
    var scenario: ObhodusScenario? = null
    var ms = 0f
}

private val Ink = Color(0xFF111318)
private val White = Color.White
private val Lavender = Color(0xFFE8E6FF)
private val Lime = Color(0xFFC6FF4D)

private fun path(data: String): Path = PathParser().parsePathString(data).toPath()
private fun rounded(x: Float, y: Float, w: Float, h: Float, r: Float) =
    Path().apply { addRoundRect(RoundRect(x, y, x + w, y + h, r, r)) }

// Artwork coordinates adapted from approved PNG contours and the supplied SVG.
// All five scenarios share these exact shapes. Geometry is created once.
private class ObhodusGeometry {
    private val scene = rounded(8f, 8f, 304f, 304f, 68f)
    // Soften the external ends without changing the horizontal white baseline.
    // Cached scene-space mask intersects the animated body cut continuously.
    private val roundedBodyCut = path("M0 0 H320 V270 H232 C229 270 230 277 222 277 H64 C56 277 57 270 54 270 H0 Z")
    private val head = path("M85 292 C62 278 47 255 47 230 C47 207 56 184 69 162 C74 141 80 111 90 115 C101 115 119 134 125 139 C138 138 150 138 163 139 C174 127 188 114 196 115 C207 115 213 145 218 162 C232 185 239 207 239 230 C239 255 224 278 201 292 Z")
    private val glasses = path("M60 170 C69 169 108 170 122 170 C132 170 138 173 143 175 C148 173 154 170 164 170 H225 C231 170 235 173 235 177 C235 181 231 184 226 184 L216 184 C213 208 205 215 190 216 H174 C158 216 152 205 149 190 C148 187 146 186 143 186 C140 186 138 187 137 190 C134 205 128 216 112 216 H96 C81 216 74 208 71 184 H60 C54 184 51 181 51 177 C51 173 54 170 60 170 Z")
    private val star = path("M244 62 C249 80 254 89 278 96 C254 103 249 112 244 130 C239 112 234 103 210 96 C234 89 239 80 244 62 Z")
    private val paw = path("M0 13 C0 1 11 -7 23 -7 C35 -7 45 2 45 13 C45 19 41 22 35 21 C31 21 28 20 26 18 C22 22 17 22 13 19 C9 21 3 21 1 18 C0 17 0 15 0 13 Z")
    private val beam = rounded(48f, 185f, 224f, 56f, 11f)
    private val stripes = path("M30 241 L86 185 H126 L70 241 Z M106 241 L162 185 H202 L146 241 Z M182 241 L238 185 H278 L222 241 Z M258 241 L314 185 H354 L298 241 Z")
    private val contour = Stroke(width = 10f, cap = StrokeCap.Round, join = StrokeJoin.Round)
    private val beamStroke = Stroke(width = 7f, join = StrokeJoin.Round)
    private val paperStroke = Stroke(width = 4f, join = StrokeJoin.Round)
    private val starStroke = Stroke(width = 9f, join = StrokeJoin.Round)
    private val glyphStroke = Stroke(width = 1.4f, cap = StrokeCap.Round, join = StrokeJoin.Round)
    // Small outline lettering avoids per-frame text shaping or font measurement.
    private val paperTitle = path("M0 0 H4 Q7 0 7 2 Q7 4 4 4 H2 M4 4 Q7 4 7 6 Q7 8 4 8 H0 M9 8 L12 0 L15 8 M10 5 H14 M23 8 V0 H19 Q16 0 16 2 Q16 4 19 4 H23 M19 4 L16 8 M25 8 V0 H29 Q32 0 32 2 Q32 4 29 4 H25 M29 4 Q32 4 32 6 Q32 8 29 8 H25 M34 8 L37 0 H41 V8 M43 8 V0 H49 M43 4 H48 M43 8 H49 M51 0 V8 M57 0 V8 M51 4 H57 M59 0 V8 L65 0 V8 M67 0 V8 H73 M67 4 H72 M67 0 H73")
    private val approvalTitle = path("M0 4 Q0 0 3 0 Q6 0 6 4 Q6 8 3 8 Q0 8 0 4 Z M9 8 L11 0 H15 V8 M8 8 H16 V10 M19 4 Q19 0 22 0 Q25 0 25 4 Q25 8 22 8 Q19 8 19 4 Z M28 0 H34 M28 0 V8 H32 Q35 8 35 6 Q35 4 32 4 H28 M38 8 V0 H42 Q45 0 45 2 Q45 4 42 4 H38 M48 0 V8 H54 M48 4 H53 M48 0 H54 M57 0 V8 M63 0 V8 M57 4 H63 M66 4 Q66 0 69 0 Q72 0 72 4 Q72 8 69 8 Q66 8 66 4 Z")

    // Hand-kerned vector digits: optically balanced 4, 5 and narrow 1.
    // 146-unit ink width centered at x160, no runtime text shaping.
    private val errorDigits = path("M0 39 L26 0 H39 V40 H48 V51 H39 V64 H26 V51 H0 Z M13 40 H26 V20 Z M60 0 H101 V12 H73 L71 26 Q77 23 84 23 Q105 23 105 44 Q105 66 82 66 Q65 66 56 56 L64 46 Q72 54 81 54 Q92 54 92 44 Q92 34 81 34 Q74 34 68 39 L57 34 Z M116 13 L134 0 H146 V64 H132 V16 L116 26 Z").apply {
        fillType = androidx.compose.ui.graphics.PathFillType.EvenOdd
    }
    // "КОТ НЕ НАЙДЕН", cached outlines.
    private val errorCaption = path("M0 0 V8 M6 0 L0 4 L6 8 M9 4 Q9 0 12 0 Q15 0 15 4 Q15 8 12 8 Q9 8 9 4 Z M18 0 H25 M21.5 0 V8 M32 0 V8 M38 0 V8 M32 4 H38 M41 0 V8 H47 M41 0 H47 M41 4 H46 M54 0 V8 M60 0 V8 M54 4 H60 M63 8 L66 0 L69 8 M64 5 H68 M72 0 V8 L78 0 V8 M73 -2 Q75 -0.5 77 -2 M81 8 L83 0 H87 V8 M80 8 H88 V10 M80 8 V10 M91 0 V8 H97 M91 0 H97 M91 4 H96 M100 0 V8 M106 0 V8 M100 4 H106")
    // Cached 2D pixel hand from the approved HTML concept.
    private val pixelHandOuter = path("M12 0 H24 V8 H30 V30 H36 V24 H48 V30 H60 V36 H66 V66 H60 V78 H54 V84 H18 V72 H12 V60 H6 V48 H0 V36 H6 V30 H18 V42 H12 Z")
    private val pixelHandInner = path("M18 6 H24 V42 H30 V36 H36 V30 H42 V42 H48 V36 H54 V42 H60 V60 H54 V72 H48 V78 H24 V66 H18 V54 H12 V42 H6 V36 H12 V42 H24 V48 H30 V42 H18 Z")
    private val swipeSelection = rounded(39f,175f,242f,110f,3f)
    private val swipeSelectionStroke = Stroke(width = 1.8f)
    private val newStar = floatArrayOf(1000f,0f,1170f,1.12f,1250f,1f)
    private val portalTrack = floatArrayOf(0f,.8f,160f,1f,690f,1f,970f,0f)
    private val diveTrack = floatArrayOf(0f,0f,150f,-10f,340f,152f,470f,152f,770f,0f)
    private val barrierStar = floatArrayOf(700f,0f,850f,1.15f,920f,1f)
    private val portalStar = floatArrayOf(790f,0f,970f,1.15f,1050f,1f)
    private val stampStar = floatArrayOf(820f,0f,1000f,1.15f,1100f,1f)
    private val stampY = floatArrayOf(0f,-45f,230f,0f,430f,-42f)
    private val stampAlpha = floatArrayOf(0f,0f,80f,1f,330f,1f,430f,0f)

    // Failure: same approved head, beam and paws. Cached SVG paths, no bitmap,
    // font measurement, infinite loop or changes to successful motion timelines.
    private val injuredHead = path("M85 292 C62 278 47 255 47 230 C47 207 56 184 69 162 C74 141 80 111 90 115 C101 115 119 134 125 139 C138 138 150 138 163 139 C180 124 196 118 209 131 C223 143 224 158 213 161 C232 185 239 207 239 230 C239 255 224 278 201 292 Z")
    private val panHandle = path("M191 69 L272 39 Q282 36 286 45 Q289 54 279 58 L199 90 Z")
    private val panBody = path("M68 64 Q68 105 135 111 Q202 108 202 64 Z")
    private val panLetters = path("M0 16 V0 H7 Q13 0 13 5 Q13 10 7 10 H0 M20 0 V16 M32 0 L20 8 L32 16 M39 0 V16 M51 0 V16 M39 8 H51")
    private val band = rounded(-24f,-10f,48f,20f,8f)
    private val bandPad = rounded(-9f,-8f,18f,16f,3f)
    private val heart = path("M160 91 C148 80 123 67 123 49 C123 29 147 25 160 42 C173 25 197 29 197 49 C197 67 172 80 160 91 Z")
    private val impactLeft = path("M76 104 L55 93 L72 84 L62 65 L86 74 L100 53 L107 82 L127 93 L102 101 Z")
    private val impactRight = path("M220 107 L237 89 L234 113 L257 121 L233 129 L228 149 L215 128 L196 121 Z")
    private val failureY = floatArrayOf(0f,0f,570f,0f,670f,25f,900f,150f,1110f,150f,1550f,8f,1900f,8f)
    private val panX = floatArrayOf(0f,145f,180f,145f,570f,0f,670f,0f,850f,-20f,1200f,-270f,1900f,-270f)
    private val panY = floatArrayOf(0f,-170f,180f,-170f,570f,-12f,670f,22f,850f,-44f,1200f,-180f,1900f,-180f)
    private val panAngle = floatArrayOf(0f,65f,180f,65f,570f,-13f,670f,-18f,850f,-42f,1200f,-100f,1900f,-100f)
    private val failureStroke = Stroke(5f,cap=StrokeCap.Round,join=StrokeJoin.Round)
    private val bandStroke = Stroke(3f,cap=StrokeCap.Round,join=StrokeJoin.Round)
    private fun DrawScope.plaster(x: Float,y: Float,angle: Float,factor: Float) {
        translate(x,y) { rotate(angle,Offset.Zero) { scale(factor,factor,Offset.Zero) {
            drawPath(band,Color(0xFFF2DDBB)); drawPath(band,Ink,style=bandStroke)
            drawPath(bandPad,White); drawPath(bandPad,Ink,style=Stroke(1.8f))
            for (dx in listOf(-16f,16f)) {
                drawCircle(Ink,1.7f,Offset(dx,-4f)); drawCircle(Ink,1.7f,Offset(dx,4f))
            }
        } } }
    }
    private fun renderFailure(scope: DrawScope, time: Float) = with(scope) {
        val t = time.coerceIn(0f,1900f)
        val y = obhodusTrack(t,failureY)
        val injured = t >= 950f
        val pawAlpha = 1f-obhodusEase(t,620,880)+obhodusEase(t,1190,1530)
        val heartScale = obhodusEase(t,1500,1780)
        val panActive = t < 1200f
        drawPath(scene,Lavender)
        clipPath(scene) {
            // Clip at the beam top so the falling cat never leaks below the barrier.
            clipRect(bottom=185f) {
                translate(16f,-16f+y) {
                    scale(.9f,.9f,Offset(143f,110f)) {
                        val h = if (injured) injuredHead else head
                        drawPath(h,White); drawPath(h,Ink,style=contour)
                        if (injured) {
                            drawLine(Ink,Offset(185f,139f),Offset(211f,160f),6f,StrokeCap.Round)
                            drawOval(Color(0xFFD6C8EB),Offset(100f,166f),Size(34f,30f))
                            drawLine(Ink,Offset(110f,177f),Offset(124f,191f),6f,StrokeCap.Round)
                            drawLine(Ink,Offset(124f,177f),Offset(110f,191f),6f,StrokeCap.Round)
                            drawLine(Ink,Offset(165f,178f),Offset(183f,178f),6f,StrokeCap.Round)
                            drawCircle(Ink,4f,Offset(174f,182f))
                            drawRoundRect(Ink,Offset(137f,194f),Size(16f,6f),CornerRadius(3f))
                            plaster(104f,143f,-27f,.85f)
                        } else {
                            drawCircle(Ink,7.5f,Offset(117f,184f))
                            drawCircle(Ink,7.5f,Offset(174f,184f))
                            drawRoundRect(Ink,Offset(135f,194f),Size(20f,7f),CornerRadius(3.5f))
                        }
                    }
                }
            }
            drawRoundRect(Ink,Offset(68f,225f),Size(23f,51f),CornerRadius(9f))
            drawRoundRect(Ink,Offset(229f,225f),Size(23f,51f),CornerRadius(9f))
            drawPath(beam,Lavender)
            clipPath(beam) { drawPath(stripes,Ink) }
            drawPath(beam,Ink,style=beamStroke)
            if (pawAlpha > 0f) for (x in listOf(62f,213f)) {
                translate(x,176f) {
                    drawPath(paw,White,alpha=pawAlpha); drawPath(paw,Ink,alpha=pawAlpha,style=beamStroke)
                }
            }
            val flash = obhodusEase(t,600,650)*(1f-obhodusEase(t,700,780))
            if (flash > 0f) {
                drawPath(impactLeft,Lime,alpha=flash); drawPath(impactLeft,Ink,alpha=flash,style=bandStroke)
                drawPath(impactRight,Lime,alpha=flash); drawPath(impactRight,Ink,alpha=flash,style=bandStroke)
            }
            if (panActive) translate(obhodusTrack(t,panX),obhodusTrack(t,panY)) {
                rotate(obhodusTrack(t,panAngle),Offset(160f,94f)) {
                    drawPath(panHandle,Ink); drawPath(panBody,Ink,style=failureStroke); drawPath(panBody,Ink)
                    drawOval(Color(0xFF777981),Offset(68f,34f),Size(134f,58f))
                    drawOval(Ink,Offset(68f,34f),Size(134f,58f),style=failureStroke)
                    drawOval(Color(0xFF383940),Offset(82f,44f),Size(106f,40f))
                    drawOval(Ink,Offset(82f,44f),Size(106f,40f),style=bandStroke)
                    translate(109f,56f) { drawPath(panLetters,White,style=bandStroke) }
                }
            }
            if (heartScale > 0f) scale(heartScale,heartScale,Offset(160f,59f)) {
                drawPath(heart,Lime); drawPath(heart,Ink,style=failureStroke)
                plaster(160f,59f,-35f,.7f)
            }
        }
    }

    fun render(scope: DrawScope, scenario: ObhodusScenario, kind: ObhodusMotionKind, t: Float,
        connectedStatic: Boolean, entryWait: Float) = with(scope) {
        var mix = 0f
        var pose = 0f
        var barrierAlpha = 1f
        var postAlpha = 1f
        var barrierAngle = 0f
        var barrierY = 0f
        var catY = 0f
        var portal = 0f
        var glassesAlpha = 0f
        var glassesY = 0f
        var starScale = 0f
        var paperAlpha = 0f
        var paperY = 0f
        var seal = 0f
        var stamp = 0f
        var stampOffset = 0f
        var blink = false
        var dots = 0f
        var barrierX = 0f
        var pawRelease = 0f
        var fingerAlpha = 0f
        var fingerX = 0f
        var fingerY = 0f
        var selectionAlpha = 0f
        var touchRing = 0f
        var touchRadius = 12f
        var errorAlpha = 0f
        var rayVisibility = 1f
        if (kind == ObhodusMotionKind.Static) {
            if (connectedStatic) {
                mix = 1f; pose = 1f; glassesAlpha = 1f; starScale = 1f
                barrierAlpha = 0f; postAlpha = 0f
            }
        } else if (kind == ObhodusMotionKind.Waiting) {
            val f = (t % 1600f) / 1600f
            blink = f > .75f && f < .83f
            when (scenario) {
                ObhodusScenario.Barrier -> barrierAngle = -4f * (.5f - .5f * cos(f * 2f * PI.toFloat()))
                ObhodusScenario.Portal -> portal = .8f * obhodusEase(t,0,260) * (.96f + .04f * sin(t / 340f))
                ObhodusScenario.Stamp -> {
                    paperAlpha = obhodusEase(t,0,240)
                    paperY = 100f * (1f - paperAlpha)
                    dots = t % 1200f
                }
                ObhodusScenario.PixelSwipe -> {
                    // Wait at the contact point until the VPN really connects.
                    val enter = obhodusEase(t,0,300)
                    fingerAlpha = enter
                    fingerX = 302f - 84f * enter
                    fingerY = 291f - 95f * enter
                    selectionAlpha = obhodusEase(t,260,400)
                    val pulse = ((t-300f).coerceAtLeast(0f) % 1400f) / 1400f
                    touchRing = selectionAlpha * (1f - pulse) * obhodusEase(t,300,420) * .55f
                    touchRadius = 12f + 14f*pulse
                    rayVisibility = 1f - .7f*enter
                }
                ObhodusScenario.Error451 -> {
                    catY = 190f * obhodusEase(t,0,320)
                    errorAlpha = obhodusEase(t,250,450)
                    rayVisibility = 1f - obhodusEase(t,0,220)
                    barrierAngle = 4f * sin(t / 180f) * errorAlpha
                }
            }
        } else if (kind == ObhodusMotionKind.Reverse) {
            mix = 1f - obhodusEase(t,0,260)
            pose = mix
            glassesAlpha = mix
            starScale = mix
            barrierAlpha = 1f - mix
            postAlpha = barrierAlpha
            barrierAngle = -60f * mix
        } else {
            when (scenario) {
                ObhodusScenario.Barrier -> {
                    barrierAngle = -82f * obhodusEase(t,0,420)
                    barrierAlpha = 1f - obhodusEase(t,280,440)
                    postAlpha = 1f - obhodusEase(t,280,450)
                    mix = obhodusEase(t,300,630)
                    pose = obhodusEase(t,300,700)
                    glassesY = -40f * (1f-obhodusEase(t,430,700))
                    glassesAlpha = obhodusEase(t,430,550)
                    starScale = obhodusTrack(t,barrierStar)
                }
                ObhodusScenario.Portal -> {
                    portal = obhodusTrack(t,portalTrack)
                    catY = obhodusTrack(t,diveTrack)
                    barrierAlpha = 1f - obhodusEase(t,300,440)
                    postAlpha = barrierAlpha
                    mix = obhodusEase(t,370,700)
                    pose = obhodusEase(t,340,470)
                    glassesAlpha = obhodusEase(t,440,470)
                    starScale = obhodusTrack(t,portalStar)
                }
                ObhodusScenario.Stamp -> {
                    stampOffset = obhodusTrack(t,stampY)
                    stamp = obhodusTrack(t,stampAlpha)
                    seal = obhodusEase(t,230,270)
                    paperAlpha = 1f - obhodusEase(t,580,820)
                    paperY = 105f * obhodusEase(t,550,820)
                    barrierY = 85f * obhodusEase(t,450,730)
                    barrierAlpha = 1f - obhodusEase(t,450,730)
                    postAlpha = barrierAlpha
                    mix = obhodusEase(t,550,850)
                    pose = obhodusEase(t,550,850)
                    glassesY = -40f * (1f-obhodusEase(t,570,850))
                    glassesAlpha = obhodusEase(t,570,680)
                    starScale = obhodusTrack(t,stampStar)
                    dots = 1200f
                }
                ObhodusScenario.PixelSwipe -> {
                    val elapsed = entryWait.coerceAtLeast(0f)
                    val initial = obhodusEase(elapsed,0,300)
                    val enter = initial + (1f-initial)*obhodusEase(t,0,230)
                    val swipe = obhodusEase(t,310,760)
                    // Shared translation of hand, beam, posts and selection.
                    barrierX = 290f*swipe
                    barrierY = -18f*swipe
                    barrierAlpha = if (swipe < 1f) 1f else 0f
                    postAlpha = barrierAlpha
                    pawRelease = obhodusEase(t,220,310)
                    fingerX = 302f - 84f*enter + barrierX
                    fingerY = 291f - 95f*enter + barrierY
                    fingerAlpha = enter * (1f-obhodusEase(t,650,760))
                    val initialSelection = obhodusEase(elapsed,260,400)
                    selectionAlpha = (initialSelection + (1f-initialSelection)*obhodusEase(t,200,310)) * barrierAlpha
                    val pulse = ((elapsed-300f).coerceAtLeast(0f) % 1400f) / 1400f
                    touchRing = initialSelection*(1f-pulse)*obhodusEase(elapsed,300,420)*.55f*(1f-obhodusEase(t,0,160))
                    touchRadius = 12f+14f*pulse
                    rayVisibility = (1f-.7f*enter)*(1f-obhodusEase(t,310,560))
                    mix = obhodusEase(t,480,900)
                    pose = obhodusEase(t,480,900)
                    glassesY = -30f*(1f-obhodusEase(t,660,930))
                    glassesAlpha = obhodusEase(t,660,930)
                    starScale = obhodusTrack(t,newStar)
                }
                ObhodusScenario.Error451 -> {
                    val elapsed = entryWait.coerceAtLeast(0f)
                    val initialHide = obhodusEase(elapsed,0,320)
                    val hide = initialHide + (1f-initialHide)*obhodusEase(t,0,260)
                    val show = obhodusEase(t,560,1010)
                    catY = if (t < 560f) 190f*hide else -310f*(1f-show)
                    errorAlpha = (obhodusEase(elapsed,250,450) +
                        (1f-obhodusEase(elapsed,250,450))*obhodusEase(t,180,360)) *
                        (1f-obhodusEase(t,420,560))
                    rayVisibility = (1f-obhodusEase(elapsed,0,220))*(1f-obhodusEase(t,0,180))
                    barrierY = 105f*obhodusEase(t,380,690)
                    barrierAlpha = 1f-obhodusEase(t,380,690)
                    postAlpha = barrierAlpha
                    mix = obhodusEase(t,560,1010)
                    pose = obhodusEase(t,560,1010)
                    glassesAlpha = obhodusEase(t,480,560)
                    starScale = obhodusTrack(t,newStar)
                }
            }
        }
        // Match the exact waiting pose at the beginning of success.
        if (kind == ObhodusMotionKind.Success && t < 140f) {
            val blend = obhodusEase(t,0,140)
            val f = (entryWait.coerceAtLeast(0f) % 1600f) / 1600f
            when (scenario) {
                ObhodusScenario.Barrier -> {
                    val initial = -4f * (.5f - .5f * cos(f * 2f * PI.toFloat()))
                    barrierAngle = initial + (barrierAngle-initial)*blend
                }
                ObhodusScenario.Portal -> {
                    val initial = if (entryWait < 0f) 0f else
                        .8f * obhodusEase(entryWait,0,260) * (.96f + .04f * sin(entryWait / 340f))
                    portal = initial + (portal-initial)*blend
                }
                ObhodusScenario.Stamp -> {
                    val initial = obhodusEase(entryWait.coerceAtLeast(0f),0,240)
                    paperAlpha = initial + (paperAlpha-initial)*blend
                    paperY = 100f*(1f-initial)*(1f-blend) + paperY*blend
                    val initialDots = entryWait.coerceAtLeast(0f) % 1200f
                    dots = initialDots + (dots-initialDots)*blend
                }
                ObhodusScenario.PixelSwipe, ObhodusScenario.Error451 -> Unit // entry already blended above
            }
        }
        // Stamp uses one continuous pair of the original paws. They move
        // from the beam to the paper, then leave with the paper.
        val stampPaws = scenario == ObhodusScenario.Stamp &&
            (kind == ObhodusMotionKind.Waiting || kind == ObhodusMotionKind.Success)
        // Keep the grip continuous even for a fast connection. During exit
        // the paws follow the paper until both disappear.
        val stampGrip = if (kind == ObhodusMotionKind.Success)
            maxOf(paperAlpha, obhodusEase(t,0,140)) else paperAlpha
        val stampPawAlpha = if (kind == ObhodusMotionKind.Success) 1f-obhodusEase(t,580,820) else 1f
        drawPath(scene, lerp(Lavender,Lime,mix))
        clipPath(scene) {
            if (errorAlpha > 0f) {
                translate(87f,76f) { drawPath(errorDigits,Ink,alpha=errorAlpha) }
                translate(107f,158f) { drawPath(errorCaption,Ink,alpha=errorAlpha,style=glyphStroke) }
            }
            if (portal > 0f) drawOval(Ink, Offset(160f-111f*portal, 244f-22f*portal), Size(222f*portal,44f*portal))
            val bodyBottom = minOf(241f + 36f*pose, 277f - 33f*portal)
            clipRect(bottom = bodyBottom) {
                clipPath(roundedBodyCut) {
                translate(16f * (1f-pose), -16f*(1f-pose)+catY) {
                    scale(.90f+.10f*pose, .90f+.10f*pose, Offset(143f,110f)) {
                        drawPath(head,White)
                        drawPath(head,Ink,style=contour)
                        val eyes = 1f-glassesAlpha
                        if (!blink && eyes > 0f) {
                            drawCircle(Ink,7.5f,Offset(117f,184f),alpha=eyes)
                            drawCircle(Ink,7.5f,Offset(174f,184f),alpha=eyes)
                        }
                        if (eyes > 0f) drawRoundRect(Ink,Offset(135f,194f),Size(20f,7f),CornerRadius(3.5f),alpha=eyes)
                        if (glassesAlpha > 0f) translate(top=glassesY) {
                            drawPath(glasses,Ink,alpha=glassesAlpha)
                        }
                    }
                }
                }
            }
            val rayAlpha = (1f-pose)*rayVisibility
            if (rayAlpha > 0f) {
                drawLine(Ink,Offset(214f,58f),Offset(220f,35f),strokeWidth=11f,cap=StrokeCap.Round,alpha=rayAlpha)
                drawLine(Ink,Offset(237f,70f),Offset(253f,51f),strokeWidth=11f,cap=StrokeCap.Round,alpha=rayAlpha)
                drawLine(Ink,Offset(251f,90f),Offset(272f,83f),strokeWidth=11f,cap=StrokeCap.Round,alpha=rayAlpha)
            }
            if (postAlpha > 0f) translate(left=barrierX, top=if (scenario == ObhodusScenario.PixelSwipe) barrierY else 0f) {
                drawRoundRect(Ink,Offset(68f,225f),Size(23f,51f),CornerRadius(9f),alpha=postAlpha)
                drawRoundRect(Ink,Offset(229f,225f),Size(23f,51f),CornerRadius(9f),alpha=postAlpha)
            }
            if (barrierAlpha > 0f) translate(left=barrierX, top=barrierY) {
                rotate(barrierAngle,Offset(52f,192f)) {
                    drawPath(beam,Lavender,alpha=barrierAlpha)
                    clipPath(beam) { drawPath(stripes,Ink,alpha=barrierAlpha) }
                    drawPath(beam,Ink,alpha=barrierAlpha,style=beamStroke)
                }
                val hand = barrierAlpha * (1f-pawRelease) * (1f-obhodusEase(kotlin.math.abs(barrierAngle),4,22))
                if (!stampPaws && hand > 0f && catY < 40f) {
                    for (i in 0..1) translate(left=if (i==0) 62f else 213f, top=176f) {
                        drawPath(paw,White,alpha=hand)
                        drawPath(paw,Ink,alpha=hand,style=beamStroke)
                    }
                }
            }
            if (selectionAlpha > 0f) translate(left=barrierX,top=barrierY) {
                drawPath(swipeSelection,Ink,alpha=selectionAlpha*.75f,style=swipeSelectionStroke)
                for (i in 0..3) {
                    val at = Offset(if (i%2==0) 35f else 277f, if (i<2) 171f else 281f)
                    drawRect(White,at,Size(8f,8f),alpha=selectionAlpha)
                    drawRect(Ink,at,Size(8f,8f),alpha=selectionAlpha,style=swipeSelectionStroke)
                }
            }
            if (touchRing > 0f)
                drawCircle(Ink,touchRadius,Offset(fingerX+13f,fingerY+1f),alpha=touchRing,style=swipeSelectionStroke)
            if (fingerAlpha > 0f) translate(left=fingerX,top=fingerY) {
                scale(.78f,.78f,Offset.Zero) {
                    drawPath(pixelHandOuter,Ink,alpha=fingerAlpha)
                    drawPath(pixelHandInner,White,alpha=fingerAlpha)
                }
            }
            if (paperAlpha > 0f) translate(top=paperY) {
                drawRoundRect(White,Offset(99f,176f),Size(122f,77f),CornerRadius(9f),alpha=paperAlpha)
                drawRoundRect(Ink,Offset(99f,176f),Size(122f,77f),CornerRadius(9f),alpha=paperAlpha,style=paperStroke)
                translate(124f,187f) { drawPath(paperTitle,Ink,alpha=paperAlpha,style=glyphStroke) }
                for (i in 0..2) if (seal < 1f) drawCircle(Ink,3f,Offset(148f+12f*i,219f),
                    alpha=paperAlpha*(1f-seal)*(if(dots>=i*280f) 1f else .22f))
                if (seal > 0f) rotate(-8f,Offset(160f,219f)) {
                    val a = seal * paperAlpha
                    drawRoundRect(Lime,Offset(108f,206f),Size(104f,26f),CornerRadius(4f),alpha=a)
                    drawRoundRect(Ink,Offset(108f,206f),Size(104f,26f),CornerRadius(4f),alpha=a,style=paperStroke)
                    translate(124f,214f) { drawPath(approvalTitle,Ink,alpha=a,style=glyphStroke) }
                }
            }
            if (stampPaws && stampPawAlpha > 0f) {
                // Grip the side edges below the heading, not the lettering.
                // With the 7-unit stroke, paws end at x121.5 and start at
                // x198.5; the title ink is x123.3..197.7.
                val y = 176f + (32f + paperY)*stampGrip
                for (i in 0..1) {
                    val x = if (i==0) 62f+11f*stampGrip else 213f-11f*stampGrip
                    translate(left=x,top=y) {
                        drawPath(paw,White,alpha=stampPawAlpha)
                        drawPath(paw,Ink,alpha=stampPawAlpha,style=beamStroke)
                    }
                }
            }
            if (stamp > 0f) translate(top=stampOffset) {
                drawRoundRect(Ink,Offset(148f,166f),Size(24f,38f),CornerRadius(9f),alpha=stamp)
                drawRoundRect(Ink,Offset(128f,199f),Size(64f,15f),CornerRadius(5f),alpha=stamp)
            }
            if (starScale > 0f) scale(starScale,starScale,Offset(244f,96f)) {
                drawPath(star,White)
                drawPath(star,Ink,style=starStroke)
            }
        }
    }
}
