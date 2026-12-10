// Node.js. State/deadline equivalence model, not native runtime or power measurement.
let n=0, mismatch=0, oldChecks=0,newChecks=0, oldClocks=0,newClocks=0, active=0, activeOldClocks=0,activeNewClocks=0;
for(let bits=0;bits<512;bits++){
 const [live,confirmed,healthy,qualified,dwell,enabled,fresh,kcpQuiet,writerQuiet]=Array.from({length:9},(_,i)=>!!(bits&(1<<i)));
 for(const stock of [1,3,6])for(const relaxedEvery of [7,15])for(const idle of [0,1,3,6,15])for(const force of [0,1,29,60]) {
  const valid=live&&confirmed&&healthy;let a=[0,false],b=[0,false], oc=0,nc=0,ot=0,nt=0;
  if(valid){if(qualified)ot++;let relaxed=qualified&&dwell&&enabled&&fresh&&kcpQuiet;if(relaxed){oc++;relaxed=writerQuiet}oc++;if(writerQuiet){let skip=Math.max(0,Math.min((relaxed?relaxedEvery:stock)-idle,60-force)-1);a=[skip,relaxed&&skip!==0]}}
  if(valid){nc++;if(writerQuiet){if(qualified)nt++;const relaxed=qualified&&dwell&&enabled&&fresh&&kcpQuiet;let skip=Math.max(0,Math.min((relaxed?relaxedEvery:stock)-idle,60-force)-1);b=[skip,relaxed&&skip!==0]}}
  if(String(a)!==String(b))mismatch++;n++;oldChecks+=oc;newChecks+=nc;oldClocks+=ot;newClocks+=nt;
  if(valid&&!writerQuiet){active++;activeOldClocks+=ot;activeNewClocks+=nt}
 }
}
if(mismatch)throw Error("reservation mismatch");
console.log({n,mismatch,oldChecks,newChecks,oldClocks,newClocks,active,activeOldClocks,activeNewClocks});
