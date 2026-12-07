# Run AFTER patch-voice-ui.py on the exact audio-followup base.
# Only confirmed native app launch may use these existing local clips.
from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
def rep(a,b):
    global s
    assert s.count(a)==1, a[:120]
    s=s.replace(a,b)
rep('function vl26Outcome(name,args,result,q){','function vl26Outcome(name,args,result,q,spoken){')
rep('vl26Outcome(name,args,result,q)||vlOtherOutcome','vl26Outcome(name,args,result,q,spoken)||vlOtherOutcome')
rep("if(main==='timer_started'","if(main==='app_opened'&&['Открыла.','Уже на экране.','Можешь посмотреть.','Вот, открыла для тебя.'].includes(c.text))tags.add(main);\n if(main==='timer_started'")
rep("figma:['фигма','figma']\n});","figma:['фигма','figma'],freeform:['freeform','фриформ','фри форм']\n});")
rep("const a=vlNorm(args?.app);\n if(name==='open_app'",r"""const a=vlNorm(args?.app);
 if(name==='open_app'&&result?.ok===true&&result.status==='launched'&&vlNorm(result.requested_app)===a&&!/[?;\n]/u.test(String(spoken))){
  const targets=[a,vlNorm(result.app)];
  if(targets.some(t=>vl26NamedRequest(q,t,['открой','запусти'],false)))return 'app_opened';
 }
 if(name==='open_app'""")
p.write_text(s)
