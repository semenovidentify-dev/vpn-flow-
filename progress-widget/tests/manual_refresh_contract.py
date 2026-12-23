from pathlib import Path
import xml.etree.ElementTree as ET
base=Path("progress-widget/app/src/main")
ns="{http://schemas.android.com/apk/res/android}"
assert ET.parse(base/"res/xml/widget_info.xml").getroot().get(ns+"updatePeriodMillis")=="0"
java=base/"java/com/dayprogress/widget"
w=(java/"ProgressWidget.java").read_text()
assert "onUpdate(Context c,AppWidgetManager m,int[] ids){render(c);}" in w
assert "onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,android.os.Bundle options){render(c);}" in w
assert "requestRefresh(this)" not in (java/"OpenTrackerActivity.java").read_text()
for name in ("widgetRoot","dayCount","moneyCount"):
    assert f"setOnClickPendingIntent(R.id.{name},open)" in w
assert "setOnClickPendingIntent(R.id.avatar,configured?refresh:open)" in w
assert w.count("PendingIntent.getBroadcast(")==1
assert w.count("requestRefresh(")==1 # only definition, no automatic retry
m=(java/"MainActivity.java").read_text()
assert m.count("ProgressWidget.requestRefresh(this)")==2 # explicit Connect and manual Refresh
assert "if(!base.isEmpty()){startActivity(ProgressWidget.trackerIntent(this));}" in m
for file in ("progress_widget.xml","progress_widget_tall.xml"):
    root=ET.parse(base/"res/layout"/file).getroot()
    assert len([e for e in root.iter() if e.get(ns+"id")=="@+id/avatar"])==1
    assert not any(e.get(ns+"id")=="@+id/refreshButton" for e in root.iter())
print("Manual refresh contract PASS: no periodic update, no open/resize refresh, avatar tile is only explicit refresh target")
