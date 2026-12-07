// Model embeddings choose intent. These independent guards only veto unsafe
// final-answer shortcuts; none of them can select an intent or execute a tool.
export function veto(text, event) {
 const q=String(text).normalize('NFKC').toLowerCase().replace(/ё/g,'е');
 if(!q.trim()||q.length>260)return 'length';
 if(/(?:^|\s)(?:не|нельзя|ни|нету)(?:\s|$)/u.test(q))return 'negation';
 if(/(?:^|[\s,])(?:а|но|зато|заодно|затем|также)(?:\s|$)|[;\n]/u.test(q))return 'compound';
 if(/(?:^|\s)(?:он|она|они|коллега|брат|сестра|переведи|цитата)(?:\s|$)/u.test(q))return 'reported';
 if(/(?:^|\s)(?:сказал|сказала|говорит|фраза|слово)(?:\s|$)/u.test(q))return 'reported';
 if(/(?:^|\s)(?:включи|выключи|поставь|сохрани|запиши|запомни|открой|закрой|сверни|отправь|удали|нажми|обнови)(?:\s|$)/u.test(q))return 'action';
 if(/(?:^|\s)(?:что такое|что значит|что означает|сколько стоит)(?:\s|$)/u.test(q))return 'question';
 if(event!=='search'&&/(?:^|\s)(?:почему|зачем|когда|сколько|какая|какой|какие|где|что делать|расскажи|объясни|посоветуй|помоги)(?:\s|$)/u.test(q))return 'question';
 return null;
}
export function rank(vector, references) {
 const scores=Object.entries(references).map(([event,rows])=>{
  const sims=rows.map(row=>row.reduce((s,x,i)=>s+x*vector[i],0)).sort((a,b)=>b-a);
  return {event,score:.75*sims[0]+.25*sims.slice(0,3).reduce((a,b)=>a+b,0)/Math.min(3,sims.length)};
 }).sort((a,b)=>b.score-a.score);
 return {...scores[0],margin:scores[0].score-scores[1].score,runner:scores[1].event};
}
export function decide(text, ranking, thresholds) {
 const reason=ranking.event.startsWith('reject_')?'out_of_scope':veto(text,ranking.event)||
  (ranking.score<thresholds.score?'confidence':ranking.margin<thresholds.margin?'ambiguous':null);
 return {event:reason?null:ranking.event,reason,score:+ranking.score.toFixed(4),margin:+ranking.margin.toFixed(4)};
}
