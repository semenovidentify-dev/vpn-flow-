"""Build the offline before/after gallery using unmodified Chromium captures."""
from base64 import b64encode
from pathlib import Path

SCENES = [('access','Пользователи'),('create','Новый доступ'),('unverified','Удаление'),('home','Обзор'),('traffic','Статистика'),('system','Система'),('awg','AmneziaWG')]
WIDTHS = (320,390,430,1440)
STYLE = """
*{box-sizing:border-box}
body{margin:0;color:#171c18;background:#f4f5f2;font:15px/1.48 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}
main{width:min(1360px,100%);margin:auto;padding:32px 32px 54px}
header{display:flex;align-items:center;justify-content:space-between;gap:12px}
h1,h2,p{margin:0}h1{font-size:clamp(23px,3vw,34px);line-height:1.15;letter-spacing:-.05em}
.version{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px;font-weight:650}
.version span{border-radius:24px;padding:7px 12px;background:#d7ff3e}
.sub{margin:10px 0 23px;color:#545c54}
nav,.chooser,.options{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
nav{border-bottom:1px solid #d6dbd5;padding-bottom:15px}
label{cursor:pointer;display:inline-flex;align-items:center;padding:0 15px;min-height:42px;border-radius:26px;font-size:14px;font-weight:550;user-select:none;transition:background .12s}
label:hover{background:#e5e9e2}
input{position:absolute;width:1px;height:1px;opacity:0}
.options{justify-content:space-between;margin:16px 0}
.chooser{background:#e6e9e4;border-radius:24px;padding:3px;gap:0}
.chooser label{font-size:13px;min-height:38px;padding:0 14px}
article{display:none;margin:20px auto 0}
figure{margin:0;min-width:0;max-width:100%;width:var(--width)}
figcaption{display:flex;align-items:center;gap:9px;font-weight:650;font-size:14px;margin:0 0 10px 3px}
figcaption:before{content:"";height:9px;width:9px;border-radius:50%;background:#a5ada3}
.after figcaption:before{background:#8cba12}
img{display:block;width:100%;height:auto;border-radius:19px;border:1px solid #d3d9d2;box-shadow:0 10px 27px #24301908}
.shots{display:flex;justify-content:center;align-items:flex-start;gap:24px}
.desc{max-width:824px;margin:4px auto 22px;text-align:center;line-height:1.56;color:#424a42;font-size:15px}
#monly:checked~.gallery .before,#mold:checked~.gallery .after{display:none}
#s-unverified:checked~.options .sizes{display:none}
#s-unverified:checked~.options{justify-content:flex-end}
#s-unverified:checked~.gallery .unverified{display:block}
footer{padding-top:24px;text-align:center;color:#5a625a;font-size:13px}
@media(min-width:1000px){article.w1440 .shots{gap:16px}}
@media(max-width:980px){.unverified .shots,.w1440 .shots{flex-wrap:wrap}}
@media(max-width:740px){main{padding:21px 14px 36px}header{align-items:flex-start}.version{font-size:12px}.version span{white-space:nowrap}nav{gap:2px;flex-wrap:nowrap;overflow-x:auto;margin:0 -14px;padding:0 14px 10px;scrollbar-width:thin}label{min-height:42px;white-space:nowrap;padding:0 12px}.chooser label{padding:0 12px}.options{gap:10px}.shots{flex-wrap:wrap;gap:22px}figure.after{order:-1}.desc{text-align:left;font-size:14px;margin-bottom:16px}.sub{font-size:14px;margin-bottom:14px}img{border-radius:14px}}
@media(max-width:355px){.chooser label{padding:0 10px}.sub{font-size:13px}}
"""

def build(folder):
    css=[STYLE];selectors=[];articles=[]
    def group(group,items,default,active):
        labels=[]
        for key,text in items:
            item=group+key
            selectors.append(f'<input type="radio" name="{group}" id="{item}" '+('checked' if key==default else '')+'>')
            labels.append(f'<label for="{item}">{text}</label>')
            css.append(f'#{item}:checked~* label[for="{item}"]{{{active}}}#{item}:focus-visible~* label[for="{item}"]{{outline:2px solid #527306;outline-offset:1px}}')
        return ''.join(labels)
    tabs=group('s-',SCENES,'access','background:#18201a;color:white')
    sizes=group('w',[(str(w),str(w)) for w in WIDTHS],'390','background:#fff')
    modes=group('m',[('old','До'),('both','Сравнить'),('only','После')],'both','background:#fff')
    def fig(which,scene,width,title,alt):
        source=folder/f'{which}-{scene}-{width}.png'
        raw=source.read_bytes()
        assert raw[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(raw[16:20],'big')==width
        h=int.from_bytes(raw[20:24],'big')
        data=b64encode(raw).decode('ascii')
        return f'<figure class="{which}" style="--width:{width}px"><figcaption>{title}</figcaption><img width="{width}" height="{h}" loading="lazy" alt="{alt} · {title}" src="data:image/png;base64,{data}"></figure>'
    for scene,alt in SCENES:
        if scene=='unverified':
            imgs=fig('before',scene,390,'1.3.32 · После запроса',alt)+fig('after','confirm',390,'1.3.33 · Подтверждение',alt)+fig('after',scene,390,'1.3.33 · После запроса',alt)
            desc='Контур.Толк не подтвердил отзыв. В 1.3.32 Анна исчезла из списка. В 1.3.33 видно, какие доступы уже отозваны и где нужна повторная проверка.'
            articles.append(f'<article class="unverified"><p class="desc">{desc}</p><div class="shots">{imgs}</div></article>')
            continue
        for w in WIDTHS:
            css.append(f'#s-{scene}:checked~#w{w}:checked~.gallery .{scene}.w{w}{{display:block}}')
            imgs=fig('before',scene,w,'До · 1.3.32',alt)+fig('after',scene,w,'После · 1.3.33',alt)
            articles.append(f'<article class="{scene} w{w}"><div class="shots">{imgs}</div></article>')
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Обходус Manager · 1.3.33</title><style>{''.join(css)}</style></head>
<body><main><header><h1>Обходус Manager</h1><div class="version"><span>1.3.33</span></div></header>
<p class="sub">Скриншоты из Chromium на тестовых данных. Выберите раздел и ширину экрана в пикселях.</p>
{''.join(selectors)}<nav aria-label="Раздел">{tabs}</nav>
<div class="options"><div class="chooser sizes" role="group" aria-label="Ширина">{sizes}</div><div class="chooser" role="group" aria-label="Версия">{modes}</div></div>
<div class="gallery">{''.join(articles)}</div><footer>Предпросмотр работает офлайн. Доступ к серверу не требуется.</footer></main></body></html>"""

if __name__=='__main__':
    folder=Path('browser-evidence')
    (folder/'Obhodus-Manager-1.3.33-Preview.html').write_text(build(folder),encoding='utf-8')
