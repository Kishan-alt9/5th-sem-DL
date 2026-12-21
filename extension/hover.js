// Resolve only the destination host. Do not follow the link or send its path.
export function installHover() {
  let current, timer, element, generation=0;
  function clear() {
    generation++;
    clearTimeout(timer);
    element?.remove();
    element=current=null;
  }
  function start(event) {
    if (!event.isTrusted || event.pointerType==="touch") return;
    const link=event.target.closest?.("a[href]");
    if(!link || current===link || link.isContentEditable) return;
    clear();
    let url;
    try {url=new URL(link.href);} catch {return;}
    if(!["https:","http:"].includes(url.protocol) || url.origin===location.origin) return;
    current=link;
    const id=generation;
    timer=setTimeout(async()=>{
      let report;
      try {
        report=await chrome.runtime.sendMessage({type:"pv-link",origin:url.origin});
      } catch {return;}
      if (!report || generation!==id || !link.isConnected || link.href!==url.href) return;
      const box=link.getBoundingClientRect();
      element=document.createElement("div");
      element.setAttribute("data-phishvision-preview","");
      const root=element.attachShadow({mode:"closed"});
      const label=!!(url.username || url.password) ? "Login details in this link" : report.label;
      const style=document.createElement("style");
      style.textContent=":host{all:initial!important;position:fixed!important;pointer-events:none!important;z-index:2147483647!important;display:block!important;width:min(300px,95vw)!important;left:"+
        Math.max(3,Math.min(box.left,innerWidth-308))+"px!important;"+
        (innerHeight-box.bottom>150 ? "top:"+(box.bottom+6) : "bottom:"+Math.max(3,innerHeight-box.top+6))+
        "px!important}section{font:13px/1.45 system-ui;background:#161a1e;color:#e1e6ea;padding:13px 15px;box-shadow:0 4px 20px #0005;border:1px solid #49545e;border-radius:12px;overflow-wrap:anywhere}b,small{display:block}b{margin-bottom:4px}small{margin-top:6px;color:#bec6cf}";
      const card=document.createElement("section");
      card.setAttribute("role","tooltip");
      const b=document.createElement("b"), note=document.createElement("small");
      b.style.color=report.warn || url.username || url.password ? "#ffca85" : "#9adfc2";
      b.textContent="PhishVision  /  "+label;
      note.textContent="Address check only. The page was not opened.";
      card.append(b,document.createTextNode(url.hostname),note);
      root.append(style,card);
      document.documentElement.append(element);
    },400);
  }
  for(const e of ["pointerover","focusin"]) document.addEventListener(e,start,true);
  for(const e of ["pointerout","focusout"]) document.addEventListener(e,event=>{
    if(current?.contains(event.target) && (!(event.relatedTarget instanceof Node) || !current.contains(event.relatedTarget))) clear();
  },true);
  document.addEventListener("keydown",e=>{if(e.key==="Escape")clear();},true);
  for(const e of ["scroll","pagehide","blur","resize"]) window.addEventListener(e,clear,true);
  new MutationObserver(records=>{
    if (current && (!current.isConnected || records.some(r=>r.target===current))) clear();
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:["href"]});
}
