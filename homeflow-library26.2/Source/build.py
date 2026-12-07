from pathlib import Path
from hashlib import sha256
h=Path(__file__).resolve().parent
raw=(h/'library261.html').read_bytes()
assert sha256(raw).hexdigest()=='803214a693dd3f84eda08b102a7690ebe3d826223a0d188a1fdacb60c68f3173'
before,rest=raw.decode().split('<script>');s,after=rest.split('</script>')
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a));s=s.replace(a,b)
rep('function vl26Outcome(name,args,result,q){',(h/'task-outcomes.js').read_text()+'\nfunction vl26Outcome(name,args,result,q){')
rep("if(vlAutomaticEvent(main.split(':')[0])&&vlSuitable(c))tags.add(main);", """if(vlAutomaticEvent(main.split(':')[0])&&vlSuitable(c))tags.add(main);
 if(main==='timer_started'&&['Таймер запустила.','Время пошло.','Хорошо, я засекла.'].includes(c.text))tags.add(main);
 if(main==='note_saved'&&['Сохранила заметку.','Всё записала.','Твоя заметка готова.'].includes(c.text))tags.add(main);""")
rep("'browser','open_app','window_app'].includes(fc.name)&&!cachedTurn)","'browser','open_app','window_app','alarm','apple_note'].includes(fc.name)&&!cachedTurn)")
rep('return vl26Outcome(name,args,result,q)||vlOtherOutcome(name,args,result,q);','return vl262Outcome(name,args,result,q,spoken)||vl26Outcome(name,args,result,q)||vlOtherOutcome(name,args,result,q);')
rep('(?:открой|включ|выключ|заж|погас|запуст|останов|постав|переключ','(?:создай|сохрани|запиши|установи|открой|включ|выключ|заж|погас|запуст|останов|постав|переключ')
rep('(?:открой|запусти|сверни|закрой|включи|выключи|поставь|найди','(?:создай|установи|открой|запусти|сверни|закрой|включи|выключи|поставь|найди')
s=s.replace('Library 26.1','Library 26.2');before=before.replace('Library 26.1','Library 26.2')
ui=(before+'<script>'+s+'</script>'+after).encode();(h/'full.js').write_text(s);(h.parent/'Voice UI.html').write_bytes(ui);(h/'ui.sha256').write_text(sha256(ui).hexdigest()+'\n');print('L26.2',sha256(ui).hexdigest(),len(ui))
