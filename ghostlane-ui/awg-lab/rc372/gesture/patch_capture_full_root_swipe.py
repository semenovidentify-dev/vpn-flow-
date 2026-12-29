#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
old='''# A horizontal drag beginning inside the low primary cannot be stolen by the
# settings gesture. Drag past the view then inspect the same home again.
shell("input","swipe",str(x2-30),str((y1+y2)//2),"10",str((y1+y2)//2),"350")
r=scan("06b-primary-drag-keeps-home");n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
'''
new='''# A deliberate left swipe from the actual CTA opens ROOT settings without
# dispatching the primary tap (which would instead open the Connections route).
shell("input","swipe",str(x2-100),str((y1+y2)//2),str(x1+30),str((y1+y2)//2),"350")
r=scan("06b-primary-drag-opens-settings")
assert "Настройки" in labels(r) and "Панель управления" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("06b-primary-drag-return-unchanged")
n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
# Slow sub-40dp pull crossing drag slop must neither commit nor click.
mid=(x1+x2)//2;cy=(y1+y2)//2
shell("input","swipe",str(mid),str(cy),str(mid-58),str(cy),"500")
r=scan("06b-primary-tiny-keeps-home");n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
# Swipe from the status/glass area beneath the action. This is not the artwork.
status_y=y2+int(35*2.625)
shell("input","swipe",str(x2-100),str(status_y),str(x1+30),str(status_y),"350")
r=scan("06b-bottom-glass-opens-settings")
assert "Настройки" in labels(r) and "Панель управления" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("06b-bottom-glass-return-unchanged")
n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
'''
assert s.count(old)==1
s=s.replace(old,new)
s=s.replace('print("AWG_PRIMARY_DRAG_NOT_STOLEN_PASS")','print("RC2_CTA_AND_BOTTOM_SWIPE_ROOT_SETTINGS_NO_TAP_PASS")')
s=s.replace('AWG371_ACTUAL_PRIMARY_DRAG_GUARD_BOTH_DIRECTIONS_AND_VERTICAL_PASS','RC2_ACTUAL_PRIMARY_GESTURE_TAP_REVERSE_VERTICAL_GUARD_PASS')
compile(s,'capture37rc2.py','exec');p.write_text(s)
