"use strict";
let currentEmail="",opening=false,polling=false,signature="",version=0,viewVersion=0;
let currentRows=[];
function displayRows(rows,force=false){
  const next=mailSignature(rows);
  if(!force && next===signature)return;
  signature=next;currentRows=rows;
  $("inbox").innerHTML=rows.filter(m=>UUID.test(m.id)).map(m=>`<div class="mail-item" onclick="viewMessage('${m.id}')"><strong>${esc(m.from)}</strong><br>${esc(m.subject)}<br><small>${esc(m.date)}</small></div>`).join("")||'<p style="text-align:center;color:#94a3b8">No emails yet.</p>';
}
async function generateEmail(){
  if(opening)return;
  let address;try{address=makeAddress($("prefix").value,$("domainSelect").value);}catch(e){status(e.message,true);return;}
  opening=true;status("Opening inbox…");
  try{
    const data=await openAddress(address);
    currentEmail=data.address;version++;viewVersion++;
    [$("prefix").value,$("domainSelect").value]=currentEmail.split("@");
    displayRows(data.messages||[],true);
    $("viewerContent").innerHTML=`<div class="viewer-header"><h1>${esc(currentEmail)}</h1><button onclick="copyAddress(currentEmail)">Copy address</button><p>Select a message from the left.</p></div>`;
    status("Live · updates every 3 seconds");
  }catch(e){status(e.message,true);}
  finally{opening=false;}
}
async function loadInbox(){
  if(!currentEmail||opening||polling)return;
  polling=true;const addr=currentEmail,v=version;
  try{
    const data=await request("/api/poll",{addresses:[addr]});
    if(v!==version||opening||addr!==currentEmail)return;
    const row=data.inboxes?.[addr];
    if(row){
      displayRows(row.messages||[]);
      if(row.error && !row.messages?.length){
        viewVersion++;$("viewerContent").textContent=row.error;
      }
    }
    const error=data.error||row?.error;
    status(error||("Live · updated "+new Date().toLocaleTimeString()),!!error);
  }catch(e){status(e.message,true);}
  finally{polling=false;}
}
async function viewMessage(id){
  if(!currentEmail||!UUID.test(id))return;
  const addr=currentEmail,v=++viewVersion;
  $("viewerContent").textContent="Loading message…";
  try{
    const m=await request("/api/message",{address:addr,id});
    if(v!==viewVersion||addr!==currentEmail)return;
    $("viewerContent").innerHTML=`<div class="viewer-header"><h1>${esc(m.subject)}</h1><p><strong>From:</strong> ${esc(m.from)}</p><p><strong>Date:</strong> ${esc(m.date)}</p></div><div style="background:#111827;padding:20px;border-radius:20px;line-height:1.7" id="mailBody"></div>`;
    messageBody($("mailBody"),m);
  }catch(e){if(v===viewVersion){$("viewerContent").textContent=e.message;status(e.message,true);}}
}
async function loop(){const begin=Date.now();await loadInbox();setTimeout(loop,Math.max(100,3000-(Date.now()-begin)));}
(async()=>{try{await loadDomains();fillDomains($("domainSelect"));loop();}catch(e){status(e.message,true);}})();
