// Deterministic parser/operation-count model, not native execution or benchmark.
function differential(){
    let seed=0x361101, cases=0, valid=0, invalid=0, short=0, long=0, oldReads=0, priorReads=0, newReads=0, priorHeap=0, newHeap=0;
    const magic=[79,76,85,66];
    const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed>>>8};
    const starts=a=>magic.every((v,i)=>a[i]===v);
    function parse(a,mode){
        if(!starts(a))return {out:null,reads:0,heap:0};
        let p=4, out=[], reads=0, heap=mode===0?1:0;
        while(p<a.length){
            if(mode===1&&out.length===4){const tail=parse(a,0);return {out:tail.out,reads:reads+tail.reads,heap:1};}
            if(a.length-p<2)return {out:null,reads,heap};
            reads++; const n=a[p]*256+a[p+1]; p+=2;
            if(!n||a.length-p<n)return {out:null,reads,heap};
            if(mode===2&&out.length===4)heap=1;
            out.push([p,n]);p+=n;
        }
        return {out,reads,heap};
    }
    function check(a){
        cases++; const base=parse(a,0), prior=parse(a,1), next=parse(a,2);
        if(JSON.stringify(base.out)!==JSON.stringify(next.out)||JSON.stringify(base.out)!==JSON.stringify(prior.out))throw Error("parser divergence");
        if(base.out===null)invalid++;else{valid++;if(base.out.length<=4)short++;else long++}
        if(next.reads!==base.reads||next.reads>prior.reads||next.heap>prior.heap)throw Error("operation count divergence");
        oldReads+=base.reads;priorReads+=prior.reads;newReads+=next.reads;priorHeap+=prior.heap;newHeap+=next.heap;
    }
    for(let i=0;i<30000;i++){
        const a=magic.slice();const count=rnd()%65;
        for(let j=0;j<count;j++){let len=1+rnd()%96;a.push(len>>>8,len&255);for(let k=0;k<len;k++)a.push(rnd()&255)}
        check(a);check(a.slice(0,rnd()%(a.length+1)));check([...a,0,0]);check([...a,255,255,1]);if(i%7===0){a[0]^=1;check(a)}
    }
    const a=magic.slice();for(let i=0;i<12;i++)a.push(0,3,i,1,2);
    for(let i=0;i<=a.length;i++)check(a.slice(0,i));
    const four=a.slice(0,24);
    for(const tail of [[0],[0,0],[0,2,1],[0,1,5]])check([...four,...tail]);
    return {cases,valid,invalid,short,long,oldReads,priorReads,newReads,priorHeap,newHeap,avoidedRepeatedReads:priorReads-newReads,avoidedInitialHeapRequests:priorHeap-newHeap,divergences:0};
}
console.log(differential());
