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
write(p,s)
# Native vectors traced from the PDF small glyphs, without raster assets or icon fonts.
icons='''package org.olcbox.app.ui.icons

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

internal object ObhodusPdfIcons {
    private fun glyph(name: String, data: String, mirror: Boolean = false): ImageVector =
        ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f, autoMirror = mirror).apply {
            addPath(pathData = addPathNodes(data), fill = SolidColor(Color.Black), pathFillType = PathFillType.EvenOdd)
        }.build()
    // Traced from embedded PDF pages 2, 6, 8, 9; optical extent 20/24, rounded corners.
    val Settings by lazy { glyph("PDFSettings", "M2.29 16.9 Q2.19 17 2.19 17.18 L2.19 17.93 Q2.19 18.11 2.29 18.21 L2.46 18.38 Q2.56 18.48 2.74 18.48 L3.49 18.48 Q3.67 18.48 3.76 18.63 L4.69 20.18 Q4.78 20.33 4.93 20.43 L5.74 20.97 Q5.89 21.07 6.07 21.07 L8.67 21.07 Q8.85 21.07 9.01 20.99 L9.43 20.78 Q9.59 20.7 9.71 20.56 L11.32 18.62 Q11.44 18.48 11.62 18.48 L21.26 18.48 Q21.44 18.48 21.52 18.32 L21.73 17.9 Q21.81 17.74 21.75 17.57 L21.5 16.8 Q21.44 16.63 21.26 16.63 L11.62 16.63 Q11.44 16.63 11.34 16.48 L10.8 15.67 Q10.7 15.52 10.56 15.41 L8.99 14.15 Q8.85 14.04 8.67 14.04 L6.07 14.04 Q5.89 14.04 5.74 14.14 L4.93 14.68 Q4.78 14.78 4.69 14.93 L3.76 16.48 Q3.67 16.63 3.49 16.63 L2.74 16.63 Q2.56 16.63 2.46 16.73 Z M6.5 16.02 Q6.63 15.89 6.81 15.89 L8.3 15.89 Q8.48 15.89 8.58 15.99 L8.75 16.16 Q8.85 16.26 8.89 16.44 L9.18 17.93 Q9.22 18.11 9.12 18.26 L8.58 19.07 Q8.48 19.22 8.3 19.22 L6.81 19.22 Q6.63 19.22 6.5 19.09 L5.65 18.24 Q5.52 18.11 5.52 17.93 L5.52 17.18 Q5.52 17 5.65 16.87 Z M21.75 6.43 Q21.81 6.26 21.73 6.1 L21.52 5.68 Q21.44 5.52 21.26 5.52 L20.51 5.52 Q20.33 5.52 20.23 5.37 L19.69 4.56 Q19.59 4.41 19.45 4.3 L17.88 3.04 Q17.74 2.93 17.56 2.93 L14.96 2.93 Q14.78 2.93 14.63 3.03 L13.82 3.57 Q13.67 3.67 13.58 3.82 L12.65 5.37 Q12.56 5.52 12.38 5.52 L2.74 5.52 Q2.56 5.52 2.46 5.62 L2.29 5.79 Q2.19 5.89 2.19 6.07 L2.19 6.82 Q2.19 7 2.29 7.1 L2.46 7.27 Q2.56 7.37 2.74 7.37 L12.38 7.37 Q12.56 7.37 12.65 7.52 L13.58 9.07 Q13.67 9.22 13.82 9.32 L14.63 9.86 Q14.78 9.96 14.96 9.96 L17.56 9.96 Q17.74 9.96 17.9 9.88 L18.32 9.67 Q18.48 9.59 18.6 9.45 L20.21 7.51 Q20.33 7.37 20.51 7.37 L21.26 7.37 Q21.44 7.37 21.5 7.2 Z M15.39 4.91 Q15.52 4.78 15.7 4.78 L17.19 4.78 Q17.37 4.78 17.47 4.88 L17.64 5.05 Q17.74 5.15 17.78 5.33 L18.07 6.82 Q18.11 7 18.01 7.15 L17.47 7.96 Q17.37 8.11 17.19 8.11 L15.7 8.11 Q15.52 8.11 15.39 7.98 L14.54 7.13 Q14.41 7 14.41 6.82 L14.41 6.07 Q14.41 5.89 14.54 5.76 Z") }
    val Globe by lazy { glyph("PDFGlobe", "M12.75 2.25 Q12.66 2.16 12.48 2.18 L9.56 2.47 Q9.38 2.49 9.22 2.57 L6.26 4.05 Q6.1 4.13 5.98 4.26 L3.6 6.95 Q3.48 7.08 3.42 7.25 L2.55 9.53 Q2.49 9.7 2.49 9.88 L2.49 10.84 Q2.49 11.02 2.4 11.11 L2.25 11.25 Q2.16 11.34 2.18 11.52 L2.47 14.12 Q2.49 14.3 2.57 14.46 L4.38 18.07 Q4.46 18.23 4.59 18.36 L5.64 19.41 Q5.77 19.54 5.93 19.63 L8.56 21.09 Q8.72 21.18 8.9 21.2 L11.49 21.49 Q11.67 21.51 11.76 21.6 L11.91 21.75 Q12 21.84 12.09 21.75 L12.24 21.6 Q12.33 21.51 12.51 21.51 L14.12 21.51 Q14.3 21.51 14.46 21.43 L18.07 19.62 Q18.23 19.54 18.35 19.4 L20.08 17.39 Q20.2 17.25 20.28 17.09 L21.1 15.44 Q21.18 15.28 21.2 15.1 L21.49 12.84 Q21.51 12.66 21.6 12.57 L21.75 12.42 Q21.84 12.33 21.82 12.15 L21.53 9.88 Q21.51 9.7 21.45 9.53 L20.91 7.91 Q20.85 7.74 20.76 7.59 L19.96 6.25 Q19.87 6.1 19.74 5.98 L17.05 3.6 Q16.92 3.48 16.75 3.41 L14.79 2.56 Q14.62 2.49 14.44 2.49 L13.16 2.49 Q12.98 2.49 12.89 2.4 Z M19.36 12.66 Q19.54 12.66 19.63 12.75 L19.78 12.89 Q19.87 12.98 19.87 13.16 L19.87 13.79 Q19.87 13.97 19.8 14.14 L18.96 16.09 Q18.89 16.26 18.76 16.39 L16.39 18.76 Q16.26 18.89 16.09 18.95 L14.47 19.48 Q14.3 19.54 14.22 19.38 L14.05 19.05 Q13.97 18.89 14.03 18.72 L14.89 16.1 Q14.95 15.93 14.95 15.75 L14.95 13.16 Q14.95 12.98 15.04 12.89 L15.19 12.75 Q15.28 12.66 15.46 12.66 Z M10.93 12.75 Q11.02 12.66 11.2 12.66 L12.8 12.66 Q12.98 12.66 13.07 12.75 L13.22 12.89 Q13.31 12.98 13.3 13.16 L12.99 17.07 Q12.98 17.25 12.9 17.41 L12.08 19.05 Q12 19.21 11.9 19.06 L11.44 18.38 Q11.34 18.23 11.32 18.05 L11.04 16.11 Q11.02 15.93 10.93 15.84 L10.78 15.7 Q10.69 15.61 10.69 15.43 L10.69 13.16 Q10.69 12.98 10.78 12.89 Z M4.37 12.75 Q4.46 12.66 4.64 12.66 L8.54 12.66 Q8.72 12.66 8.81 12.75 L8.96 12.89 Q9.05 12.98 9.05 13.16 L9.05 15.43 Q9.05 15.61 9.14 15.7 L9.29 15.84 Q9.38 15.93 9.38 16.11 L9.38 17.39 Q9.38 17.57 9.46 17.73 L9.95 18.73 Q10.03 18.89 9.95 19.05 L9.78 19.38 Q9.7 19.54 9.53 19.48 L7.91 18.95 Q7.74 18.89 7.61 18.76 L5.24 16.39 Q5.11 16.26 5.04 16.09 L4.2 14.14 Q4.13 13.97 4.13 13.79 L4.13 13.16 Q4.13 12.98 4.22 12.89 Z M11.92 4.95 Q12 4.79 12.09 4.94 L12.89 6.28 Q12.98 6.43 12.98 6.61 L12.98 7.56 Q12.98 7.74 13.07 7.83 L13.22 7.98 Q13.31 8.07 13.31 8.25 L13.31 10.51 Q13.31 10.69 13.22 10.78 L13.07 10.93 Q12.98 11.02 12.8 11.02 L11.2 11.02 Q11.02 11.02 10.93 10.93 L10.78 10.78 Q10.69 10.69 10.71 10.51 L11 6.93 Q11.02 6.75 11.1 6.59 Z M14.24 4.3 Q14.3 4.13 14.46 4.21 L16.1 5.03 Q16.26 5.11 16.4 5.23 L18.09 6.63 Q18.23 6.75 18.32 6.91 L19.78 9.54 Q19.87 9.7 19.87 9.88 L19.87 10.51 Q19.87 10.69 19.78 10.78 L19.63 10.93 Q19.54 11.02 19.36 11.02 L15.46 11.02 Q15.28 11.02 15.19 10.93 L15.04 10.78 Q14.95 10.69 14.95 10.51 L14.95 8.25 Q14.95 8.07 14.89 7.9 L14.03 5.28 Q13.97 5.11 14.03 4.94 Z M9.54 4.21 Q9.7 4.13 9.76 4.3 L9.97 4.94 Q10.03 5.11 9.97 5.28 L9.11 7.9 Q9.05 8.07 9.05 8.25 L9.05 10.51 Q9.05 10.69 8.96 10.78 L8.81 10.93 Q8.72 11.02 8.54 11.02 L4.64 11.02 Q4.46 11.02 4.4 10.85 L4.19 10.2 Q4.13 10.03 4.21 9.87 L5.69 6.91 Q5.77 6.75 5.91 6.63 L7.6 5.23 Q7.74 5.11 7.9 5.03 Z") }
    val Back by lazy { glyph("PDFBack", "M15.93 2.21 Q15.75 2.21 15.62 2.34 L6.71 11.25 Q6.58 11.38 6.58 11.56 L6.58 12.44 Q6.58 12.62 6.71 12.75 L15.62 21.66 Q15.75 21.79 15.93 21.79 L16.82 21.79 Q17 21.79 17.12 21.68 L17.3 21.49 Q17.42 21.38 17.42 21.2 L17.42 20.3 Q17.42 20.12 17.29 19.99 L9.63 12.34 Q9.5 12.21 9.5 12.09 L9.5 11.91 Q9.5 11.79 9.63 11.66 L17.29 4.01 Q17.42 3.88 17.42 3.7 L17.42 2.8 Q17.42 2.62 17.3 2.51 L17.12 2.32 Q17 2.21 16.82 2.21 Z", true) }
    val Chevron by lazy { glyph("PDFChevron", "M6.75 2.29 Q6.57 2.29 6.57 2.47 L6.57 3.82 Q6.57 4 6.7 4.13 L13.87 11.3 Q14 11.43 14 11.59 L14 11.84 Q14 12 13.87 12.13 L6.7 19.3 Q6.57 19.43 6.57 19.61 L6.57 20.96 Q6.57 21.14 6.73 21.22 L7.55 21.63 Q7.71 21.71 7.86 21.61 L9.28 20.67 Q9.43 20.57 9.55 20.44 L16.17 13.27 Q16.29 13.14 16.45 13.14 L16.7 13.14 Q16.86 13.14 16.92 12.97 L17.37 11.6 Q17.43 11.43 17.3 11.3 L8.42 2.42 Q8.29 2.29 8.11 2.29 Z", true) }
    val Server by lazy { glyph("PDFServer", "M5 3 H19 Q22 3 22 6 V9 Q22 12 19 12 H5 Q2 12 2 9 V6 Q2 3 5 3 Z M5 5 Q4 5 4 6 V9 Q4 10 5 10 H19 Q20 10 20 9 V6 Q20 5 19 5 Z M5 13 H19 Q22 13 22 16 V19 Q22 22 19 22 H5 Q2 22 2 19 V16 Q2 13 5 13 Z M5 15 Q4 15 4 16 V19 Q4 20 5 20 H19 Q20 20 20 19 V16 Q20 15 19 15 Z M7 6.2 A1.3 1.3 0 1 1 7 8.8 A1.3 1.3 0 1 1 7 6.2 Z M7 16.2 A1.3 1.3 0 1 1 7 18.8 A1.3 1.3 0 1 1 7 16.2 Z M12 7 H18 V8 H12 Z M12 17 H18 V18 H12 Z") }
    val Route by lazy { glyph("PDFRoute", "M19.33 2.7 Q19.22 2.56 19.06 2.48 L18.64 2.27 Q18.48 2.19 18.3 2.19 L16.44 2.19 Q16.26 2.19 16.1 2.27 L15.68 2.48 Q15.52 2.56 15.41 2.7 L14.15 4.27 Q14.04 4.41 13.86 4.41 L7.55 4.41 Q7.37 4.41 7.21 4.49 L6.05 5.07 Q5.89 5.15 5.76 5.28 L4.91 6.13 Q4.78 6.26 4.7 6.42 L4.49 6.84 Q4.41 7 4.41 7.18 L4.41 10.15 Q4.41 10.33 4.52 10.47 L5.78 12.05 Q5.89 12.19 6.05 12.27 L7.21 12.85 Q7.37 12.93 7.55 12.93 L15.71 12.93 Q15.89 12.93 16.05 13.01 L16.47 13.22 Q16.63 13.3 16.73 13.45 L17.27 14.26 Q17.37 14.41 17.37 14.59 L17.37 16.08 Q17.37 16.26 17.24 16.39 L16.02 17.61 Q15.89 17.74 15.71 17.74 L9.77 17.74 Q9.59 17.74 9.48 17.6 L8.22 16.03 Q8.11 15.89 7.95 15.81 L7.53 15.6 Q7.37 15.52 7.19 15.52 L5.33 15.52 Q5.15 15.52 4.99 15.6 L4.57 15.81 Q4.41 15.89 4.3 16.03 L3.41 17.23 Q3.3 17.37 3.3 17.55 L3.3 19.78 Q3.3 19.96 3.4 20.11 L3.94 20.92 Q4.04 21.07 4.2 21.15 L5.36 21.73 Q5.52 21.81 5.7 21.81 L6.82 21.81 Q7 21.81 7.16 21.73 L8.32 21.15 Q8.48 21.07 8.59 20.93 L9.48 19.73 Q9.59 19.59 9.77 19.59 L15.71 19.59 Q15.89 19.59 16.06 19.52 L17.57 18.92 Q17.74 18.85 17.87 18.72 L18.72 17.87 Q18.85 17.74 18.91 17.57 L19.53 15.69 Q19.59 15.52 19.49 15.42 L19.32 15.25 Q19.22 15.15 19.22 14.97 L19.22 13.85 Q19.22 13.67 19.11 13.53 L17.85 11.95 Q17.74 11.81 17.58 11.73 L16.42 11.15 Q16.26 11.07 16.08 11.07 L7.92 11.07 Q7.74 11.07 7.61 10.94 L6.39 9.72 Q6.26 9.59 6.26 9.41 L6.26 7.92 Q6.26 7.74 6.34 7.58 L6.55 7.16 Q6.63 7 6.78 6.9 L7.59 6.36 Q7.74 6.26 7.92 6.26 L13.86 6.26 Q14.04 6.26 14.15 6.4 L15.04 7.6 Q15.15 7.74 15.31 7.82 L16.47 8.4 Q16.63 8.48 16.81 8.48 L17.93 8.48 Q18.11 8.48 18.26 8.39 L19.81 7.46 Q19.96 7.37 20.03 7.2 L20.63 5.69 Q20.7 5.52 20.66 5.35 L20.37 4.21 Q20.33 4.04 20.22 3.9 Z M5.76 17.5 Q5.89 17.37 6.07 17.37 L6.45 17.37 Q6.63 17.37 6.76 17.5 L7.24 17.98 Q7.37 18.11 7.37 18.29 L7.37 19.04 Q7.37 19.22 7.24 19.35 L6.76 19.83 Q6.63 19.96 6.45 19.96 L6.07 19.96 Q5.89 19.96 5.76 19.83 L5.28 19.35 Q5.15 19.22 5.15 19.04 L5.15 18.29 Q5.15 18.11 5.28 17.98 Z M16.87 4.17 Q17 4.04 17.18 4.04 L17.56 4.04 Q17.74 4.04 17.87 4.17 L18.35 4.65 Q18.48 4.78 18.48 4.96 L18.48 5.71 Q18.48 5.89 18.35 6.02 L17.87 6.5 Q17.74 6.63 17.56 6.63 L17.18 6.63 Q17 6.63 16.87 6.5 L16.39 6.02 Q16.26 5.89 16.26 5.71 L16.26 4.96 Q16.26 4.78 16.39 4.65 Z") }
    val Apps by lazy { glyph("PDFApps", "M3.08 2.59 Q2.9 2.6 2.8 2.75 L2.3 3.55 Q2.2 3.7 2.2 3.88 L2.2 10.12 Q2.2 10.3 2.31 10.44 L3.59 12.06 Q3.7 12.2 3.57 12.33 L2.33 13.57 Q2.2 13.7 2.21 13.88 L2.59 20.92 Q2.6 21.1 2.75 21.2 L3.55 21.7 Q3.7 21.8 3.88 21.8 L9.82 21.8 Q10 21.8 10.11 21.66 L11.69 19.74 Q11.8 19.6 11.93 19.73 L13.87 21.67 Q14 21.8 14.18 21.8 L19.42 21.8 Q19.6 21.8 19.76 21.72 L20.94 21.18 Q21.1 21.1 21.12 20.92 L21.78 14.98 Q21.8 14.8 21.74 14.63 L21.16 13.07 Q21.1 12.9 20.95 12.79 L19.75 11.91 Q19.6 11.8 19.76 11.72 L20.94 11.18 Q21.1 11.1 21.16 10.93 L21.74 9.37 Q21.8 9.2 21.8 9.02 L21.8 4.98 Q21.8 4.8 21.74 4.63 L21.16 3.07 Q21.1 2.9 20.95 2.8 L20.15 2.3 Q20 2.2 19.82 2.2 L13.88 2.2 Q13.7 2.2 13.58 2.34 L11.92 4.26 Q11.8 4.4 11.69 4.26 L10.11 2.34 Q10 2.2 9.82 2.21 Z M13.99 14.58 Q14 14.4 14.18 14.39 L19.02 14.01 Q19.2 14 19.33 14.13 L19.87 14.67 Q20 14.8 19.99 14.98 L19.61 19.42 Q19.6 19.6 19.42 19.61 L14.58 19.99 Q14.4 20 14.3 19.85 L13.8 19.05 Q13.7 18.9 13.71 18.72 Z M3.99 14.58 Q4 14.4 4.18 14.39 L9.02 14.01 Q9.2 14 9.33 14.13 L9.87 14.67 Q10 14.8 10 14.98 L10 19.02 Q10 19.2 9.87 19.33 L9.33 19.87 Q9.2 20 9.02 20 L4.58 20 Q4.4 20 4.34 19.83 L3.76 18.27 Q3.7 18.1 3.71 17.92 Z M11.7 9.75 Q11.8 9.6 11.88 9.76 L12.52 10.94 Q12.6 11.1 12.76 11.18 L13.84 11.72 Q14 11.8 13.88 11.94 L11.92 14.26 Q11.8 14.4 11.69 14.26 L10.11 12.34 Q10 12.2 10.1 12.05 Z M14.28 4.14 Q14.4 4 14.58 4 L19.02 4 Q19.2 4 19.33 4.13 L19.87 4.67 Q20 4.8 20 4.98 L20 9.02 Q20 9.2 19.87 9.33 L19.33 9.87 Q19.2 10 19.02 9.99 L14.18 9.61 Q14 9.6 13.99 9.42 L13.71 4.98 Q13.7 4.8 13.82 4.66 Z M3.99 4.58 Q4 4.4 4.18 4.39 L9.02 4.01 Q9.2 4 9.33 4.13 L9.87 4.67 Q10 4.8 10 4.98 L10 9.02 Q10 9.2 9.87 9.33 L9.33 9.87 Q9.2 10 9.02 10 L4.58 10 Q4.4 10 4.32 9.84 L3.78 8.66 Q3.7 8.5 3.71 8.32 Z") }
    val AppsSelected by lazy { glyph("PDFAppsSelected", "M3.08 2.59 Q2.9 2.6 2.77 2.73 L2.33 3.17 Q2.2 3.3 2.2 3.48 L2.2 10.12 Q2.2 10.3 2.34 10.42 L3.86 11.68 Q4 11.8 3.86 11.92 L2.34 13.18 Q2.2 13.3 2.2 13.48 L2.2 20.12 Q2.2 20.3 2.35 20.4 L4.25 21.7 Q4.4 21.8 4.58 21.8 L9.02 21.8 Q9.2 21.8 9.34 21.68 L11.66 19.72 Q11.8 19.6 11.94 19.72 L14.26 21.68 Q14.4 21.8 14.58 21.79 L20.12 21.41 Q20.3 21.4 20.39 21.25 L21.71 19.05 Q21.8 18.9 21.79 18.72 L21.41 13.48 Q21.4 13.3 21.26 13.18 L19.74 11.92 Q19.6 11.8 19.72 11.66 L21.68 9.34 Q21.8 9.2 21.79 9.02 L21.41 3.48 Q21.4 3.3 21.27 3.17 L20.43 2.33 Q20.3 2.2 20.12 2.2 L13.88 2.2 Q13.7 2.2 13.57 2.32 L11.93 3.88 Q11.8 4 11.68 3.86 L10.42 2.34 Q10.3 2.2 10.12 2.21 Z M13.99 14.58 Q14 14.4 14.18 14.39 L19.02 14.01 Q19.2 14 19.33 14.13 L19.87 14.67 Q20 14.8 19.99 14.98 L19.61 19.42 Q19.6 19.6 19.42 19.61 L14.58 19.99 Q14.4 20 14.32 19.84 L13.78 18.66 Q13.7 18.5 13.71 18.32 Z M3.99 14.58 Q4 14.4 4.18 14.39 L9.02 14.01 Q9.2 14 9.33 14.13 L9.87 14.67 Q10 14.8 9.99 14.98 L9.61 19.42 Q9.6 19.6 9.42 19.61 L4.58 19.99 Q4.4 20 4.34 19.83 L3.76 18.27 Q3.7 18.1 3.71 17.92 Z M11.67 9.73 Q11.8 9.6 11.93 9.73 L13.87 11.67 Q14 11.8 13.87 11.93 L11.93 13.87 Q11.8 14 11.67 13.87 L9.73 11.93 Q9.6 11.8 9.73 11.67 Z M14.01 4.58 Q14 4.4 14.18 4.39 L19.02 4.01 Q19.2 4 19.33 4.13 L19.87 4.67 Q20 4.8 19.99 4.98 L19.61 9.42 Q19.6 9.6 19.42 9.61 L14.58 9.99 Q14.4 10 14.39 9.82 Z") }
    val AppsExcluded by lazy { glyph("PDFAppsExcluded", "M3.78 3.19 Q3.6 3.2 3.5 3.35 L3 4.15 Q2.9 4.3 2.9 4.48 L2.9 10.62 Q2.9 10.8 2.82 10.96 L2.28 12.04 Q2.2 12.2 2.36 12.28 L3.44 12.82 Q3.6 12.9 3.5 13.05 L3 13.85 Q2.9 14 2.9 14.18 L2.9 20.22 Q2.9 20.4 3.04 20.51 L4.56 21.69 Q4.7 21.8 4.88 21.8 L9.82 21.8 Q10 21.8 10.13 21.68 L12.07 19.82 Q12.2 19.7 12.33 19.83 L14.17 21.67 Q14.3 21.8 14.48 21.79 L20.22 21.51 Q20.4 21.5 20.49 21.34 L21.71 19.16 Q21.8 19 21.8 18.82 L21.8 14.88 Q21.8 14.7 21.68 14.56 L19.82 12.34 Q19.7 12.2 19.82 12.06 L21.68 9.84 Q21.8 9.7 21.8 9.52 L21.8 5.58 Q21.8 5.4 21.73 5.23 L21.17 3.77 Q21.1 3.6 20.95 3.5 L20.15 3 Q20 2.9 19.82 2.9 L14.18 2.9 Q14 2.9 13.85 3 L13.05 3.5 Q12.9 3.6 12.79 3.46 L11.91 2.34 Q11.8 2.2 11.65 2.3 L10.95 2.8 Q10.8 2.9 10.62 2.91 Z M14.29 14.88 Q14.3 14.7 14.48 14.69 L19.12 14.31 Q19.3 14.3 19.43 14.43 L19.87 14.87 Q20 15 20 15.18 L20 19.12 Q20 19.3 19.87 19.43 L19.43 19.87 Q19.3 20 19.12 20 L14.88 20 Q14.7 20 14.62 19.84 L14.08 18.76 Q14 18.6 14.01 18.42 Z M4.68 14.88 Q4.7 14.7 4.88 14.69 L9.52 14.31 Q9.7 14.3 9.83 14.43 L10.27 14.87 Q10.4 15 10.4 15.18 L10.4 19.12 Q10.4 19.3 10.27 19.43 L9.83 19.87 Q9.7 20 9.52 20 L5.18 20 Q5 20 4.9 19.85 L4.4 19.15 Q4.3 19 4.32 18.82 Z M12.07 10.13 Q12.2 10 12.32 10.13 L14.18 12.07 Q14.3 12.2 14.18 12.34 L12.32 14.56 Q12.2 14.7 12.08 14.56 L10.12 12.34 Q10 12.2 10.13 12.07 Z M9.87 6.62 Q10 6.5 10.02 6.68 L10.38 9.52 Q10.4 9.7 10.27 9.83 L9.83 10.27 Q9.7 10.4 9.52 10.38 L6.28 10.02 Q6.1 10 6.23 9.88 Z M14.31 5.18 Q14.3 5 14.48 4.99 L19.12 4.71 Q19.3 4.7 19.43 4.83 L19.87 5.27 Q20 5.4 20 5.58 L20 9.52 Q20 9.7 19.87 9.83 L19.43 10.27 Q19.3 10.4 19.12 10.4 L14.88 10.4 Q14.7 10.4 14.69 10.22 Z M4.43 8.03 Q4.3 7.9 4.34 7.72 L4.96 4.88 Q5 4.7 5.18 4.71 L8.42 4.99 Q8.6 5 8.47 5.13 L5.13 8.47 Q5 8.6 4.87 8.47 Z M11.89 4.46 Q11.8 4.3 11.91 4.22 L12.09 4.08 Q12.2 4 12.27 4.17 L12.43 4.53 Q12.5 4.7 12.42 4.78 L12.28 4.92 Q12.2 5 12.11 4.84 Z") }
    val Notifications by lazy { glyph("PDFNotifications", "M8.95 20.23 Q8.85 20.33 8.85 20.51 L8.85 21.26 Q8.85 21.44 8.95 21.54 L9.12 21.71 Q9.22 21.81 9.4 21.81 L14.23 21.81 Q14.41 21.81 14.51 21.71 L14.68 21.54 Q14.78 21.44 14.78 21.26 L14.78 20.51 Q14.78 20.33 14.68 20.23 L14.51 20.06 Q14.41 19.96 14.23 19.96 L9.4 19.96 Q9.22 19.96 9.12 20.06 Z M6.41 4.31 Q6.26 4.41 6.15 4.55 L5.26 5.75 Q5.15 5.89 5.08 6.06 L4.48 7.57 Q4.41 7.74 4.41 7.92 L4.41 14.23 Q4.41 14.41 4.29 14.55 L2.31 16.86 Q2.19 17 2.19 17.18 L2.19 17.93 Q2.19 18.11 2.29 18.21 L2.46 18.38 Q2.56 18.48 2.74 18.48 L20.89 18.48 Q21.07 18.48 21.2 18.35 L21.68 17.87 Q21.81 17.74 21.7 17.6 L19.33 14.55 Q19.22 14.41 19.32 14.31 L19.49 14.14 Q19.59 14.04 19.58 13.86 L19.23 7.92 Q19.22 7.74 19.15 7.57 L18.55 6.06 Q18.48 5.89 18.36 5.75 L16.75 3.81 Q16.63 3.67 16.46 3.61 L15.69 3.36 Q15.52 3.3 15.39 3.17 L14.91 2.69 Q14.78 2.56 14.6 2.56 L13.85 2.56 Q13.67 2.56 13.57 2.46 L13.4 2.29 Q13.3 2.19 13.12 2.19 L10.51 2.19 Q10.33 2.19 10.23 2.29 L10.06 2.46 Q9.96 2.56 9.78 2.56 L9.03 2.56 Q8.85 2.56 8.7 2.66 Z M8.73 4.92 Q8.85 4.78 9.02 4.71 L10.53 4.11 Q10.7 4.04 10.88 4.04 L13.12 4.04 Q13.3 4.04 13.46 4.12 L14.62 4.7 Q14.78 4.78 14.91 4.91 L16.87 6.87 Q17 7 17.08 7.16 L17.29 7.58 Q17.37 7.74 17.37 7.92 L17.37 9.41 Q17.37 9.59 17.47 9.69 L17.64 9.86 Q17.74 9.96 17.74 10.14 L17.74 15.71 Q17.74 15.89 17.84 15.99 L18.01 16.16 Q18.11 16.26 18.01 16.36 L17.84 16.53 Q17.74 16.63 17.56 16.63 L6.07 16.63 Q5.89 16.63 5.79 16.53 L5.62 16.36 Q5.52 16.26 5.62 16.11 L6.16 15.3 Q6.26 15.15 6.26 14.97 L6.26 7.92 Q6.26 7.74 6.38 7.6 Z") }
    val Download by lazy { glyph("PDFDownload", "M3.09 20.13 Q2.98 20.24 2.98 20.42 L2.98 21.23 Q2.98 21.41 3.09 21.52 L3.26 21.69 Q3.37 21.8 3.55 21.8 L20.45 21.8 Q20.63 21.8 20.74 21.69 L20.91 21.52 Q21.02 21.41 21.02 21.23 L21.02 20.42 Q21.02 20.24 20.91 20.13 L20.74 19.95 Q20.63 19.84 20.45 19.84 L3.55 19.84 Q3.37 19.84 3.26 19.95 Z M11.79 2.2 Q11.61 2.2 11.5 2.31 L11.33 2.48 Q11.22 2.59 11.22 2.77 L11.22 11.43 Q11.22 11.61 11.06 11.69 L10.59 11.92 Q10.43 12 10.3 11.87 L7.82 9.38 Q7.69 9.25 7.51 9.25 L7.08 9.25 Q6.9 9.25 6.77 9.38 L6.25 9.91 Q6.12 10.04 6.24 10.17 L11.49 15.79 Q11.61 15.92 11.79 15.92 L12.21 15.92 Q12.39 15.92 12.52 15.79 L17.75 10.56 Q17.88 10.43 17.88 10.32 L17.88 10.15 Q17.88 10.04 17.75 9.91 L17.23 9.38 Q17.1 9.25 16.92 9.25 L16.49 9.25 Q16.31 9.25 16.18 9.38 L13.7 11.87 Q13.57 12 13.41 11.92 L12.94 11.69 Q12.78 11.61 12.86 11.45 L13.1 10.98 Q13.18 10.82 13.18 10.64 L13.18 9.83 Q13.18 9.65 13.07 9.54 L12.89 9.36 Q12.78 9.25 12.89 9.14 L13.07 8.97 Q13.18 8.86 13.18 8.68 L13.18 3.55 Q13.18 3.37 13.08 3.22 L12.49 2.35 Q12.39 2.2 12.21 2.2 Z") }
    val Filter by lazy { glyph("PDFFilter", "M3.11 3.3 Q2.93 3.3 2.83 3.45 L2.29 4.26 Q2.19 4.41 2.3 4.56 L9.11 13.89 Q9.22 14.04 9.22 14.22 L9.22 17.93 Q9.22 18.11 9.38 18.2 L13.51 20.61 Q13.67 20.7 13.85 20.7 L14.97 20.7 Q15.15 20.7 15.21 20.53 L15.46 19.76 Q15.52 19.59 15.52 19.41 L15.52 13.48 Q15.52 13.3 15.63 13.16 L21.7 5.29 Q21.81 5.15 21.81 4.97 L21.81 3.85 Q21.81 3.67 21.71 3.57 L21.54 3.4 Q21.44 3.3 21.26 3.3 Z M5.79 5.25 Q5.89 5.15 6.07 5.15 L18.3 5.15 Q18.48 5.15 18.58 5.25 L18.75 5.42 Q18.85 5.52 18.74 5.66 L13.78 12.42 Q13.67 12.56 13.67 12.74 L13.67 17.56 Q13.67 17.74 13.57 17.84 L13.4 18.01 Q13.3 18.11 13.14 18.03 L11.23 17.08 Q11.07 17 11.07 16.82 L11.07 13.85 Q11.07 13.67 11.01 13.5 L10.76 12.73 Q10.7 12.56 10.59 12.42 L5.63 5.66 Q5.52 5.52 5.62 5.42 Z") }
}
'''
write(ui+"icons/ObhodusPdfIcons.kt",icons)
keys=["retry","details","error_help","connection","parameters","server_one","server_list","working","version","rule_hint","reconnect","close"]
names=["multiplatform_app.sharedui.generated.resources.obhodus_pdf_"+k for k in keys]
# Localized strings: dynamic server/version/error information must not be hard-coded.
en=["Retry","Details","Check your internet connection and try again.","Connection","Parameters","Only server","Servers","working","Version","Domain, IP address or subnet, for example 10.0.0.0/8","Changing mode reconnects the VPN.","Close"]
ru=["Повторить","Подробности","Проверьте интернет и попробуйте ещё раз.","Подключение","Параметры","Единственный сервер","Серверы","работает","Версия","Домен, IP-адрес или подсеть, например 10.0.0.0/8","Выбор переподключит VPN","Закрыть"]
zh=["重试","详情","请检查网络连接并重试。","连接","参数","唯一服务器","服务器","运行中","版本","域名、IP 地址或子网，例如 10.0.0.0/8","切换模式将重新连接 VPN。","关闭"]
fa=["تلاش دوباره","جزئیات","اتصال اینترنت را بررسی کنید و دوباره تلاش کنید.","اتصال","پارامترها","تنها سرور","سرورها","فعال","نسخه","دامنه، نشانی IP یا زیرشبکه، مانند 10.0.0.0/8","تغییر حالت VPN را دوباره وصل می‌کند.","بستن"]
for q,vals in [("values",en),("values-ru",ru),("values-zh",zh),("values-fa",fa)]:
    p=cr+q+"/strings.xml";s=read(p)
    for k,v in zip(keys,vals): s=one(s,"</resources>",'    <string name="obhodus_pdf_'+k+'">'+v+'</string>\n</resources>')
    if q=="values-ru":
        for k,v in {"settings_routing":"Маршруты","obhodus_failed":"Не получилось","routing_rules_add_direct":"+ Напрямую","routing_rules_add_tunnel":"+ Через VPN"}.items():
            pat=r'(<string name="'+k+r'">)[^<]*(</string>)'
            s,n=re.subn(pat,lambda m:m[1]+v+m[2],s)
            assert n==1,k
    ET.fromstring(s);write(p,s)
