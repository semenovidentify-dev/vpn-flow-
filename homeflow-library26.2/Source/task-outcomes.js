// CI36 contracts: alarms.go:65-81 and mac_v12.go:192-197.
// Local replies acknowledge only a single explicit, matching, persisted operation.
const vl262Minutes=Object.freeze({'одну':1,'одна':1,'один':1,'две':2,'два':2,'три':3,'четыре':4,'пять':5,'шесть':6,'семь':7,'восемь':8,'девять':9,'десять':10,'одиннадцать':11,'двенадцать':12,'тринадцать':13,'четырнадцать':14,'пятнадцать':15,'шестнадцать':16,'семнадцать':17,'восемнадцать':18,'девятнадцать':19,'двадцать':20,'тридцать':30,'сорок':40,'сорок пять':45,'шестьдесят':60});
function vl262TimerMinutes(q){
 const m=q.match(/^(?:поставь|запусти|включи|установи) таймер на ([\p{L}\d ]+) минут(?:у|ы)?$/u);
 if(!m)return null;
 const n=/^[1-9]\d{0,4}$/.test(m[1])?Number(m[1]):Object.hasOwn(vl262Minutes,m[1])?vl262Minutes[m[1]]:0;
 return n>=1&&n<=10080?n:null;
}
function vl262Outcome(name,args,result,q,spoken){
 if(result?.ok!==true||!q||vlCompound(q)||/[;\n?]/u.test(String(spoken)))return null;
 if(name==='alarm'){
  const n=vl262TimerMinutes(q),a=result.alarm;
  if(n===null||args?.action!=='timer'||String(args.minutes)!==String(n)||String(args.scenario??'').trim()||String(args.label??'').trim()||!a||a.status!=='scheduled'||a.label!=='Таймер'||a.scenario||typeof a.id!=='string'||!/^[a-f0-9]{24}$/.test(a.id)||typeof a.at!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(a.at))return null;
  const remaining=Date.parse(a.at)-Date.now();
  return Number.isFinite(remaining)&&remaining>0&&Math.abs(remaining-n*60000)<=15000?'timer_started':null;
 }
 if(name==='apple_note'){
  // Only short plain dictated text with explicit note intent; richer/punctuated notes
  // keep cloud confirmation because normalization must not hide a changed body.
  const m=String(spoken).trim().match(/^(?:(?:соня|сонь|сонечка)[, ]+)?(?:создай|сохрани|запиши) заметку с текстом ([\p{L}\p{N} ]{1,150})[.!]?$/iu);
  if(!m||typeof args?.text!=='string'||typeof args.title!=='string'||!args.title.trim()||result.status!=='created'||result.title!==args.title.trim())return null;
  return m[1].trim()===args.text.trim()?'note_saved':null;
 }
 return null;
}
