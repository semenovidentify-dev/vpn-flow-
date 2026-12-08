package org.olcbox.app.ui.features.home

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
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
import androidx.compose.ui.geometry.Rect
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
import androidx.compose.ui.layout.ContentScale
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.delay
import kotlin.coroutines.coroutineContext
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin
import kotlin.time.TimeSource
import org.jetbrains.compose.resources.painterResource
import multiplatform_app.sharedui.generated.resources.Res
import multiplatform_app.sharedui.generated.resources.obhodus_connected
import multiplatform_app.sharedui.generated.resources.obhodus_disconnected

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
    // Key changes cancel the prior animation. A frame's state is read only in
    // Canvas draw, not in composition. No work is scheduled in static states.
    LaunchedEffect(phase, visible, revision, session) {
        val next = session.observe(phase, visible)
        plan = ObhodusMotionPlan(ObhodusMotionKind.Static)
        frame.floatValue = 0f
        val scale = coroutineContext[MotionDurationScale]
        if (!visible || next.kind == ObhodusMotionKind.Static ||
            (scale?.scaleFactor ?: 1f) <= 0f) return@LaunchedEffect
        val scenario = next.scenario ?: return@LaunchedEffect
        plan = next
        try {
            if (next.kind == ObhodusMotionKind.Waiting) {
                val clock = TimeSource.Monotonic.markNow()
                while (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                    val speed = scale?.scaleFactor ?: 1f
                    if (speed <= 0f) break
                    val t = (clock.elapsedNow().inWholeMilliseconds / speed.coerceAtLeast(1f))
                    // Preserve entrance before wrapping the repeating part.
                    frame.floatValue = if (t < 3200f) t else 1600f + (t % 4800f)
                    delay(34L)
                }
            } else {
                val duration = if (next.kind == ObhodusMotionKind.Reverse) 260f else scenario.finishMs.toFloat()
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
            plan = ObhodusMotionPlan(ObhodusMotionKind.Static)
        }
    }

    val valid = visible && when (plan.kind) {
        ObhodusMotionKind.Waiting -> phase == ObhodusPhase.Connecting
        ObhodusMotionKind.Success -> phase == ObhodusPhase.Connected
        ObhodusMotionKind.Reverse -> phase == ObhodusPhase.Stopping || phase == ObhodusPhase.Disconnected
        ObhodusMotionKind.Static -> false
    }
    if (!valid) {
        Image(
            painter = painterResource(if (phase == ObhodusPhase.Connected)
                Res.drawable.obhodus_connected else Res.drawable.obhodus_disconnected),
            contentDescription = null, contentScale = ContentScale.Fit, modifier = modifier
        )
    } else {
        val scenario = plan.scenario ?: ObhodusScenario.Barrier
        val kind = plan.kind
        Canvas(modifier) {
            val factor = minOf(size.width, size.height) / 320f
            translate((size.width - 320f * factor) / 2f, (size.height - 320f * factor) / 2f) {
                scale(factor, factor, Offset.Zero) {
                    geometry.render(this, scenario, kind, frame.floatValue)
                }
            }
        }
    }
}

private val Ink = Color(0xFF111318)
private val White = Color.White
private val Lavender = Color(0xFFE8E6FF)
private val Lime = Color(0xFFC6FF4D)

private fun path(data: String): Path = PathParser().parsePathString(data).toPath()
private fun rounded(x: Float, y: Float, w: Float, h: Float, r: Float) =
    Path().apply { addRoundRect(RoundRect(Rect(x, y, x + w, y + h), CornerRadius(r, r))) }

// Artwork coordinates adapted from approved PNG contours and the supplied SVG.
// All three scenarios share these exact shapes. Geometry is created once.
private class ObhodusGeometry {
    private val scene = rounded(8f, 8f, 304f, 304f, 68f)
    private val head = path("M43 216 Q44 192 61 168 L71 133 Q77 110 86 110 Q96 107 109 118 L124 132 Q142 130 160 132 L183 112 Q196 105 205 116 Q215 132 219 158 L232 184 Q245 210 244 230 Q242 255 227 271 Q218 277 207 277 H82 Q68 277 58 268 Q42 249 42 232 Z")
    private val glasses = path("M58 170 H124 Q136 170 142 175 Q149 171 159 174 Q166 170 178 170 H225 Q239 170 235 182 L218 185 Q215 215 194 215 H171 Q153 215 149 190 Q144 184 140 190 Q135 215 116 215 H96 Q76 214 72 185 L56 182 Q49 177 58 170 Z")
    private val star = path("M244 61 Q250 88 279 96 Q250 103 244 131 Q237 103 209 96 Q237 88 244 61 Z")
    private val paw = path("M0 13 Q0 1 11 -4 Q24 -10 36 -2 Q45 4 45 14 Q44 20 36 20 Q32 20 28 17 Q24 22 18 18 Q13 22 8 18 Q0 20 0 13 Z")
    private val beam = rounded(48f, 185f, 224f, 56f, 11f)
    private val stripes = path("M30 241 L86 185 H126 L70 241 Z M106 241 L162 185 H202 L146 241 Z M182 241 L238 185 H278 L222 241 Z M258 241 L314 185 H354 L298 241 Z")
    private val contour = Stroke(width = 10f, cap = StrokeCap.Round, join = StrokeJoin.Round)
    private val beamStroke = Stroke(width = 7f, join = StrokeJoin.Round)
    private val paperStroke = Stroke(width = 4f, join = StrokeJoin.Round)
    private val starStroke = Stroke(width = 9f, join = StrokeJoin.Round)
    private val glyphStroke = Stroke(width = 1.4f, cap = StrokeCap.Round, join = StrokeJoin.Round)
    // Small outline lettering avoids per-frame text shaping or font measurement.
    private val paperTitle = path("M0 0 H6 L3 4 L6 8 H0 M9 8 L12 0 L15 8 M10 5 H14 M18 0 H23 Q26 0 26 2 Q26 4 23 4 H18 M18 0 V8 H23 Q26 8 26 6 Q26 4 23 4 M29 0 H35 M32 0 V8 M38 8 V0 H44 M38 4 H43 M38 8 H44 M47 0 V8 M53 0 V8 M47 4 H53 M56 0 V8 L62 0 V8 M65 0 V8 H71 M65 4 H70 M65 0 H71")
    private val approvalTitle = path("M0 4 Q0 0 3 0 Q6 0 6 4 Q6 8 3 8 Q0 8 0 4 Z M9 8 L11 0 H15 V8 M8 8 H16 V10 M19 4 Q19 0 22 0 Q25 0 25 4 Q25 8 22 8 Q19 8 19 4 Z M28 0 H34 M28 0 V8 H32 Q35 8 35 6 Q35 4 32 4 H28 M38 8 V0 H42 Q45 0 45 2 Q45 4 42 4 H38 M48 0 V8 H54 M48 4 H53 M48 0 H54 M57 0 V8 M63 0 V8 M57 4 H63 M66 4 Q66 0 69 0 Q72 0 72 4 Q72 8 69 8 Q66 8 66 4 Z")

