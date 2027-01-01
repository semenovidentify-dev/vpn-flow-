(() => {
  "use strict";
  window.addEventListener("islandflow:media:0",e=>{
    if(typeof e.detail!=="string"||e.detail.length>6000)return;
    let value;try{value=JSON.parse(e.detail)}catch{return}
    if(!value||value.type!=="state")return;
    if(chrome.runtime?.id)chrome.runtime.sendMessage(value).catch(()=>{});
  });
  chrome.runtime.onMessage.addListener((m,sender)=>{
    if(sender.id!==chrome.runtime.id||!m)return;
    if(m.action==="refresh"){window.dispatchEvent(new Event("islandflow:refresh:0"));return}
    if(!["toggle","next","previous","seek"].includes(m.action)||typeof m.id!=="string"||m.id.length>64)return;
    const {id,action,title,artist,position}=m;
    window.dispatchEvent(new CustomEvent("islandflow:command:0",{detail:JSON.stringify({id,action,title,artist,position})}));
  });
  window.dispatchEvent(new Event("islandflow:refresh:0"));
})();
