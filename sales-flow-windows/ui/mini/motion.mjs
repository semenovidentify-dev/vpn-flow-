const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const ease='cubic-bezier(.2,.8,.24,1)';
export function appear(el,y=7,ms=210){
  if(el?.animate&&!reduced.matches)el.animate([{opacity:.25,transform:'translateY('+y+'px)'},{opacity:1,transform:'none'}],{duration:ms,easing:ease});
}
export function sheets(el,tg,supports,update){
  let closing=false,flight=null,drag=null,restoreSwipe=false,blockClickUntil=0;
  let ownsEntry=false,returning=false;
  const stamp='sfLayer_'+Math.random().toString(36).slice(2);
  const offset=y=>'translate3d(0,'+y+'px,0)';
  // A single history entry for the entire dialog, even if its contents change.
  function reserve(){
    if(ownsEntry||returning)return;
    try{history.pushState({...history.state,sfLayer:stamp},'');ownsEntry=true}catch{}
  }
  function release(){
    if(!ownsEntry)return;
    ownsEntry=false;
    try{if(history.state?.sfLayer===stamp){returning=true;history.back()}}
    catch{returning=false}
  }
  window.addEventListener('popstate',()=>{
    if(returning){
      returning=false;
      if(el.open&&!closing)reserve();
    }else if(ownsEntry&&history.state?.sfLayer!==stamp){
      ownsEntry=false;close();
    }else if(!el.open&&history.state?.sfLayer===stamp){
      const {sfLayer,...base}=history.state;
      history.replaceState(base,'');
    }
  });
  function slide(from,to,ms,curve,done){
    flight?.cancel();flight=null;
    el.style.transform=to;
    if(!el.animate||reduced.matches){done?.();return}
    const anim=flight=el.animate([{transform:from},{transform:to}],{duration:ms,easing:curve});
    anim.onfinish=()=>{if(flight===anim){flight=null;done?.()}};
  }
  function show(type,html){
    if(closing)return;
    const fresh=!el.open,changed=type!==el.dataset.kind;
    const oldHeight=fresh?0:el.offsetHeight;
    el.dataset.kind=type;
    el.innerHTML=html;el.scrollTop=0;
    if(fresh){
      reserve();
      if(supports('7.7')&&tg.isVerticalSwipesEnabled!==false){
        try{tg.disableVerticalSwipes();restoreSwipe=true}catch{}
      }
      el.style.removeProperty('transform');
      el.showModal();
      const bounds=el.getBoundingClientRect();
      el.style.setProperty('--veil','1');
      if(type==='period'&&el.animate&&!reduced.matches){
        // Reveal the menu bottom-up while keeping its rows within their own hit areas.
        flight=el.animate([
          {transform:offset(15),opacity:.2,clipPath:'inset(86% 0 0 round 26px 26px 0 0)'},
          {transform:'none',opacity:1,clipPath:'inset(0 0 0 round 26px 26px 0 0)'}
        ],{duration:270,easing:ease});
      }else slide(offset(Math.round(innerHeight-bounds.top)+5),'none',345,'cubic-bezier(.19,.84,.24,1)');
    }else if(changed){
      const delta=oldHeight-el.offsetHeight;
      if(delta)slide(offset(-delta*(matchMedia('(min-width:570px)').matches ? .5 : 1)),'none',235,ease);
      appear(el.querySelector('.modal-body'),9,210);
      el.querySelector('.grip')?.focus({preventScroll:true});
    }
    update();
  }
  function close(force=false){
    if(!el.open||closing)return;
    if(force!==true&&!el.dispatchEvent(new Event('sf-back',{cancelable:true}))){
      drag=null;delete el.dataset.dragging;
      flight?.cancel();flight=null;el.style.removeProperty('transform');
      el.style.setProperty('--veil','1');reserve();return;
    }
    closing=true;drag=null;release();
    const from=getComputedStyle(el).transform;
    const target=innerHeight-el.offsetTop+8;
    delete el.dataset.dragging;
    el.style.setProperty('--veil','0');
    slide(from,offset(target),220,'cubic-bezier(.38,0,.7,.42)',()=>{
      el.close();el.replaceChildren();el.style.removeProperty('transform');
      closing=false;
      if(restoreSwipe){try{tg.enableVerticalSwipes()}catch{}restoreSwipe=false}
      update();
    });
  }
  el.addEventListener('cancel',e=>{e.preventDefault();close()});
  el.addEventListener('click',e=>{
    if(closing||(e.detail&&performance.now()<blockClickUntil)){e.preventDefault();e.stopImmediatePropagation()}
  },true);
  function start(point,target,id){
    if(closing||!el.open||target.closest('input,textarea,select,summary,[contenteditable]'))return;
    const head=!!target.closest('.modal-head');
    if(!head&&el.scrollTop>1)return;
    const b=el.getBoundingClientRect();
    if(point.clientY<b.top||point.clientY>b.bottom||point.clientX<b.left||point.clientX>b.right)return;
    drag={x:point.clientX,y:point.clientY,dy:0,time:performance.now(),height:b.height,head,id};
  }
  function move(point,event){
    if(!drag||closing)return;
    const dy=point.clientY-drag.y;
    if(!drag.active){
      const dx=Math.abs(point.clientX-drag.x);
      if(Math.max(dx,Math.abs(dy))<6)return;
      if(dx>dy||(!drag.head&&(el.scrollTop>1||!event.cancelable))){drag=null;return}
      drag.active=true;flight?.cancel();flight=null;
      if(drag.id!=null)el.setPointerCapture(drag.id);
      el.dataset.dragging='';
    }
    if(event.cancelable)event.preventDefault();
    const now=performance.now();
    drag.v=(dy-drag.dy)/Math.max(1,now-drag.time);
    drag.time=now;drag.dy=Math.max(0,dy);
    el.style.transform=offset(drag.dy);
    el.style.setProperty('--veil',String(Math.max(0,1-drag.dy/drag.height)));
  }
  function end(cancel=false){
    const d=drag;drag=null;
    if(!d?.active)return;
    blockClickUntil=performance.now()+240;
    delete el.dataset.dragging;
    const flick=d.dy>21&&d.v>.55&&performance.now()-d.time<95;
    if(!cancel&&(d.dy>Math.min(96,d.height*.23)||flick))return close();
    el.style.setProperty('--veil','1');
    slide(offset(d.dy),'none',245,'cubic-bezier(.22,.96,.32,1.04)');
  }
  // Leave native scrolling alone until a downward drag begins at the top.
  el.addEventListener('touchstart',e=>{
    if(e.touches.length===1)start(e.touches[0],e.target,null);else end(true);
  },{passive:true});
  el.addEventListener('touchmove',e=>{if(e.touches.length===1&&drag?.id===null)move(e.touches[0],e)},{passive:false});
  el.addEventListener('touchend',()=>{if(drag?.id===null)end()});
  el.addEventListener('touchcancel',()=>end(true));
  el.addEventListener('pointerdown',e=>{
    if(e.pointerType!=='touch'&&e.button===0&&e.isPrimary&&e.target.closest('.modal-head'))start(e,e.target,e.pointerId);
  });
  window.addEventListener('pointermove',e=>{if(drag?.id===e.pointerId)move(e,e)});
  window.addEventListener('pointerup',e=>{if(drag?.id===e.pointerId)end()});
  window.addEventListener('pointercancel',e=>{if(drag?.id===e.pointerId)end(true)});
  return {show,close};
}
