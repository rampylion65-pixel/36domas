"""Server-rendered, crawlable public pages for NigasMail."""
from html import escape
import json
from posts_data import POSTS

BRAND = "NigasMail"
TOPICS = ("Email basics", "Privacy", "Domains & DNS", "Developer guides")
POST_BY_SLUG = {p[0]: p for p in POSTS}

def e(value): return escape(str(value), quote=True)

def link(path, label, cls=""):
    return f'<a class="{e(cls)}" href="{e(path)}">{e(label)}</a>'

def layout(base, path, title, desc, content, *, active="", noindex=False, article=False, schema=None):
    canonical = base.rstrip("/") + path
    full_title = title if title.endswith("NigasMail") else title + " | NigasMail"
    nav = [("/", "Temp Mail", "home"), ("/blog", "Blog", "blog"), ("/founder", "Founder", "founder"), ("/privacy", "Privacy", "privacy")]
    nav_html = "".join(f'<a href="{url}"{(" aria-current=\"page\"" if active==key else "")}>{label}</a>' for url,label,key in nav)
    rules = '<meta name="robots" content="noindex,nofollow">' if noindex else '<meta name="robots" content="index,follow">'
    structured = ""
    if schema:
        structured = '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title><meta name="description" content="{e(desc)}">
{rules}<link rel="canonical" href="{e(canonical)}"><meta name="theme-color" content="#101b28">
<meta property="og:site_name" content="NigasMail"><meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(canonical)}">
<meta property="og:type" content="{'article' if article else 'website'}">
<meta name="twitter:card" content="summary"><link rel="icon" href="/favicon.ico?v=2" sizes="any"><link rel="stylesheet" href="/assets/site.css?v=2"><link rel="stylesheet" href="/assets/mail-preview.css">{structured}
</head><body><a class="skip-link" href="#main">Skip to content</a>
<header class="nav-shell"><div class="nav container">
<a class="brand" href="/" aria-label="NigasMail home"><span class="brand-icon" aria-hidden="true">N</span><span>Nigas<span>Mail</span></span></a>
<button class="nav-toggle" id="navToggle" aria-label="Open navigation" aria-expanded="false">☰</button>
<nav id="siteNav" aria-label="Main navigation">{nav_html}</nav>
<a class="nav-cta" href="/#mailbox">Open inbox <span aria-hidden="true">↗</span></a>
</div></header>
<main id="main">{content}</main>
<footer class="footer"><div class="container footer-grid">
<div><a class="brand" href="/"><span class="brand-icon" aria-hidden="true">N</span><span>Nigas<span>Mail</span></span></a><p>Disposable inboxes for legitimate, short-term tasks. Built for a simpler email experience.</p></div>
<div><h3>Explore</h3><a href="/#mailbox">Temporary email</a><a href="/blog">Learning center</a><a href="/founder">Founder</a></div>
<div><h3>Information</h3><a href="/privacy">Privacy policy</a><a href="/terms">Terms of use</a><a href="/disclaimer">Disclaimer</a><a href="/owner">Owner access</a></div>
</div><div class="container footer-bottom"><span>© 2026 NigasMail</span><span>Created by Trader Pasang · Darjeeling, India</span></div></footer>
<script src="/assets/site.js" defer></script></body></html>'''

def card(p):
    slug,topic,title,desc,sections,source=p
    return f'''<article class="post-card" data-topic="{e(topic)}" data-search="{e((title+' '+desc+' '+topic).lower())}">
<div class="post-topic">{e(topic)}</div><h3><a href="/blog/{e(slug)}">{e(title)}</a></h3>
<p>{e(desc)}</p><a class="text-link" href="/blog/{e(slug)}">Read article <span aria-hidden="true">↗</span></a></article>'''

def home(base):
    content = '''<section class="hero container">
