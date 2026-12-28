package org.olcbox.app.ui.features.home
fun main(){
    var count=0
    for(v in listOf(180,420,590,700,780,840,1000,1300)) for(w in listOf(280,360,412,500))
        for(p in listOf(92,112,150,210,310)) for(f in listOf(0,40,120,240)) {
            val ideal=(w*643f/488f).toInt(); val g=lowerPanelGeometry369(v,ideal,p,f,25)
            check(g.totalHeight>=v&&g.artHeight>=ideal*.76f-1)
            check(g.panelY>=0&&g.panelY+p==g.footerY&&g.footerY+f==g.totalHeight)
            if((ideal*.76f).toInt()-25+p+f<=v) check(g.totalHeight==v)
            else check(g.totalHeight>v)
            if(f==0&&g.totalHeight==v)check(g.panelY+p==v)
            count++
        }
    // Actual preliminary 720x1280 large-font viewport: old 0.88 art reserve
    // clipped the glass shell below a visible CTA. It must now fit entirely.
    val compact=lowerPanelGeometry369(1031,949,260,0,50)
    check(compact.totalHeight==1031&&compact.panelY+260==1031)
    println("LOWER_PANEL_369_MEASURED_GEOMETRY_PASS $count")
}
