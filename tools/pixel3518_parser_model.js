// Source-only differential framing model; no native compilation.
const assert = require("node:assert/strict");
const alpha=[0,1,2,255,0x4f,0x4c,0x55,0x42];
let checked=0,accepted=0,maxEntries=0;
function parseOld(a){let i=0,out=[];while(i<a.length){if(a.length-i<2)return null;let n=a[i]*256+a[i+1];i+=2;if(!n||a.length-i<n)return null;out.push([i,n]);i+=n}return out}
function parseNew(a){let i=0;while(i<a.length){if(a.length-i<2)return null;let n=a[i]*256+a[i+1];i+=2;if(!n||a.length-i<n)return null;i+=n}let out=[];i=0;while(i<a.length){let n=a[i]*256+a[i+1];i+=2;out.push([i,n]);i+=n}return out}
function check(a){let o=parseOld(a),n=parseNew(a);checked++;assert.deepEqual(n,o);if(o){accepted++;maxEntries=Math.max(maxEntries,o.length)}}
function visit(a,n){check(a);if(n)for(let v of alpha)visit([...a,v],n-1)}
visit([],6);
let seed=12345678;
function rand(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed}
for(let t=0;t<4096;t++){let a=[];let count=1+rand()%64;for(let j=0;j<count;j++){let len=1+rand()%1200;a.push(len>>>8,len&255);for(let k=0;k<len;k++)a.push(rand()&255)}if(t%4===0)a=a.slice(0,rand()%a.length);else if(t%4===1)a.push(0,0);else if(t%4===2)a.push(255);check(a)}
assert.equal(checked,303689);assert.equal(accepted,1164);
console.log({checked,accepted,maxEntries,failed:0});
