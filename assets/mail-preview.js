"use strict";
// Rebuild received HTML using an allowlist, never insert the original markup
// into the live page. No remote images, forms, scripts, styles, or trackers.
(() => {
  const DROP = new Set(["script","style","head","title","meta","link","base","iframe","frame","frameset","object","embed","applet","svg","math","template","form","input","button","select","option","textarea","video","audio","source","track","picture","img","canvas","noscript"]);
  const ALLOWED = new Set(["a","p","div","span","strong","b","em","i","u","s","del","br","hr","h1","h2","h3","h4","h5","h6","ul","ol","li","dl","dt","dd","blockquote","pre","code","small","sub","sup"]);
  const TABLE_PARTS = new Set(["table","thead","tbody","tfoot","tr","td","th","caption"]);
  const validURL = raw => {
    if (typeof raw !== "string" || !/^https?:\/\//i.test(raw.trim()) || /[\u0000-\u001f\u007f]/.test(raw)) return null;
    try {
      const url = new URL(raw.trim());
      if (!["https:","http:"].includes(url.protocol) || url.username || url.password || !url.hostname) return null;
      return url.href;
    } catch { return null; }
  };
  function anchor(href, label) {
    const a = document.createElement("a");
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.referrerPolicy = "no-referrer";
    if (label !== undefined) a.textContent = label;
    return a;
  }
  function appendText(parent, str, linkify = true) {
    if (!linkify) { parent.append(document.createTextNode(str)); return; }
    const regex = /https?:\/\/[^\s<>"'\u0000-\u001f]+/gi;
    let start = 0;
    for (const match of str.matchAll(regex)) {
      let raw = match[0];
      // Avoid consuming punctuation from the surrounding prose.
      while (/[.,;!?]$/.test(raw)) raw = raw.slice(0,-1);
      for (const [left,right] of [["(",")"],["[","]"],["{","}"]]) {
        while (raw.endsWith(right) && raw.split(right).length > raw.split(left).length) raw = raw.slice(0,-1);
      }
      const href = validURL(raw);
      if (!href) continue;
      parent.append(document.createTextNode(str.slice(start,match.index)), anchor(href,raw));
      start = match.index + raw.length;
    }
    parent.append(document.createTextNode(str.slice(start)));
  }
  function rebuild(html, container) {
    // Template content is inert. Only freshly created HTML elements and text
    // nodes are moved into the page; never copy original attributes or nodes.
    const template = document.createElement("template");
    template.innerHTML = html;
    let visited = 0;
    function visit(source,parent,depth,insideAnchor) {
      if (depth > 80 || ++visited > 15000) return;
      if (source.nodeType === Node.TEXT_NODE) {
        appendText(parent, source.nodeValue || "", !insideAnchor);
        return;
      }
      if (source.nodeType !== Node.ELEMENT_NODE || source.namespaceURI !== "http://www.w3.org/1999/xhtml") return;
      const tag = source.localName.toLowerCase();
      if (DROP.has(tag)) return;
      let target = parent;
      let openLink = insideAnchor;
      if (tag === "a") {
        const href = !insideAnchor && validURL(source.getAttribute("href"));
        if (href) {
          target = anchor(href);
          parent.append(target);
          openLink = true;
        }
      } else if (ALLOWED.has(tag)) {
        target = document.createElement(tag);
        parent.append(target);
      } else if (TABLE_PARTS.has(tag)) {
        // Stack email layout-table cells instead of inheriting fixed widths.
        target = document.createElement("div");
        if (tag === "td" || tag === "th") target.className = "mail-preview-cell";
        parent.append(target);
      }
      for (const child of source.childNodes) visit(child,target,depth+1,openLink);
      if (tag === "a" && target !== parent && !target.textContent.trim()) target.textContent = target.href;
    }
    for (const node of template.content.childNodes) visit(node,container,0,false);
  }
  function render(container,message) {
    const wrapper = document.createElement("div");
    wrapper.className = "safe-mail-preview";
    if (typeof message.html === "string" && message.html) {
      try { rebuild(message.html,wrapper); } catch { wrapper.replaceChildren(); }
    }
    if (!wrapper.textContent.trim() && !wrapper.querySelector("a")) {
      wrapper.replaceChildren();
      wrapper.classList.add("plain-mail-preview");
      appendText(wrapper, String(message.text || "No readable content."));
    }
    container.append(wrapper);
  }
  window.NigasMailPreview = Object.freeze({render});
})();
