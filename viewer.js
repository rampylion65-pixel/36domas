"use strict";
let isMultiMode=true, polling=false;
const ROWS=5;
const state=Array.from({length:ROWS},(_,i)=>({prefix:"thunx"+(i+1),domain:"",email:"",inbox:[],sig:"",inboxOpen:false,opening:false,version:0,detailId:null,detailVersion:0,error:""}));
const singleState={email:"",inbox:[],sig:"",opening:false,version:0,detailId:null,detailVersion:0,error:""};

function renderRows(){
  const container=$("emailRows");
  container.innerHTML=state.map((s,i)=>`
    <div class="email-row" id="row-${i}">
      <input class="prefix-input" id="prefix-${i}" value="${esc(s.prefix)}" placeholder="username" onchange="updatePrefix(${i}, this.value)">
      <select class="domain-select" id="domain-${i}" onchange="updateDomain(${i},this.value)"></select>
      <span class="email-display" id="email-${i}">Choose an address</span>
      <div class="row-actions">
        <button class="btn-sm btn-create" id="create-${i}" title="Open or create inbox" onclick="createMultiEmail(${i})">🚀</button>
        <button class="btn-sm btn-random" id="random-${i}" title="Random address" onclick="randomMultiPrefix(${i})">🎲</button>
        <button class="btn-sm btn-refresh" title="Refresh" onclick="refreshMultiInbox(${i})">🔄</button>
        <button class="btn-sm btn-copy" title="Copy address" onclick="copyMultiEmail(${i})">📋</button>
        <button class="toggle-inbox-btn" id="toggle-${i}" onclick="toggleMultiInbox(${i})">📬</button>
      </div>
      <div class="row-status" id="status-${i}" role="status"></div>
      <div class="row-inbox" id="inbox-${i}"><div class="empty-inbox-mini">📭 No emails</div></div>
      <div class="email-detail" id="detail-${i}"></div>
    </div>`).join("");
  for(let i=0;i<ROWS;i++){
    fillDomains($("domain-"+i),state[i].domain);
    state[i].domain=$("domain-"+i).value;
  }
}
function rowStatus(i,msg,error=false){
  const el=$("status-"+i);el.textContent=msg;el.classList.toggle("error",error);
}
function toggleMode(){
  isMultiMode=!isMultiMode;
  $("modeToggle").classList.toggle("active",isMultiMode);
  $("singleMode").classList.toggle("show",!isMultiMode);
  $("multiMode").classList.toggle("show",isMultiMode);
  pollActive();
}
function splitInput(input,select){
  const value=input.value.trim().toLowerCase();
  if(value.includes("@")){
    const [prefix,domain,...rest]=value.split("@");
    if(!rest.length && availableDomains.includes(domain)){input.value=prefix;select.value=domain;return true;}
  }
  return false;
}
function autoDetectDomain(){splitInput($("singlePrefix"),$("singleDomain"));}
function updatePrefix(i,value){splitInput($("prefix-"+i),$("domain-"+i));state[i].prefix=$("prefix-"+i).value;state[i].domain=$("domain-"+i).value;}
function updateDomain(i,value){state[i].domain=value;}
function randomName(){
  const names=["thunx","shadow","neon","river","raven","sky","luna","cedar","onyx","nova"];
  return names[Math.floor(Math.random()*names.length)]+Math.floor(Math.random()*1000000);
}
function randomSinglePrefix(){$("singlePrefix").value=randomName();createSingleEmail();}
function randomMultiPrefix(i){$("prefix-"+i).value=randomName();createMultiEmail(i);}
function renderSingleMails(){
  if(singleState.detailId)return;
  const rows=singleState.inbox.filter(m=>UUID.test(m.id));
  $("singleInbox").innerHTML=rows.length?rows.map(m=>`<div class="mail-item" onclick="viewSingleMessage('${m.id}')"><span class="from">${esc(m.from)}</span><span class="date">${esc(m.date)}</span><br><span class="subj">${esc(m.subject)}</span></div>`).join(""):"<div class='empty-inbox'>📭 No emails yet</div>";
}
function renderRowMails(i){
  const s=state[i],rows=s.inbox.filter(m=>UUID.test(m.id));
  $("toggle-"+i).innerHTML=s.inbox.length?`📬 <span class="badge-count">${s.inbox.length}</span>`:"📬";
  $("inbox-"+i).classList.toggle("open",s.inboxOpen);
  $("inbox-"+i).innerHTML=rows.length?rows.map(m=>`<div class="mail-item-mini" onclick="viewMultiMessageInline(${i},'${m.id}')"><span class="from">${esc(m.from)}</span><span class="subj">${esc(m.subject)}</span><span class="date">${esc(m.date)}</span></div>`).join(""):"<div class='empty-inbox-mini'>📭 No emails</div>";
}
function applySingle(data,force=false){
  if(data.address!==singleState.email)return;
  const rows=Array.isArray(data.messages)?data.messages:[];
  const sig=mailSignature(rows);
  singleState.error=data.error||"";
  if(singleState.error){
    status(singleState.error,true);
    if(!rows.length && singleState.detailId){singleState.detailId=null;singleState.detailVersion++;}
  }
  if(force||sig!==singleState.sig){singleState.inbox=rows;singleState.sig=sig;renderSingleMails();}
}
function applyRow(i,data,force=false){
  const s=state[i];if(data.address!==s.email)return;
  const rows=Array.isArray(data.messages)?data.messages:[];
  const sig=mailSignature(rows);s.error=data.error||"";
  rowStatus(i,s.error||"Live · waiting for mail",!!s.error);
  if(s.error && !rows.length && s.detailId)closeDetail(i);
  if(force||sig!==s.sig){s.inbox=rows;s.sig=sig;renderRowMails(i);}
}
async function createSingleEmail(){
  if(singleState.opening)return;
  let address;try{address=makeAddress($("singlePrefix").value,$("singleDomain").value);}catch(e){status(e.message,true);return;}
  singleState.opening=true;status("Opening inbox…");
  try{
    const result=await openAddress(address);
    singleState.version++;singleState.detailVersion++;singleState.detailId=null;singleState.email=result.address;
    $("singlePrefix").value=result.address.split("@")[0];$("singleDomain").value=result.address.split("@")[1];
    $("singleEmailDisplay").innerHTML=`<span style="color:#e8ecf8;font-weight:600;">${esc(result.address)}</span><span class="copy-badge" onclick="copySingleEmail()">📋 Copy</span>`;
    applySingle(result,true);status("Live · updates every 3 seconds");
  }catch(e){status(e.message,true);}
  finally{singleState.opening=false;}
}
async function createMultiEmail(i){
  const s=state[i];if(s.opening)return;
  let address;try{address=makeAddress($("prefix-"+i).value,$("domain-"+i).value);}catch(e){rowStatus(i,e.message,true);return;}
  s.opening=true;
  $("create-"+i).disabled=true;$("random-"+i).disabled=true;
  rowStatus(i,"Opening inbox…");
  try{
    const result=await openAddress(address);
    s.version++;closeDetail(i);s.email=result.address;[s.prefix,s.domain]=s.email.split("@");
    $("prefix-"+i).value=s.prefix;$("domain-"+i).value=s.domain;
    const display=$("email-"+i);display.textContent=s.email;display.classList.add("active");
    s.inboxOpen=true;applyRow(i,result,true);
  }catch(e){rowStatus(i,e.message,true);}
  finally{s.opening=false;$("create-"+i).disabled=false;$("random-"+i).disabled=false;}
}
async function copySingleEmail(){try{await copyAddress(singleState.email);status("Address copied");}catch{status("Unable to copy.",true);}}
async function copyMultiEmail(i){try{await copyAddress(state[i].email);rowStatus(i,"Address copied");}catch{rowStatus(i,"Unable to copy.",true);}}
function toggleMultiInbox(i){state[i].inboxOpen=!state[i].inboxOpen;$("inbox-"+i).classList.toggle("open",state[i].inboxOpen);}
function closeDetail(i){
  const s=state[i];s.detailVersion++;s.detailId=null;
  const detail=$("detail-"+i);if(detail){detail.className="email-detail";detail.replaceChildren();}
}
function closeSingleDetail(){singleState.detailVersion++;singleState.detailId=null;renderSingleMails();}
async function viewSingleMessage(id){
  if(!singleState.email||!UUID.test(id))return;
  const addr=singleState.email, version=++singleState.detailVersion;
  singleState.detailId=id;
  $("singleInbox").innerHTML="<div class='empty-inbox'>Loading message…</div>";
  try{
    const m=await request("/api/message",{address:addr,id});
    if(singleState.detailVersion!==version||singleState.email!==addr)return;
    $("singleInbox").innerHTML=`<div style="padding:14px"><button onclick="closeSingleDetail()" style="float:right;background:none;border:none;color:#7c50ff;cursor:pointer">✕ Close</button><div style="color:#facc15;font-weight:700;margin-bottom:4px">${esc(m.subject)}</div><div style="color:#6a8aaa;font-size:0.75em;margin-bottom:8px">From: ${esc(m.from)} · ${esc(m.date)}</div><div class="detail-body" id="singleDetailBody"></div></div>`;
    messageBody($("singleDetailBody"),m);
  }catch(e){if(singleState.detailVersion===version){closeSingleDetail();status(e.message,true);}}
}
async function viewMultiMessageInline(i,id){
  const s=state[i];if(!s.email||!UUID.test(id))return;
  if(s.detailId===id){closeDetail(i);return;}
  for(let j=0;j<ROWS;j++)if(j!==i)closeDetail(j);
  const addr=s.email,version=++s.detailVersion;s.detailId=id;
  const detail=$("detail-"+i);detail.className="email-detail open";detail.textContent="Loading message…";
  try{
    const m=await request("/api/message",{address:addr,id});
    if(s.detailVersion!==version||s.email!==addr)return;
    detail.innerHTML=`<button class="detail-close" onclick="closeDetail(${i})">✕ Close</button><div class="detail-subject">${esc(m.subject)}</div><div class="detail-meta">From: ${esc(m.from)} · ${esc(m.date)}</div><div class="detail-body" id="detail-body-${i}"></div>`;
    messageBody($("detail-body-"+i),m);
  }catch(e){if(s.detailVersion===version){closeDetail(i);rowStatus(i,e.message,true);}}
}
async function pollActive(){
  if(polling)return;
  let active=isMultiMode?state.filter(s=>s.email&&!s.opening):[singleState].filter(s=>s.email&&!s.opening);
  const addresses=[...new Set(active.map(s=>s.email))];if(!addresses.length)return;
  polling=true;
  try{
    const data=await request("/api/poll",{addresses});
    for(let i=0;i<ROWS;i++){const s=state[i];if(!s.opening&&data.inboxes?.[s.email])applyRow(i,data.inboxes[s.email]);}
    if(!singleState.opening&&data.inboxes?.[singleState.email])applySingle(data.inboxes[singleState.email]);
    if(data.error)status(data.error,true);
    else if(isMultiMode||!singleState.error)status("Live · updated "+new Date().toLocaleTimeString());
  }catch(e){status(e.message,true);}
  finally{polling=false;}
}
function refreshSingleInbox(){if(!singleState.detailId)pollActive();else{closeSingleDetail();pollActive();}}
function refreshMultiInbox(){pollActive();}
async function loop(){
  const begin=Date.now();await pollActive();setTimeout(loop,Math.max(100,3000-(Date.now()-begin)));
}
(async()=>{
  try{await loadDomains();fillDomains($("singleDomain"));renderRows();loop();}
  catch(e){status(e.message,true);renderRows();}
})();
