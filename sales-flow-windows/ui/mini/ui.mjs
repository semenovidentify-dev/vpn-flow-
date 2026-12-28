const paths={
  right:'M5 12h14m-6-6 6 6-6 6',
  home:'M3.3 10.1q0-1.25 1-2.03L10.3 3.2q1.7-1.35 3.4 0l6 4.87q1 .78 1 2.03v9.1q0 1.8-1.8 1.8h-3.1q-1 0-1-1v-3.8a2.8 2.8 0 0 0-5.6 0V20q0 1-1 1H5.1q-1.8 0-1.8-1.8Z',
  document:'M5 6q0-2 2-2h10q2 0 2 2v13q0 2-2 2H7q-2 0-2-2ZM9 9h6m-6 4h6m-6 4h3',
  folder:'M2.5 7V6a2 2 0 0 1 2-2h4.2q1 0 1.6.7l1.9 2h7.3a2 2 0 0 1 2 2v9.5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2ZM3 10h18',
  radio:'M13.5 12a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0ZM8 7.7a5.9 5.9 0 0 0 0 8.6M16 7.7a5.9 5.9 0 0 1 0 8.6M5 4.8a10 10 0 0 0 0 14.4M19 4.8a10 10 0 0 1 0 14.4',
  pause:'M6 4.7A1.7 1.7 0 0 1 7.7 3h1A1.7 1.7 0 0 1 10.4 4.7v14.6A1.7 1.7 0 0 1 8.7 21h-1A1.7 1.7 0 0 1 6 19.3ZM13.6 4.7A1.7 1.7 0 0 1 15.3 3h1A1.7 1.7 0 0 1 18 4.7v14.6a1.7 1.7 0 0 1-1.7 1.7h-1a1.7 1.7 0 0 1-1.7-1.7Z',
  play:'M5.5 4.6q0-2.6 2.4-1.3l12 7.4q2 1.3 0 2.6l-12 7.4q-2.4 1.3-2.4-1.3Z',
  back:'M20 12H4m7-7-7 7 7 7',
  calendar:'M5.5 5h13A2.5 2.5 0 0 1 21 7.5v11a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 18.5v-11A2.5 2.5 0 0 1 5.5 5ZM8 3v4m8-4v4M3 10h18',
  alert:'M12 6v6m0 4v.1M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',
  inbox:'M2.5 12.5 5.2 5Q5.6 4 7 4h10q1.4 0 1.8 1l2.7 7.5v5a2.5 2.5 0 0 1-2.5 2.5H5a2.5 2.5 0 0 1-2.5-2.5ZM3 12.5h5.3a3.75 3.75 0 0 0 7.4 0H21',
  plane:'M3 10.1 20.2 3q1.25-.5.92 1L17.6 20q-.2 1.2-1.6.4l-6-4.9 6.5-7.3-9 5L3 11.6q-1.8-.8 0-1.5Z',
  layers:'M2 7.4 12 2.6l10 4.8-10 4.8L2 7.4Zm0 4.6 10 4.8L22 12M2 16.7l10 4.8 10-4.8',
  settings:'M9.8 2.8a1 1 0 0 1 1-.8h2.4a1 1 0 0 1 1 .8l.44 1.62q1.23.43 2.24 1.28l1.68-.45a1 1 0 0 1 1.15.47l1.26 2.16a1 1 0 0 1-.17 1.24l-1.23 1.19a8.8 8.8 0 0 1 0 3.38l1.23 1.19a1 1 0 0 1 .17 1.24l-1.26 2.16a1 1 0 0 1-1.15.47l-1.68-.45q-1.01.85-2.24 1.28l-.44 1.62a1 1 0 0 1-1 .8h-2.4a1 1 0 0 1-1-.8l-.44-1.62Q8.13 19.15 7.12 18.3l-1.68.45a1 1 0 0 1-1.15-.47L3.03 16.1a1 1 0 0 1 .17-1.24l1.23-1.19a8.8 8.8 0 0 1 0-3.38L3.2 9.12a1 1 0 0 1-.17-1.24l1.26-2.16a1 1 0 0 1 1.15-.47l1.68.45Q8.13 4.85 9.36 4.42ZM15.4 12a3.4 3.4 0 1 1-6.8 0 3.4 3.4 0 1 1 6.8 0',
  history:'M3 11a9 9 0 1 1 2.5 7.1M3 5.7V11h5.3M12 7v5l3 2',
  plus:'M4.5 12h15M12 4.5v15',close:'m6 6 12 12M6 18 18 6',down:'m6 9 6 6 6-6',
  book:'M5.5 5a2.5 2.5 0 0 1 2.5-2.5h8A2.5 2.5 0 0 1 18.5 5v16L12 16.6 5.5 21Z',
  check:'m4.5 12.5 4.8 4.9L20 6.5',sun:'M12 17a5 5 0 1 1 0-10 5 5 0 1 1 0 10M12 1.5v2m0 17v2M1.5 12h2m17 0h2M4.5 4.5 6 6m12 12 1.5 1.5m0-15L18 6M6 18l-1.5 1.5',
  search:'M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0Zm-2 5 6 6',copy:'M9 10q0-2 2-2h8q2 0 2 2v9q0 2-2 2h-8q-2 0-2-2zM5 16q-2 0-2-2V5q0-2 2-2h8q2 0 2 2',
  filter:'M3 5h18l-7 8v5l-4 2v-7z',bars:'M5 19v-6m7 6V5m7 14V9',info:'M12 11v5m0-9v.1M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
  reset:'M4 6h16M9 6V3h6v3m-9 0 1 14h10l1-14M10 10v6m4-6v6',clock:'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
  ripple:'M12 10a2 2 0 1 0 .1 0M7 7a7 7 0 0 0 0 10M17 7a7 7 0 0 1 0 10M4 4a11 11 0 0 0 0 16M20 4a11 11 0 0 1 0 16',
  note:'M15 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-9M9 15l1-4L19 2l3 3-9 9Z'
};
export const esc=t=>String(t??'').replace(/[<>"'&]/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[k]);
export const ico=(k,fill=false)=>'<svg class="icon '+k+'" viewBox="0 0 24 24" fill-rule="evenodd" fill="'+(fill?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
export const btn=(act,body,cls='',id='',attr='')=>'<button type="button" class="'+cls+'" data-act="'+act+'" data-id="'+esc(id)+'" '+attr+'>'+body+'</button>';
export const money=n=>n?n.toLocaleString('ru-RU')+' ₽':'По договорённости';
export const plural=(n,arr)=>n+' '+arr[(n%100>=11&&n%100<=14)?2:n%10===1?0:n%10>=2&&n%10<=4?1:2];
export const age=when=>{
  const m=Math.max(0,Math.floor((Date.now()-when)/60000));
  return m<1?'Сейчас':m<60?m+' мин назад':m<1440?Math.floor(m/60)+' ч назад':new Date(when).toLocaleDateString('ru',{day:'numeric',month:'short'});
};
export const dt=t=>new Date(t).toLocaleString('ru',{hour:'2-digit',minute:'2-digit',day:'numeric',month:'short'});
export const art=k=>'<svg aria-hidden="true" class="art" viewBox="0 0 32 32">'+({
  inbox:'<g transform="rotate(-9 16 16)"><rect x="4" y="5" width="21" height="22" rx="5" fill="#94dafa"/></g><rect x="7" y="6" width="21" height="21" rx="5" fill="#10a7ed"/><rect x="11" y="10" width="13" height="2.2" rx="1.1" fill="#f3fbff"/><path d="M5 17q0-1 1-1h5q1 0 1.3 1a4.7 4.7 0 0 0 9 0q.32-1 1.3-1H28q1 0 1 1v6q0 5-5 5H10q-5 0-5-5Z" fill="#037fce"/><path d="M5 17q0-1 1-1h5l1 1q-6 7-7 5Z" fill="#1599e1"/>',
  plane:'<path d="M3 12.7 26.8 3q3.5-1.4 2.6 2L24.1 27q-.5 2.5-3 1l-9-6-4 3 .55-7.7-5.9-2.1Q.1 14.1 3 12.7Z" fill="#8496f9"/><path d="M8.65 17.3 24.9 7.2 13.1 20.6 8.1 25Z" fill="#4056cb"/><path d="M12.35 20.65 29.1 4.1 24.1 27q-.5 2.5-3 1Z" fill="#596ef2"/>'
})[k]+'</svg>';
export function spark(arr,key){
  const max=Math.max(1,...arr);
  const pts=arr.map((v,i)=>[i*21+2,43-v*35/max]);
  let d='M'+pts[0].join(' ');
  for(let n=1;n<pts.length;n++){
    const [x,y]=pts[n],v=pts[n-1][1];
    d+=' C'+(x-12)+' '+v+' '+(x-9)+' '+y+' '+x+' '+y;
  }
  return '<svg class="spark" aria-hidden="true" viewBox="0 0 156 56" preserveAspectRatio="none"><defs><linearGradient id="g'+key+'" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".28"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="'+d+' V56H2Z" fill="url(#g'+key+')"/><path d="'+d+'" stroke="currentColor" fill="none" stroke-width="2.6" stroke-linecap="round" vector-effect="non-scaling-stroke"/><circle cx="149" cy="'+pts.at(-1)[1]+'" r="4.3" stroke="var(--card)" stroke-width="2" fill="currentColor"/></svg>';
}
// Generate a single refraction profile per capsule size. Unsupported webviews keep a layered glass edge.
const maps=new Map();
export function glass(){
  if(!CSS.supports('backdrop-filter','url(#lens)')||matchMedia('(prefers-reduced-transparency: reduce)').matches)return;
  for(const el of document.querySelectorAll('[data-lens]')){
    const name=el.dataset.lens,w=el.clientWidth,h=el.clientHeight;
    if(!w||!h||maps.get(name)===w+':'+h)continue;
    const c=document.createElement('canvas');c.width=w;c.height=h;
    const ctx=c.getContext('2d');if(!ctx)continue;
    const a=ctx.createImageData(w,h),r=Math.min(w,h)/2;
    for(let i=0;i<w*h;i++){
      const x=i%w+.5,y=Math.floor(i/w)+.5;
      const dx=x-Math.max(r,Math.min(w-r,x)),dy=y-h/2,dist=Math.hypot(dx,dy);
      const t=Math.max(0,Math.min(1,(r-dist)/10));
      const d=(1-t)**2*122/(dist||1);
      a.data.set([128-d*dx,128-d*dy,128,255],i*4);
    }
    ctx.putImageData(a,0,0);
    const size=w+':'+h;
    c.toBlob(blob=>{
      if(!blob||maps.get(name)!==size)return;
      const url=URL.createObjectURL(blob);
      const id='lens-'+name;
      const previous=document.getElementById(id);
      const oldURL=previous?.querySelector('feImage')?.getAttribute('href');
      previous?.remove();
      if(oldURL)URL.revokeObjectURL(oldURL);
      document.getElementById('lenses').insertAdjacentHTML('beforeend','<filter id="'+id+'" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB"><feImage x="0" y="0" width="'+w+'" height="'+h+'" preserveAspectRatio="none" href="'+url+'" result="map"/><feDisplacementMap in="SourceGraphic" in2="map" scale="17" xChannelSelector="R" yChannelSelector="G"/></filter>');
    });
    maps.set(name,w+':'+h);
  }
}
