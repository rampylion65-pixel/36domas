"use strict";
(() => {
const $=id=>document.getElementById(id);
const domain=$("domainSelect"),name=$("customName"),create=$("createInbox"),status=$("mailboxStatus"),list=$("messageList"),detail=$("messageDetail");
let current=null, busy=false, reading=false, generation=0, selected=null, signature="", domains=[];
const UUID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
function say(text,error=false){status.textContent=text;status.classList.toggle("error",error);}
async function call(path,data){
  const options={cache:"no-store",credentials:"same-origin"};
  if(data!==undefined)Object.assign(options,{method:"POST",headers:{"Content-Type":"application/json","X-NigasMail-Client":"1"},body:JSON.stringify(data)});
  const res=await fetch("/public-api/"+path,options);
  let value;try{value=await res.json()}catch{throw new Error("The mail service returned an unexpected response.");}
  if(!res.ok){const err=new Error(value.error||"Unable to complete the request.");err.code=res.status;throw err;}
  return value;
}
function empty(container,title,description){
  container.replaceChildren();
  const box=document.createElement("div");box.className="empty";
  const h=document.createElement("h3");h.textContent=title;
  const p=document.createElement("p");p.textContent=description;
  box.append(h,p);container.append(box);
}
function renderRows(rows,force=false){
  rows=(Array.isArray(rows)?rows:[]).filter(x=>UUID.test(x.id));
  const next=JSON.stringify(rows.map(x=>[x.id,x.from,x.subject,x.date]));
  if(!force&&signature===next)return;
  signature=next;list.replaceChildren();
  if(!rows.length){empty(list,"No messages yet","New emails appear here after the mail service receives them.");return;}
  for(const message of rows){
    const button=document.createElement("button");button.type="button";button.className=message.id===selected?"active":"";
    const from=document.createElement("small");from.textContent=message.from||"Unknown";
    const subject=document.createElement("strong");subject.textContent=message.subject||"(No subject)";
    const date=document.createElement("small");date.textContent=message.date||"";
    button.append(from,subject,date);button.addEventListener("click",()=>readMessage(message.id,button));list.append(button);
  }
}
function showInbox(inbox,force=false){
  current=inbox||null;
  $("addressBox").hidden=!current;
  $("refreshInbox").disabled=!current||busy;
  $("clearInbox").disabled=!current||busy;
  if(!current){
    $("addressText").textContent="";create.firstChild.textContent="Create temporary email ";
    if(force){signature="";selected=null;empty(list,"No messages yet","Create an email address to start receiving messages.");empty(detail,"Message preview","Select a received message to read its contents.");}
    return;
  }
  $("addressText").textContent=current.address;
  create.firstChild.textContent="Create new email ";
  if(force){const [prefix,d]=current.address.split("@");name.value=prefix;if(domains.includes(d))domain.value=d;signature="";selected=null;empty(detail,"Message preview","Select a received message to read its contents.");}
  renderRows(current.messages,force);
}
async function loadDomains(){
  const d=await call("domains");domains=Array.isArray(d.domains)?d.domains:[];
  domain.replaceChildren();
  for(const item of domains){const opt=document.createElement("option");opt.value=item;opt.textContent=item;domain.append(opt);}
  if(domains.includes(d.preferred))domain.value=d.preferred;
  domain.disabled=!domains.length;create.disabled=!domains.length;
  $("domainCount").textContent=domains.length+" available domain"+(domains.length===1?"":"s")+" · receive-only";
}
async function poll(force=false){
  if(busy||reading||(!current&&!force))return;
  reading=true;const v=generation;
  try{
    const data=await call("inbox");
    if(v!==generation||busy)return;
    const changed=(data.inbox?.address||"")!==(current?.address||"");
    showInbox(data.inbox,changed||force);
    if(data.error)say(data.error,true);
    else if(current)say("Live · updated "+new Date().toLocaleTimeString());
    else say("Ready to create an inbox.");
  }catch(e){if(v===generation)say(e.message,true);}
  finally{reading=false;}
}
async function openNew(){
  if(busy||!domains.includes(domain.value))return;
  if(current&&!confirm("Create a new address? Your previous public session will no longer be accessible."))return;
  let prefix=name.value.trim().toLowerCase();
  if(prefix && !/^[a-z0-9._-]{1,32}$/.test(prefix)){say("Username must be 1–32 letters, digits, dots, dashes or underscores.",true);return;}
  if(current&&prefix===current.address.split("@")[0]&&domain.value===current.address.split("@")[1]){
    prefix="";name.value="";
  }
  busy=true;generation++;create.disabled=true;$("clearInbox").disabled=true;$("refreshInbox").disabled=true;say("Creating your private browser session…");
  try{
    const data=await call("create",{username:prefix,domain:domain.value});
    showInbox(data.inbox,true);say("Inbox ready · live updates every 3 seconds");
  }catch(e){say(e.message,true);}
  finally{busy=false;create.disabled=!domains.length;$("refreshInbox").disabled=!current;$("clearInbox").disabled=!current;}
}
async function readMessage(id,button){
  if(!current||busy)return;
  const v=generation, address=current.address;
  selected=id;for(const b of list.querySelectorAll("button"))b.classList.toggle("active",b===button);
  empty(detail,"Loading message…","");
  try{
    const data=await call("message",{id});
    if(v!==generation||current?.address!==address||selected!==id)return;
    const m=data.message;
    detail.replaceChildren();
    const title=document.createElement("h3");title.textContent=m.subject||"(No subject)";
    const meta=document.createElement("p");meta.className="muted";meta.textContent=(m.from||"Unknown")+" · "+(m.date||"");
    detail.append(title,meta);
    if(m.html){
      const frame=document.createElement("iframe");frame.className="mail-frame";frame.title="Email content";frame.setAttribute("sandbox","");frame.referrerPolicy="no-referrer";
      frame.srcdoc='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><style>body{font:14px/1.5 system-ui;overflow-wrap:anywhere;padding:12px}img{max-width:100%;height:auto}</style>'+m.html;
      detail.append(frame);
    }else{const pre=document.createElement("pre");pre.textContent=m.text||"No readable content.";detail.append(pre);}
  }catch(e){if(v===generation&&selected===id)empty(detail,"Unable to read message",e.message);}
}
$("copyAddress").addEventListener("click",async()=>{if(!current)return;try{await navigator.clipboard.writeText(current.address);say("Address copied.");}catch{say("Copy the address manually.",true);}});
$("refreshInbox").addEventListener("click",()=>poll(true));
$("clearInbox").addEventListener("click",async()=>{
  if(!current||busy||!confirm("Forget this inbox? You will not be able to restore it by address."))return;
  busy=true;generation++;create.disabled=true;
  try{await call("clear",{});showInbox(null,true);name.value="";say("Inbox forgotten. Create a new address when ready.");}catch(e){say(e.message,true);}
  finally{busy=false;create.disabled=!domains.length;$("clearInbox").disabled=!current;$("refreshInbox").disabled=!current;}
});
create.addEventListener("click",openNew);
name.addEventListener("keydown",e=>{if(e.key==="Enter")openNew();});
async function loop(){
  const start=Date.now();if(!document.hidden)await poll();
  setTimeout(loop,Math.max(200,3000-(Date.now()-start)));
}
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&current)poll();});
(async()=>{try{await loadDomains();await poll(true);loop();}catch(e){say(e.message,true);}})();
})();