# Main layout: Android reference screens, retaining the already tested non-Android fallback.
p=ui+"features/home/HomeScreenContent.kt";s=read(p)
s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons","androidx.compose.foundation.BorderStroke"])
a,b,old=function(s,"FlowHome")
legacy=one(old,"private fun FlowHome(","private fun LegacyFlowHome(")
prefix=old[:old.index("    Scaffold(")]
prefix=one(prefix,"    var motionRevision by remember { mutableStateOf(0) }","""    var motionRevision by remember { mutableStateOf(0) }
    var details by remember(phase) { mutableStateOf(false) }
    val displayLabel = if (!empty && !choose && !blocked && phase == ObhodusPhase.Failed)
        stringResource(Res.string.obhodus_pdf_retry) else label
    val errorText = chrome.notice ?: chrome.statusMeta()
    val failed = !empty && phase == ObhodusPhase.Failed""")
action_start=old.index("                    val onPrimaryAction: () -> Unit")
action_end=old.index("                    val artworkModifier",action_start)
action="\n".join(line[16:] if line.startswith(" "*16) else line for line in old[action_start:action_end].splitlines())
body=prefix+action+'''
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
            Row(Modifier.pkTopBarsPadding().fillMaxWidth().padding(horizontal = 20.dp).heightIn(min = 60.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Text("Обходус", Modifier.weight(1f).clickable(onClick = callbacks.onBrandTap),
                    color = MaterialTheme.colorScheme.onSurface,
                    style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold))
                IconButton(onClick = callbacks.onSettingsClick, modifier = Modifier.size(48.dp)) {
                    Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint = MaterialTheme.colorScheme.onSurface)
                }
            }
        },
        bottomBar = {
            Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                FlowPowerButton(displayLabel, busy, connected, !blocked, onClick = onPrimaryAction)
                if (failed) {
                    TextButton(onClick = { details = true }, modifier = Modifier.heightIn(min = 48.dp)) {
                        Text(stringResource(Res.string.obhodus_pdf_details),
                            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
                    }
                }
                chrome.secondaryAction?.let { secondary ->
                    TextButton(onClick = callbacks.onSecondaryActionClick, enabled = secondary.kind != PkActionKind.Blocked) {
                        Text(secondary.label.replaceFirstChar { it.titlecase() })
                    }
                }
            }
        }
    ) { padding ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
            val artSize = (maxWidth * .52f).coerceIn(132.dp, 228.dp)
            val top = (maxHeight * .14f).coerceIn(12.dp, 88.dp)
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
                Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.headlineMedium.copy(fontWeight = FontWeight.ExtraBold),
                    color = MaterialTheme.colorScheme.onSurface)
                if (connected) {
                    Spacer(Modifier.height(6.dp))
                    PdfConnectionTimer(chrome.statusValue)
                }
                if (failed) {
                    if (errorText.isNotBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Text("●  " + errorText, Modifier.clip(RoundedCornerShape(28.dp))
                            .background(MaterialTheme.colorScheme.errorContainer)
                            .padding(horizontal = 14.dp, vertical = 8.dp),
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold))
                    }
                    Spacer(Modifier.height(14.dp))
                    Text(stringResource(Res.string.obhodus_pdf_error_help), textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                } else HomeNotice(chrome, callbacks, below = true)
                if (blocked) Text(chrome.statusMeta(), textAlign = TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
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
    val content: @Composable () -> Unit = {
        if (busy && LocalFlowHomeVisible.current) {
            CircularProgressIndicator(modifier = Modifier.size(16.dp), color = scheme.onSurface, strokeWidth = 2.dp)
            Spacer(Modifier.size(10.dp))
        }
        Text(label.replaceFirstChar { it.titlecase() }, textAlign = TextAlign.Center,
            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
    }
    if (busy) {
        androidx.compose.material3.OutlinedButton(onClick = onClick, enabled = enabled,
            modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
            shape = RoundedCornerShape(32.dp), border = BorderStroke(2.dp, scheme.onSurface),
            colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(contentColor = scheme.onSurface)) { content() }
    } else {
        androidx.compose.material3.Button(onClick = onClick, enabled = enabled,
            modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
            shape = RoundedCornerShape(32.dp),
            colors = androidx.compose.material3.ButtonDefaults.buttonColors(
                containerColor = if (active) scheme.inverseSurface else ObhodusLime,
                contentColor = if (active) scheme.inverseOnSurface else ObhodusInk)) { content() }
    }
}
'''
s=update_fn(s,"FlowPowerButton",power)
s+='''
@Composable
private fun PdfConnectionTimer(value: @Composable () -> String) {
    Text(value(), color = MaterialTheme.colorScheme.onSurfaceVariant,
        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium))
}
'''
write(p,s)
# Settings open only from the upper icon; the previous hidden pull target and
# floating duplicate header are removed. Opaque page eliminates persistent blur.
p=android+"activities/AndroidMainScreen.kt";s=read(p)
s=imports(s,names+["org.olcbox.app.ui.icons.ObhodusPdfIcons","androidx.compose.foundation.border"])
s=one(s,"val glassBackdrop = android.os.Build.VERSION.SDK_INT >= 31 && currentScreen is AppScreen.Home","val glassBackdrop = false")
s=one(s,"if (!opening && !canCloseSettings) return@awaitEachGesture","if (opening || !canCloseSettings) return@awaitEachGesture")
s=one(s,"translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)","translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)") if s.count("translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)")==1 else s.replace("translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)","translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)",1)
start=s.index("    // One title above the moving screens: no duplicate text or background.")
end=s.index("\n    }\n    }",start)
# First closing brace is the former title condition; retain surrounding root/function.
s=s[:start]+s[end+len("\n    }"):]
# Collapsed server entry. Existing import/select/delete controls retained in its expanded panel.
s=one(s,"    var importing by remember { mutableStateOf(false) }","    var importing by remember { mutableStateOf(false) }\n    var expanded by remember { mutableStateOf(false) }")
anchor="""    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp))
            .background(scheme.secondaryContainer.copy(alpha = 0.90f)).padding(horizontal = 16.dp, vertical = 14.dp),"""
