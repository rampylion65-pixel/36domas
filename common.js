"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
let availableDomains = [], preferredDomain = "";
async function request(path, data) {
  const options = {cache:"no-store", credentials:"same-origin"};
  if (data !== undefined) Object.assign(options,{method:"POST", headers:{"Content-Type":"application/json","X-Ask2Mail-Client":"1"},body:JSON.stringify(data)});
  const response=await fetch(path,options);
  let value;
  try {value=await response.json();} catch {throw new Error("Viewer returned an unexpected response.");}
  if (!response.ok) {const e=new Error(value.error || "Request failed."); e.status=response.status; throw e;}
  return value;
}
function status(message,error=false){
  const item=$("liveInfo");if(item){item.textContent=message+(availableDomains.length&&!error?" · "+availableDomains.length+" domains":"");item.classList.toggle("error",!!error);}
}
async function loadDomains() {
  const data=await request("/api/domains");
  availableDomains=Array.isArray(data.domains)?data.domains:[];
  if(!availableDomains.length)throw new Error("No domains authorized for this API key.");
  preferredDomain=availableDomains.includes(data.preferred)?data.preferred:availableDomains[0];
  status("Live · updates every 3 seconds");
  return availableDomains;
}
function fillDomains(el,selected=preferredDomain){
  el.replaceChildren();
  for(const domain of availableDomains){const option=document.createElement("option");option.value=domain;option.textContent=domain;el.append(option);}
  el.value=availableDomains.includes(selected)?selected:preferredDomain;
}
function makeAddress(prefix,domain){
  prefix=String(prefix||"").trim().toLowerCase();
  if(prefix.includes("@")){
    const parts=prefix.split("@");
    if(parts.length!==2 || !availableDomains.includes(parts[1]))throw new Error("Domain not authorized.");
    [prefix,domain]=parts;
  }
  if(!prefix)prefix="user"+Math.floor(Math.random()*10000000);
  if(!/^[a-z0-9._-]{1,32}$/.test(prefix))throw new Error("Username must be 1–32 letters, digits, dot, dash or underscore.");
  if(!availableDomains.includes(domain))throw new Error("Select an authorized domain.");
  return prefix+"@"+domain;
}
function askPassword(){
  return new Promise(resolve=>{
    const overlay=document.createElement("div");overlay.className="password-overlay";
    overlay.innerHTML='<form class="password-dialog" role="dialog" aria-modal="true" aria-label="Restore inbox"><h3>Restore inbox</h3><p>Enter your saved restore password.</p><input type="password" required autocomplete="current-password" placeholder="Restore password"><div class="password-actions"><button type="button" class="btn btn-secondary">Cancel</button><button type="submit" class="btn btn-primary">Restore</button></div></form>';
    const field=overlay.querySelector("input"),prev=document.activeElement;
    const done=value=>{document.removeEventListener("keydown",onKey);overlay.remove();prev?.focus();resolve(value);};
    const onKey=e=>{if(e.key==="Escape")done(null);};
    overlay.querySelector("form").addEventListener("submit",e=>{e.preventDefault();const value=field.value;field.value="";done(value);});
    overlay.querySelector('button[type="button"]').addEventListener("click",()=>done(null));
    document.addEventListener("keydown",onKey);document.body.append(overlay);field.focus();
  });
}
async function openAddress(address){
  try{return await request("/api/open",{address});}
  catch(e){
    if(e.status!==401 || !/correct restore password/i.test(e.message))throw e;
    const password=await askPassword();
    if(password===null)throw new Error("Restore cancelled.");
    if(!password)throw new Error("Password required.");
    return await request("/api/open",{address,password});
  }
}
function copyAddress(address){ 
  if(!address)return;
  if(navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(address);
  const field=document.createElement("textarea");field.value=address;field.style.position="fixed";field.style.opacity="0";document.body.append(field);field.select();document.execCommand("copy");field.remove();
}
function messageBody(container,msg){
  container.replaceChildren();
  if(msg.html){
    const frame=document.createElement("iframe");
    frame.className="mail-frame";frame.title="Email content";frame.setAttribute("sandbox","");frame.referrerPolicy="no-referrer";
    frame.srcdoc='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><style>body{font:14px/1.5 system-ui,sans-serif;overflow-wrap:anywhere;padding:12px}img{max-width:100%;height:auto}</style>'+msg.html;
    container.append(frame);
  }else{
    const pre=document.createElement("pre");pre.className="mail-text";pre.textContent=msg.text||"No content.";container.append(pre);
  }
}
function mailSignature(rows){return JSON.stringify(rows.map(m=>[m.id,m.from,m.subject,m.receivedAt]));}