    private val portalTrack = floatArrayOf(0f,.8f,160f,1f,690f,1f,970f,0f)
    private val diveTrack = floatArrayOf(0f,0f,150f,-10f,340f,152f,470f,152f,770f,0f)
    private val barrierStar = floatArrayOf(700f,0f,850f,1.15f,920f,1f)
    private val portalStar = floatArrayOf(790f,0f,970f,1.15f,1050f,1f)
    private val stampStar = floatArrayOf(820f,0f,1000f,1.15f,1100f,1f)
    private val stampY = floatArrayOf(0f,-45f,230f,0f,430f,-42f)
    private val stampAlpha = floatArrayOf(0f,0f,80f,1f,330f,1f,430f,0f)

    fun render(scope: DrawScope, scenario: ObhodusScenario, kind: ObhodusMotionKind, t: Float) = with(scope) {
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
        if (kind == ObhodusMotionKind.Waiting) {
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
            }
        }
        drawPath(scene, lerp(Lavender,Lime,mix))
        clipPath(scene) {
            if (portal > 0f) drawOval(Ink, Offset(160f-111f*portal, 244f-22f*portal), Size(222f*portal,44f*portal))
            clipRect(bottom = if (portal > 0f) 244f else 278f) {
                translate(17f * (1f-pose), -16f*(1f-pose)+catY) {
                    scale(.80f+.20f*pose, .80f+.20f*pose, Offset(143f,110f)) {
                        drawPath(head,White)
                        drawPath(head,Ink,style=contour)
                        val eyes = 1f-glassesAlpha
                        if (!blink && eyes > 0f) {
                            drawCircle(Ink,7f,Offset(112f,188f),alpha=eyes)
                            drawCircle(Ink,7f,Offset(177f,188f),alpha=eyes)
                        }
                        if (eyes > 0f) drawRoundRect(Ink,Offset(135f,199f),Size(20f,7f),CornerRadius(3.5f),alpha=eyes)
                        if (glassesAlpha > 0f) translate(top=glassesY) {
                            drawPath(glasses,Ink,alpha=glassesAlpha)
                        }
                    }
                }
            }
            if (kind == ObhodusMotionKind.Waiting) {
                drawLine(Ink,Offset(215f,55f),Offset(221f,78f),strokeWidth=6f,cap=StrokeCap.Round)
                drawLine(Ink,Offset(254f,65f),Offset(235f,86f),strokeWidth=6f,cap=StrokeCap.Round)
                drawLine(Ink,Offset(274f,99f),Offset(251f,107f),strokeWidth=6f,cap=StrokeCap.Round)
            }
            if (postAlpha > 0f) {
                drawRoundRect(Ink,Offset(68f,225f),Size(23f,51f),CornerRadius(9f),alpha=postAlpha)
                drawRoundRect(Ink,Offset(229f,225f),Size(23f,51f),CornerRadius(9f),alpha=postAlpha)
            }
            if (barrierAlpha > 0f) translate(top=barrierY) {
                rotate(barrierAngle,Offset(52f,192f)) {
                    drawPath(beam,Lavender,alpha=barrierAlpha)
                    clipPath(beam) { drawPath(stripes,Ink,alpha=barrierAlpha) }
                    drawPath(beam,Ink,alpha=barrierAlpha,style=beamStroke)
                }
                val hand = barrierAlpha * (1f-obhodusEase(kotlin.math.abs(barrierAngle),4,22))
                if (hand > 0f && catY < 40f) {
                    for (i in 0..1) translate(left=if (i==0) 62f else 213f, top=176f) {
                        drawPath(paw,White,alpha=hand)
                        drawPath(paw,Ink,alpha=hand,style=beamStroke)
                    }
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
                for (i in 0..1) {
                    val at = Offset(if(i==0) 86f else 208f,194f)
                    drawOval(White,at,Size(26f,20f),alpha=paperAlpha)
                    drawOval(Ink,at,Size(26f,20f),alpha=paperAlpha,style=paperStroke)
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