<div class="hero-copy"><div class="eyebrow"><span class="live-dot"></span> Your everyday temporary email tool</div>
<h1>Make room for a <em>clean inbox.</em></h1>
<p>Create a temporary email address, receive messages and keep short-term tasks separate from your everyday mailbox. No registration required.</p>
<div class="hero-actions"><a class="button primary" href="#mailbox">Get a temporary email <span aria-hidden="true">↗</span></a><a class="button secondary" href="/blog">Learn how it works</a></div>
<div class="hero-note"><span class="check">✓</span> Receive-only <span class="check">✓</span> 20-day message retention <span class="check">✓</span> Fast live updates</div>
</div>
<section class="mailbox" id="mailbox" aria-labelledby="mailbox-title"><div class="mailbox-head"><div><div class="card-kicker">TEMPORARY INBOX</div><h2 id="mailbox-title">Your email, ready when you are.</h2></div><span class="live-badge"><span class="live-dot"></span> Live</span></div>
<label for="domainSelect">Email domain</label><select id="domainSelect" disabled><option>Loading domains…</option></select>
<label for="customName">Username <span class="muted">(optional)</span></label><input id="customName" type="text" maxlength="32" placeholder="Random username" autocomplete="off" spellcheck="false">
<p class="notice"> <strong>Public inboxes are shared.</strong> Anyone who knows the address can read its messages. Do not use for passwords, verification codes, financial accounts or confidential information. Messages are retained for 20 days.</p>
<button class="button primary wide" id="createInbox" disabled>Create / open public email <span aria-hidden="true">↗</span></button>
<div class="address-box" id="addressBox" hidden><div><span class="card-kicker">YOUR ADDRESS</span><strong id="addressText"></strong></div><button class="icon-button" id="copyAddress" type="button" title="Copy email address">Copy</button></div>
<div class="mailbox-status" id="mailboxStatus" role="status">Connecting to mail service…</div>
<div class="mailbox-foot" id="domainCount">Available domains are loaded from the mail service.</div>
</section></section>
<section class="container inbox-section" aria-labelledby="messages-heading"><div class="inbox-head"><div><h2 id="messages-heading">Incoming messages</h2><p>Messages appear here once your inbox receives mail.</p></div><div class="inbox-actions"><button class="button secondary small" id="refreshInbox" disabled>Refresh</button><button class="button ghost small" id="clearInbox" disabled>Forget inbox</button></div></div>
<div class="message-layout"><div id="messageList" class="message-list"><div class="empty"><div class="empty-mark" aria-hidden="true">✉</div><h3>No messages yet</h3><p>Create an email address to start receiving messages.</p></div></div><div id="messageDetail" class="message-detail"><div class="empty"><h3>Message preview</h3><p>Select a received message to read its contents.</p></div></div></div>
<div class="notice">Temporary inboxes are not suitable for confidential information or important account recovery. Shared inboxes can be reopened by address. Closing the inbox does not delete stored messages. Legacy private inboxes are not opened publicly. Read our <a href="/privacy">privacy policy</a>.</div>
</section>
<section class="container section-spaced"><div class="section-heading"><div><span class="eyebrow plain">HOW IT WORKS</span><h2>Three simple steps.</h2></div><p>A lightweight mailbox for authorized tests and permitted short-term communications.</p></div>
<div class="feature-grid"><article class="feature-card"><span class="feature-icon" aria-hidden="true">@</span><h3>Create an address</h3><p>Choose an available domain and a custom or randomly generated username.</p></article><article class="feature-card"><span class="feature-icon" aria-hidden="true">↓</span><h3>Receive an email</h3><p>Use the address for a permitted task. Incoming mail appears as soon as the backend receives it and the screen refreshes.</p></article><article class="feature-card"><span class="feature-icon" aria-hidden="true">✉</span><h3>Read and move on</h3><p>Open the message in your browser. When the task is done, forget the session and use a permanent account for anything important.</p></article></div></section>
<section class="container section-spaced"><div class="section-heading"><div><span class="eyebrow plain">LEARNING CENTER</span><h2>Understand email better.</h2></div><a class="text-link" href="/blog">All articles ↗</a></div><div class="post-grid">''' + "".join(card(p) for p in (POSTS[0], POSTS[9], POSTS[16])) + '''</div></section>
<section class="container section-spaced faq"><div class="section-heading"><h2>Frequently asked questions</h2></div>
<details><summary>Do I need an account?</summary><p>No. New shared public inboxes are separate from the private Ask2Mail owner workspace.</p></details>
<details><summary>How many domains are available?</summary><p>The domain selector loads the current authorized list from the mail service. Availability can change; the selector shows the live list.</p></details>
<details><summary>Can I send or reply to email?</summary><p>No. NigasMail is a receive-only service.</p></details>
<details><summary>How long can I access my inbox?</summary><p>New shared public addresses may be reopened by name while their domain remains available. Messages expire 20 days after receipt. Earlier private inboxes keep their previous access rules. Do not rely on a temporary address for important accounts.</p></details>
<details><summary>Can someone read a mailbox by typing its address?</summary><p>Yes, anyone who knows a newly created shared public address can reopen its messages. Old private inboxes are not publicly searchable or restored by name. Never receive sensitive data here.</p></details></section>
<script src="/assets/mail-preview.js" defer></script><script src="/assets/public-mail.js?v=3" defer></script>'''
    desc="Create a disposable email inbox with no public sign-up, choose an available domain, and receive messages for permitted short-term tasks."
    return layout(base,"/","Temporary Email — NigasMail",desc,content,active="home",schema={"@context":"https://schema.org","@type":"WebSite","name":BRAND,"url":base+"/","description":desc})

def blog(base):
    filters = ''.join(f'<button type="button" class="filter" data-filter="{e(t)}">{e(t)}</button>' for t in TOPICS)
    content = f'''<section class="container subhero"><div class="eyebrow plain">LEARNING CENTER</div><h1>Good email starts with <em>understanding.</em></h1><p>Practical articles on temporary email, privacy, domain configuration and building better inbox tools.</p></section>