s=one(s,anchor,'''    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()
    if (selected != null) {
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
            .background(scheme.surfaceContainerLow).border(1.dp, scheme.outlineVariant, RoundedCornerShape(20.dp))
            .clickable(role = Role.Button) { expanded = !expanded }.padding(16.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Icon(ObhodusPdfIcons.Server, null, tint = scheme.onSurface, modifier = Modifier.size(24.dp))
            Spacer(Modifier.size(16.dp))
            Column(Modifier.weight(1f)) {
                Text(locationDisplayParts(selected).second.ifBlank { selected.fullName },
                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold), color = scheme.onSurface)
                val count = if (locations.size == 1) stringResource(Res.string.obhodus_pdf_server_one)
                    else stringResource(Res.string.obhodus_pdf_server_list) + " · " + locations.size
                Text(count + if (state.isVpnConnected && selected.storageId == selectedId) " · " + stringResource(Res.string.obhodus_pdf_working) else "",
                    style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
            }
            Icon(ObhodusPdfIcons.Chevron, null, tint = scheme.onSurfaceVariant)
        }
    }
    if (expanded || locations.isEmpty()) Column(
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
            org.olcbox.app.ui.components.FlowSettingsDetailHeader(stringResource(Res.string.settings_title), onBack)
            Spacer(Modifier.height(12.dp))
            Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 4.dp, bottom = 6.dp))
            serverContent()
            Spacer(Modifier.height(16.dp))
            Text(stringResource(Res.string.obhodus_pdf_parameters), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 4.dp, bottom = 6.dp))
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
            .padding(start = 20.dp, end = 20.dp, bottom = 16.dp), verticalArrangement = Arrangement.SpaceBetween) {
            Column(Modifier.fillMaxWidth()) {""")
new=one(new,"        }\n        return","        }\n        }\n        }\n        return")
conn=conn[:pos]+new+conn[pos:];s=s[:a]+conn+s[b:]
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
        Icon(ObhodusPdfIcons.Chevron, null, tint = scheme.onSurfaceVariant.copy(alpha = alpha), modifier = Modifier.size(20.dp))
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
        Icon(FlowSymbols.Check, null, modifier = Modifier.size(20.dp), tint = MaterialTheme.colorScheme.onSurface)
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
card=card.replace("OutlinedButton(\n                    onClick = { add(toTunnel =", "Button(\n                    shape = RoundedCornerShape(28.dp),\n                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary, disabledContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .65f)),\n                    onClick = { add(toTunnel =")
# V32 may already have converted these to TextButton. Match either, without changing handler.
card=card.replace("TextButton(\n                    onClick = { add(toTunnel =", "Button(\n                    shape = RoundedCornerShape(28.dp),\n                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary, disabledContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .65f)),\n                    onClick = { add(toTunnel =")
assert card.count("colors = ButtonDefaults.buttonColors(")==2, "PDF exception pill anchors"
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
# Guard scope, exact XML, no duplicate imports, no changes to identity or engine.
allowed={ui+"theme/ObhodusColors.kt",ui+"features/home/ObhodusArtwork.kt",ui+"features/home/HomeScreenContent.kt",ui+"icons/ObhodusPdfIcons.kt",android+"activities/AndroidMainScreen.kt",android+"activities/AndroidAppSettingsSheets.kt",ui+"components/RoutingSettingsScreen.kt",*[cr+q+"/strings.xml" for q in ["values","values-ru","values-zh","values-fa"]]}
assert changed == allowed, (changed-allowed,allowed-changed)
for p in changed:
    s=read(p)
    if p.endswith(".kt"):
        im=re.findall(r"(?m)^import (.*)$",s)
        assert len(im)==len(set(im)),p
    if p.endswith(".xml"): ET.fromstring(s)
home=read(ui+"features/home/HomeScreenContent.kt")
assert "Icon(ObhodusPdfIcons.Settings" in home and "bottomBar = {" in home
assert "ObhodusArtwork(phase = phase, session = motionSession" in home and "callbacks.onActionClick()" in home
assert "lastMotion = motionSession.begin(lastMotion)" in home and "motionSession.cancel()" in home
main=read(android+"activities/AndroidMainScreen.kt")
assert "val glassBackdrop = false" in main and "if (opening || !canCloseSettings)" in main
assert "locationViewModel.deleteLocation" in main and "viewModel.onPasteFromClipboard(" in main
settings=read(android+"activities/AndroidAppSettingsSheets.kt")
assert "onSplitTunnelingClick" in settings and "onRoutingClick" in settings and "onModeSelected(mode)" in settings
print("OBHODUS_PDF_DESIGN PASS",len(changed),"UI files; no launcher, tile, transport or native changes")
for p in sorted(changed): print(p,hashlib.sha256((root/p).read_bytes()).hexdigest())
