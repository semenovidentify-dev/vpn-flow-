#!/usr/bin/env python3
"""Apply after adaptive Home overlay. Real measured bottom panel, with scroll only if needed."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home"
p=root/'HomeScreenContent.kt';s=p.read_text();here=Path(__file__).parent

def edit(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a));s=s.replace(a,b,1)
edit('import androidx.compose.ui.layout.ContentScale\n','import androidx.compose.ui.layout.ContentScale\nimport androidx.compose.ui.layout.Layout\nimport androidx.compose.ui.unit.Constraints\n')
a=s.index('                val artWidth=maxWidth.coerceAtMost(500.dp)',s.index('private fun FlowHome('))
b=s.index('                    // The resource is only the selected photograph:',a)
s=s[:a]+'''                val artWidth=minOf(maxWidth,500.dp)
                val viewport=maxHeight
                // Scaffold already reserves 16dp above the navigation-bar inset.
                // The measured panel (including large text/optional notices) is
                // placed last; normal tall screens use all remaining height.
                Layout(modifier=Modifier.fillMaxWidth().verticalScroll(scrollState),content={
'''+s[b:]
edit('''                    Box(Modifier.widthIn(max=500.dp).fillMaxWidth().height(artHeight),
                        contentAlignment=Alignment.Center) {''','''                    BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth()
                        .background(Brush.verticalGradient(listOf(photoSkyBottom368,photoSky368))),
                        contentAlignment=Alignment.BottomCenter) {
                        val photoHeight=minOf(maxHeight,maxWidth*(643f/488f))''')
edit('''                                Image(painterResource(Res.drawable.obhodus_photo_home_368),
                                    contentDescription=null,modifier=Modifier.fillMaxSize(),
                                    contentScale=ContentScale.Crop,
                                    colorFilter=if(connected)null else neutral)''','''                                // Extra tall space is a static sky extension,
                                // not an enlarged crop that cuts the cat or sign.
                                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.BottomCenter){
                                    Image(painterResource(Res.drawable.obhodus_photo_home_368),
                                        contentDescription=null,modifier=Modifier.fillMaxWidth().height(photoHeight),
                                        contentScale=ContentScale.Crop,
                                        colorFilter=if(connected)null else neutral)
                                }''')
edit('''                            })
                    }
                    }
                    if(failed) {''','''                            })
                    }
                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth(),
                        horizontalAlignment=Alignment.CenterHorizontally) {
                    if(failed) {''')
edit('''                        }
                    }
                }
            }
        } else {
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {''','''                        }
                    }
                    }
                }) { measurables,constraints ->
                    check(measurables.size==3)
                    val w=minOf(constraints.maxWidth,artWidth.roundToPx())
                    val natural=Constraints(maxWidth=w)
                    val panel=measurables[1].measure(natural)
                    val footer=measurables[2].measure(natural)
                    val ideal=(w*643f/488f).toInt().coerceAtLeast(1)
                    val geometry=lowerPanelGeometry369(viewport.roundToPx(),ideal,panel.height,footer.height,25.dp.roundToPx())
                    val art=measurables[0].measure(Constraints.fixed(w,geometry.artHeight))
                    layout(constraints.maxWidth,geometry.totalHeight){
                        art.placeRelative((constraints.maxWidth-art.width)/2,0)
                        panel.placeRelative((constraints.maxWidth-panel.width)/2,geometry.panelY)
                        footer.placeRelative((constraints.maxWidth-footer.width)/2,geometry.footerY)
                    }
                }
            }
        } else {
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {''')
p.write_text(s)
(root/'LowerPanelGeometry369.kt').write_bytes((here/'LowerPanelGeometry369.kt').read_bytes())
print('LOWER_PANEL_369_MEASURED_LAYOUT_APPLIED')