<section class="container blog-main"><div class="blog-controls"><div class="filter-row" aria-label="Article categories"><button type="button" class="filter active" data-filter="all">All articles</button>{filters}</div><label class="search-label"><span class="sr-only">Search articles</span><input id="blogSearch" type="search" placeholder="Search guides…"></label></div>
<p id="blogCount" class="muted">{len(POSTS)} articles</p><div id="postGrid" class="post-grid">{"".join(card(p) for p in POSTS)}</div><p id="noPosts" hidden>No matching articles. Try another search.</p></section>'''
    return layout(base,"/blog","Email, privacy and DNS guides","Read original practical guides about temporary mail, email privacy, domain setup and developer workflows.",content,active="blog")

def article(base, p):
    slug,topic,title,desc,sections,source=p
    body = "".join(f'<section><h2>{e(h)}</h2><p>{e(s)}</p></section>' for h,s in sections)
    sources = f'<div class="article-source"><h2>Further reading</h2><p><a href="{e(source)}" rel="noopener noreferrer" target="_blank">{e(source)}</a></p></div>' if source else ""
    related = [x for x in POSTS if x[1]==topic and x[0]!=slug][:3]
    minutes = max(1, round(sum(len(s.split()) for _,s in sections)/200))
    content=f'''<section class="container article-hero"><a class="text-link" href="/blog">← All articles</a><span class="eyebrow plain">{e(topic)}</span><h1>{e(title)}</h1><p class="article-lead">{e(desc)}</p><div class="byline">NigasMail learning center · {minutes} min read</div></section>
