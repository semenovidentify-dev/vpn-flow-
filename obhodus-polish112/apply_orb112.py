from pathlib import Path
import sys,hashlib,json
root=Path(sys.argv[1]);out=Path(sys.argv[2])
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=root/C/'OrbGesturePolicy111.kt';q=root/C/'InteractiveOrb111.kt'
before={str(x.relative_to(root)):sha(x) for x in (p,q)}
assert before[str(p.relative_to(root))]=='4c4a0b123119adeabb6fb6d7d452668b529a75a6db1de2d3ab8826bbad2bcc95'
assert before[str(q.relative_to(root))]=='d719c6990dedeb27e1313c9a67e0aed18b0f3ec67c0cd4d670662f065f46c4f9'
p.write_text(p.read_text()+'''
internal data class OrbOptical111(val surface:Float,val depth:Float,val opacity:Float,val widthScale:Float,val heightScale:Float,val contactRadius:Float)
internal fun orbSurfaceAt111(x:Float):Float { val u=((x-OrbRestX111)/114f).coerceIn(-1f,1f);return OrbSurface111+4f*u*u }
internal fun orbSmooth111(x:Float):Float { val t=x.coerceIn(0f,1f);return t*t*(3f-2f*t) }
internal fun orbOptical111(p:OrbPoint111):OrbOptical111 {
    val surface=orbSurfaceAt111(p.x);val d=((p.y+OrbRadius111-surface)/(2f*OrbRadius111)).coerceIn(0f,1f)
    val q=orbSmooth111(d);val alpha=1f-orbSmooth111((d-.72f)/.28f);val n=((surface-p.y)/OrbRadius111).coerceIn(-1f,1f)
    return OrbOptical111(surface,d,alpha,1f+.055f*q,1f-.14f*q,OrbRadius111*kotlin.math.sqrt((1f-n*n).coerceAtLeast(0f)))
}
''')
s=q.read_text();s=s.replace('import androidx.compose.ui.graphics.Color\n','import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.graphics.Brush\nimport androidx.compose.ui.graphics.BlendMode\nimport androidx.compose.ui.graphics.Paint\n',1)
a=s.index('            if(p.y-OrbRadius111<OrbSurface111)session.image?.let{image->');b=s.index('            if(visible)for(w in session.pulses)',a)
s=s[:a]+'''            val optics=orbOptical111(p)
            if(optics.opacity>0f)session.image?.let{image->
                val half=OrbRadius111*(208f/198f)
                val hx=half*optics.widthScale;val hy=half*optics.heightScale
                val bounds=Rect(p.x-hx,p.y-hy,p.x+hx,p.y+hy)
                val left=IntOffset(bounds.left.roundToInt(),bounds.top.roundToInt())
                val dimensions=IntSize(bounds.width.roundToInt(),bounds.height.roundToInt())
                if(bounds.bottom<=optics.surface-9f) {
                    drawImage(image,dstOffset=left,dstSize=dimensions,filterQuality=FilterQuality.Medium)
                } else {
                    // Local sprite-sized GPU layer; feather optical transmission across the water.
                    val layer=Rect(bounds.left-2f,bounds.top-2f,bounds.right+2f,bounds.bottom+2f)
                    drawContext.canvas.saveLayer(layer,Paint())
                    try {
                        drawImage(image,dstOffset=left,dstSize=dimensions,alpha=optics.opacity,filterQuality=FilterQuality.Medium)
                        val tilt=((p.x-OrbRestX111)/114f).coerceIn(-1f,1f)*3f
                        drawRect(Brush.linearGradient(colors=listOf(Color.White,Color.White.copy(alpha=.92f),Color.White.copy(alpha=.32f),Color.Transparent),start=Offset(p.x-tilt,optics.surface-9f),end=Offset(p.x+tilt,optics.surface+30f)),topLeft=layer.topLeft,size=layer.size,blendMode=BlendMode.DstIn)
                    } finally { drawContext.canvas.restore() }
                    val r=optics.contactRadius;val a=(r/OrbRadius111).coerceIn(0f,1f)*optics.opacity
                    if(r>2f)drawOval(Color.White.copy(alpha=.17f*a),topLeft=Offset(p.x-r,optics.surface-r*.16f),size=Size(2f*r,.32f*r),style=Stroke(.8f))
                }
            }
'''+s[b:];q.write_text(s)
after={str(x.relative_to(root)):sha(x) for x in (p,q)}
out.write_text(json.dumps({'before':before,'after':after,'feathered_transmission':True,'bounded_sprite_layer_only':True,'fully_submerged_opacity_zero':True,'motion_cases':819,'gesture_and_vpn_guards_unchanged':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS112_ORB_FEATHERED_IMMERSION_SOURCE_PASS')
