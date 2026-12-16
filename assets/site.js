"use strict";
const navToggle = document.getElementById("navToggle"), siteNav = document.getElementById("siteNav");
if(navToggle && siteNav) navToggle.addEventListener("click",()=>{
  const open=siteNav.classList.toggle("open"); navToggle.setAttribute("aria-expanded",String(open)); navToggle.setAttribute("aria-label",open?"Close navigation":"Open navigation");
});
const search = document.getElementById("blogSearch"), grid = document.getElementById("postGrid");
if(search && grid){
  const cards=[...grid.querySelectorAll(".post-card")], filters=[...document.querySelectorAll(".filter")];
  let selected="all";
  function apply(){
    const q=search.value.trim().toLowerCase();let count=0;
    for(const card of cards){card.hidden=!(selected==="all"||card.dataset.topic===selected)||!card.dataset.search.includes(q);if(!card.hidden)count++;}
    document.getElementById("blogCount").textContent=count+" article"+(count===1?"":"s");
    document.getElementById("noPosts").hidden=count!==0;
  }
  search.addEventListener("input",apply);
  filters.forEach(button=>button.addEventListener("click",()=>{
    selected=button.dataset.filter;
    filters.forEach(b=>b.classList.toggle("active",b===button));apply();
  }));
}
