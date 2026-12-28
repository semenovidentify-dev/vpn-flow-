"""UI route coverage on a fresh isolated AVD. Test data only."""
import os,sys,time,importlib.util
from pathlib import Path
src=Path('ghostlane-ui/youtube-local-lab/ui-capture/installed_screenshots_367.py')
import types
ui=types.ModuleType('screens')
version=sys.argv[1]
pkg='vpnflowpixel357yt' if version=='35.7.0' else 'vpnflowpixel3571yt'
exec(compile(src.read_text().replace('vpnflowpixel367',pkg).replace('35.6.367',version).replace('Обновить YouTube без рекламы','Восстановить YouTube'),str(src),'exec'),ui.__dict__)
P=ui.PKG
def shell(*args):return ui.adb('shell',*args).stdout.decode(errors='replace').strip()
def wait_launcher():
    # Ignore only Pixel Launcher's boot dialog. An application ANR is fatal.
    ns=ui.nodes()
    if any(n.get("package")=="android" and "Pixel Launcher" in n.get("text","") for n in ns):
        close=next(n for n in ns if n.get("package")=="android" and n.get("text")=="Close app")
        x,y=ui.center(close)
        shell("input","tap",str(x),str(y))
        time.sleep(2)
        print("Dismissed launcher boot dialog")
def shot(name):
    time.sleep(.6)
    ui.screen(name,[])
    labels=[(n.get('text') or n.get('content-desc'),n.get('bounds')) for n in ui.nodes() if n.get('package')==P and (n.get('text') or n.get('content-desc'))]
    print(name,[a[:32] for a,b in labels][:22])
def seek(label):
    for i in range(3):
        if ui.find(label,wait=1) is not None:
            ui.tap(label)
            return
        ui.scroll_down()
    raise AssertionError(label)
def root():
    if ui.find("YouTube без рекламы",wait=1) is None:
        if ui.find("Разблокировать",wait=1) is not None:ui.tap("Настройки")
        else:shell('input','swipe','500','760','500','1840','350')
def main():
    assert shell('getprop','ro.kernel.qemu')=='1' and shell('settings','get','global','airplane_mode_on')=='1'
    for family in ['iptables','ip6tables']:shell(family,'-C','OUTPUT','!','-o','lo','-j','DROP')
    wait_launcher()
    ui.launch()
    wait_launcher()
    for _ in range(2):ui.tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
    assert ui.find('Вставить из буфера обмена',wait=20) is not None
    shot('01-empty')
    ui.send_link(ui.bundle())
    shot('02-confirm')
    ui.tap('Импортировать')
    assert ui.find('Разблокировать',wait=18) is not None
    shot('03-home')
    ui.tap('Настройки')
    shot('04-settings')
    ui.tap('Настроить')
    shot('05-connection')
    for n,key in enumerate(['МТС Линк','Контур.Толк','Автоматически']):
        ui.tap(key)
        shot('06-'+str(n))
    ui.back()
    root()
    ui.scroll_down()
    shot('07-lower')
    for idx,title in enumerate(['Диагностика','Маршруты','Извещения','Выборочный обход']):
        root()
        seek(title)
        shot('08-'+str(idx))
        if title=='Выборочный обход':
            ui.tap('Только выбранные')
            shot('09-split')
            seek('Приложения через Обходус')
            shot('10-apps')
            time.sleep(2)
            shot('11-loaded')
        else:ui.back()
    assert P not in ui.adb('logcat','-b','crash','-d').stdout.decode(errors='replace')
if __name__=='__main__':
    try:main()
    except Exception:
        shot('failure');raise
