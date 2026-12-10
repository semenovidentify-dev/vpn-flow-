// Node.js or compatible ECMAScript runtime: parser equivalence model, not native benchmark.
let seed=0x3611, cases=0, eligible=0, fallback=0, invalid=0, allocations=0, saved=0;
function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed}
const magic=[79,76,85,66];
function old(a){if(!magic.every((v,i)=>a[i]===v))return null;let p=4,out=[];while(p<a.length){if(a.length-p<2)return null;let n=a[p]*256+a[p+1];p+=2;if(!n||a.length-p<n)return null;out.push([p,n]);p+=n}return out}
function next(a){if(!magic.every((v,i)=>a[i]===v))return {out:null,heap:false};let p=4,stack=[];while(p<a.length){if(stack.length===4)return {out:old(a),heap:true};if(a.length-p<2)return {out:null,heap:false};let n=a[p]*256+a[p+1];p+=2;if(!n||a.length-p<n)return {out:null,heap:false};stack.push([p,n]);p+=n}return {out:stack,heap:false}}
function check(a){cases++;const ref=old(a),got=next(a);if(JSON.stringify(ref)!==JSON.stringify(got.out))throw Error("mismatch");if(magic.every((v,i)=>a[i]===v)){allocations++;if(!got.heap)saved++}if(ref===null)invalid++;else if(got.heap)fallback++;else eligible++}
for(let n=0;n<100000;n++){let a=magic.slice();let count=rnd()%13;for(let i=0;i<count;i++){let len=1+rnd()%96;a.push(len>>>8,len&255);for(let j=0;j<len;j++)a.push(rnd()&255)}check(a);if(a.length>4)check(a.slice(0,rnd()%a.length));check([...a,0,0]);check([...a,255,255,1]);if(n%7===0){a[0]^=1;check(a)}}
console.log({cases,validStack:eligible,validFallback:fallback,invalid,originalAllocationRequests:allocations,avoidedAllocationRequests:saved,divergences:0,scope:"JS model; not Rust execution or measured allocation/energy"});