<article class="article-copy">{body}{sources}<aside class="notice">This guide is for general information. Use temporary email only for authorized, short-term tasks. For important communications and account recovery, use a permanent mailbox.</aside><a href="/" class="button primary">Open NigasMail ↗</a></article>
<section class="container section-spaced"><div class="section-heading"><h2>Related articles</h2></div><div class="post-grid">{''.join(card(x) for x in related)}</div></section>'''
    schema={"@context":"https://schema.org","@type":"Article","headline":title,"description":desc,"mainEntityOfPage":base+"/blog/"+slug,"publisher":{"@type":"Organization","name":BRAND}}
    return layout(base,"/blog/"+slug,title,desc,content,active="blog",article=True,schema=schema)

def founder(base):
    content='''<section class="container founder-page"><div class="founder-card"><div class="monogram" aria-label="Trader Pasang initials">TP</div><div class="founder-location">Darjeeling, India</div><h1>Trader Pasang</h1><p class="founder-role">Forex Trader · Web Developer · Digital Creator</p><div class="founder-tags"><span>Trading</span><span>Web development</span><span>Digital projects</span></div></div>
<div class="founder-story"><div class="eyebrow plain">MEET THE FOUNDER</div><h2>Technology, curiosity and the work behind NigasMail.</h2><p>Trader Pasang is a Forex Trader and Web Developer from Darjeeling, India. He builds and manages multiple websites and digital projects, bringing together his interests in trading, coding and technology.</p><p>NigasMail reflects a practical approach to online tools: a focused experience for temporary email, straightforward access, and useful information about how email and domains work.</p><a class="button primary" href="/#mailbox">Explore NigasMail ↗</a><p class="muted founder-disclaimer">The founder's trading background is biographical information, not financial or investment advice.</p></div></section>'''
    schema={"@context":"https://schema.org","@type":"Person","name":"Trader Pasang","jobTitle":"Forex Trader, Web Developer and Digital Creator","address":{"@type":"PostalAddress","addressLocality":"Darjeeling","addressCountry":"IN"}}
    return layout(base,"/founder","Meet Trader Pasang, founder of NigasMail","Trader Pasang is a Forex Trader, Web Developer and Digital Creator from Darjeeling, India.",content,active="founder",schema=schema)

LEGAL = {
"privacy":("Privacy policy","How NigasMail handles temporary inbox and session information.",[
("Information processed","When you create a public inbox, the service processes your selected email address, a browser session capability, and any incoming message content, sender information and timestamps handled by its mail backend. Hosting and DNS providers may process request logs, IP addresses and technical information. The visitor's inbox is not anonymous or end-to-end encrypted."),
("How inbox access works","New NigasMail shared mailboxes may be opened by anyone who knows their address. A signed cookie tracks the currently selected mailbox. Earlier private mailboxes remain protected by their previous access rules; they are not converted into public inboxes. Owner login uses a separate cookie. The backend operator can access mailbox records through its authorized API, so do not submit confidential, financial, medical, credential or identity-document content."),
("Retention and storage","Shared public messages are available for 20 days after receipt and removed by periodic backend cleanup. Shared addresses can persist while their domains are available. Earlier private mailboxes keep their existing retention settings. Actual physical deletion timing and infrastructure logs depend on backend and provider operations. Forgetting an inbox removes your browser's access cookie; it does not necessarily erase data already received. The hosted viewer does not deliberately save message bodies to local disk, and does not include advertising or analytics scripts."),
("Security and your choices","Use a permanent, appropriately secured address for important communications and account recovery. Do not share your session cookie or owner login. You can clear the browser cookie or select Forget inbox. Temporary mail and browser sessions can expire before you expect them to; nobody should rely on this service to retain critical messages."),
("Third-party services","The website is hosted using Render and the incoming mail backend uses Cloudflare infrastructure and Ask2Mail. Their separate terms and privacy practices apply to their infrastructure. External links in articles may open other websites. We do not automatically load remote images in displayed HTML messages.")]),
"terms":("Terms of use","Conditions for using NigasMail's temporary inbox service.",[
("Permitted use","Use NigasMail for lawful, authorized, short-term communications, software testing and learning. You must follow the rules of the third-party service sending any email. Only create or access inboxes you are entitled to use."),
("Prohibited activities","Do not use this service for spam, harassment, fraud, impersonation, phishing, unauthorized access, intercepting other people's messages, circumventing service restrictions, abusive automated account creation, or collecting confidential data without consent. Do not attempt to bypass rate limits or probe private inboxes."),
("Mailbox access and availability","New public inboxes are explicitly shared. Anyone with the address can reopen them without a password. Existing private inboxes are never converted by this feature. The service may limit requests, expire inboxes, suspend access or be unavailable due to network, hosting or upstream restrictions. It does not provide outbound mail, attachments as a permanent archive, or guaranteed delivery."),
("Responsibility","Choose a durable private email account for important accounts, regulated communications and recovery. You are responsible for the legality and appropriateness of your activities. The service is offered as available, subject to applicable law; use it at your own discretion."),
("Changes","The service may change available domains, features, limits and policies as the infrastructure evolves. Continued use should follow the current terms.")]),
"disclaimer":("Disclaimer","Important limitations of temporary email and the site's educational content.",[
("No delivery or availability guarantee","NigasMail is a receive-only temporary email tool. Message arrival depends on the sender, DNS, routing and upstream availability. A short refresh interval does not guarantee delivery within that interval. Temporary domains can be unavailable or rejected by third-party services."),
("Not appropriate for sensitive use","Do not depend on these mailboxes for banking, medical records, identity documents, business-critical communications, account recovery or anything requiring guaranteed ongoing ownership. The operator and infrastructure may process incoming messages; this is not an end-to-end encrypted mailbox."),
("Educational information","Blog articles provide general educational explanations about email, privacy, DNS and developer workflows. They do not constitute professional legal, financial, medical or security advice. Configurations change, so consult current provider instructions before modifying live infrastructure."),
("Independence and trading information","NigasMail is an independently presented website using its configured mail infrastructure. Third-party names are used to describe relevant services and do not imply endorsement or affiliation. Trader Pasang's trading background is biographical; the website does not offer investment advice or promise trading returns."),
("Search visibility","Public articles and metadata are provided for readers and search-engine discovery. Inclusion in a sitemap does not guarantee crawling, indexing, traffic or ranking.")])
}

def legal(base, slug):
    title,desc,sections=LEGAL[slug]
    body="".join(f'<section><h2>{e(h)}</h2><p>{e(p)}</p></section>' for h,p in sections)
    content=f'<section class="container article-hero"><span class="eyebrow plain">INFORMATION</span><h1>{e(title)}</h1><p class="article-lead">{e(desc)}</p></section><article class="article-copy">{body}</article>'
    return layout(base,"/"+slug,title,desc,content,active="privacy" if slug=="privacy" else "")

def owner_login(base, message=""):
    content=f'''<section class="container login-wrap"><div class="login-card"><div class="brand-icon large" aria-hidden="true">N</div><h1>Owner workspace</h1><p>Private inbox management. Public temporary mail is available without signing in.</p>{f'<p class="login-error" role="alert">{e(message)}</p>' if message else ""}
<form method="post" action="/owner/login"><label for="ownerPassword">Owner password</label><input id="ownerPassword" name="password" type="password" autocomplete="current-password" required maxlength="256" placeholder="Enter your owner password"><label class="remember"><input type="checkbox" name="remember" value="1" checked> Remember this browser for 30 days</label><button class="button primary wide" type="submit">Sign in ↗</button></form><a href="/" class="text-link">← Back to public inbox</a></div></section>'''
    return layout(base,"/owner/login","Owner sign in","Private owner workspace.",content,noindex=True)

def not_found(base):
    return layout(base,"/404","Page not found","The requested page could not be found.",'<section class="container subhero"><h1>Page not found.</h1><p>Try the public mailbox or the learning center.</p><a class="button primary" href="/">Back home</a></section>',noindex=True)

def sitemap(base):
    paths=["/","/blog","/founder","/privacy","/terms","/disclaimer"]+["/blog/"+p[0] for p in POSTS]
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+"".join("<url><loc>"+e(base+p)+"</loc></url>" for p in paths)+"</urlset>"
