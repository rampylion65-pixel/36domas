"""NigasMail: public session-scoped temporary mail and private owner viewer."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from http.cookies import SimpleCookie, CookieError
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from mail_front_core import ADDRESS, UUID, MailService, Upstream, ApiError, handler_for
import site_views as views

ROOT = Path(__file__).resolve().parent
OWNER_COOKIE = "__Host-nm_owner"
INBOX_COOKIE = "__Host-nm_inbox"
DAY = 86400
PUBLIC_ROUTES = {"/assets/site.css": ("assets/site.css","text/css; charset=utf-8"),
                 "/assets/site.js": ("assets/site.js","application/javascript; charset=utf-8"),
                 "/assets/public-mail.js": ("assets/public-mail.js","application/javascript; charset=utf-8"),
                 "/assets/mail-preview.js": ("assets/mail-preview.js","application/javascript; charset=utf-8"),
                 "/assets/mail-preview.css": ("assets/mail-preview.css","text/css; charset=utf-8"),
                 "/favicon.ico": ("assets/favicon.ico","image/x-icon")}


def load_render_config():
    key = os.environ.get("ASK2MAIL_API_KEY", "").strip()
    if not re.fullmatch(r"ak_live_[a-fA-F0-9]{64}", key):
        raise SystemExit("Set ASK2MAIL_API_KEY to your full developer API key in Render Environment.")
    password = os.environ.get("VIEWER_PASSWORD", "")
    if len(password) < 16 or not password.isascii() or any(ord(c)<33 or ord(c)>126 for c in password):
        raise SystemExit("Set VIEWER_PASSWORD to a strong unique 16+ character ASCII password, no spaces.")
    try:
        links = json.loads(os.environ.get("ASK2MAIL_WEBSITE_INBOXES", "{}"))
    except ValueError:
        raise SystemExit("ASK2MAIL_WEBSITE_INBOXES must be a JSON object.") from None
    if not isinstance(links,dict) or any(not ADDRESS.fullmatch(str(a)) or not UUID.fullmatch(str(i)) for a,i in links.items()):
        raise SystemExit("Invalid website inbox mapping.")
    cfg={"api_key":key,"website_inboxes":links,"preferred_domain":os.environ.get("PREFERRED_DOMAIN","happyworkers.autos").strip().lower()}
    return cfg,password


def site_settings():
    base=os.environ.get("PUBLIC_SITE_URL","https://nigasmail.com").strip().rstrip("/")
    url=urlsplit(base)
    if url.scheme!="https" or not url.hostname or url.path or url.query or url.fragment or url.username or url.password or url.port:
        raise SystemExit("PUBLIC_SITE_URL must be an HTTPS origin, e.g. https://nigasmail.com")
    hosts={url.hostname.lower(),"www."+url.hostname.lower().removeprefix("www.")}
    hosts.update(v.strip().lower().rstrip(".") for v in
                 [os.environ.get("RENDER_EXTERNAL_HOSTNAME",""),*os.environ.get("VIEWER_ALLOWED_HOSTS","").split(",")] if v.strip())
    if any(not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z0-9-]+|localhost",h) for h in hosts):
        raise SystemExit("Invalid hostname in VIEWER_ALLOWED_HOSTS.")
    return base,hosts


def b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

def unb64(s):
    return base64.urlsafe_b64decode(s + "="*((-len(s))%4))


class Signer:
    """Signed, expiring browser capabilities; distinct purposes prevent cross-use."""
    def __init__(self,key,password):
        salt=os.environ.get("SESSION_SECRET","")
        self.key=hashlib.sha256(b"NigasMail/session/v1\0"+key.encode()+b"\0"+password.encode()+b"\0"+salt.encode()).digest()

    def sign(self,purpose,data,seconds):
        val={**data,"exp":int(time.time())+int(seconds),"nonce":secrets.token_urlsafe(16)}
        payload=b64(json.dumps(val,separators=(",",":"),ensure_ascii=True).encode())
        sig=b64(hmac.digest(self.key,(purpose+"."+payload).encode(),"sha256"))
        return payload+"."+sig

    def verify(self,purpose,token):
        try:
            if not isinstance(token,str) or len(token)>1600:
                return None
            payload,sig=token.split(".")
            expected=b64(hmac.digest(self.key,(purpose+"."+payload).encode(),"sha256"))
            if not hmac.compare_digest(sig.encode("ascii"),expected.encode("ascii")):
                return None
            data=json.loads(unb64(payload))
            if not isinstance(data,dict) or type(data.get("exp")) is not int or data["exp"]<=time.time():
                return None
            return data
        except (ValueError,TypeError,UnicodeError):
            return None


class Window:
    def __init__(self,limit,seconds):
        self.limit,self.seconds=limit,seconds
        self.events=deque()
        self.lock=threading.Lock()
    def take(self):
        now=time.monotonic()
        with self.lock:
            while self.events and now-self.events[0]>=self.seconds: self.events.popleft()
            if len(self.events)>=self.limit:
                return max(1,int(self.seconds-(now-self.events[0])+1))
            self.events.append(now)
            return 0


class PublicQuota:
    """Limit anonymous traffic on the shared API key. No public web/restore calls."""
    def __init__(self,api,shared_windows,shared_public):
        self.api=api
        self.reads,self.creates=shared_windows
        self.shared_public=shared_public
    def call(self,path,method="GET",body=None,web=False,params=None):
        if web or (method=="POST" and path!="/inboxes") or method not in ("GET","POST") or (
            method=="GET" and not (path in ("/domains","/messages") or
                                    re.fullmatch(r"/(?:inboxes|messages)/[a-fA-F0-9-]{36}",path))):
            raise ApiError(403,"Public API operation not permitted.")
        wait=(self.reads if method=="GET" else self.creates).take()
        if wait:
            raise ApiError(429,"Public mail service is busy; retry shortly.",wait)
        target=("/nigasmail"+path) if self.shared_public and path!="/domains" else path
        return self.api.call(target,method,body,web=False,params=params)


class PublicMail:
    def __init__(self,cfg,api,shared_windows,shared_public):
        self.shared_public=shared_public
        self.service=MailService({**cfg,"website_inboxes":{}},PublicQuota(api,shared_windows,shared_public),persist_links=False)
        self.api=self.service.api

    def domains(self):
        return self.service.domains()

    def create(self,domain,username):
        if not isinstance(domain,str) or domain not in self.domains():
            raise ApiError(400,"Select an available email domain.")
        if not isinstance(username,str):
            raise ApiError(400,"Invalid username.")
        username=username.strip().lower()
        random=not username
        if not random and not re.fullmatch(r"[a-z0-9._-]{1,32}",username):
            raise ApiError(400,"Use 1–32 letters, digits, dots, dashes or underscores.")
        if not self.shared_public:
            raise ApiError(403,"Legacy inbox creation is disabled.")
        # Dedicated Worker route may reopen only explicitly shared inboxes.
        for _ in range(3 if random else 1):
            if random: username="mail"+secrets.token_hex(6)
            address=username+"@"+domain
            try:
                data=self.api.call("/inboxes","POST",{"username":username,"domain":domain,"public":True})
                break
            except ApiError as err:
                if err.status!=409: raise
                if not random:raise ApiError(409,"This address was not created as a shared NigasMail inbox. Choose another username.") from None
        else:
            raise ApiError(409,"Could not choose a free address. Try again.")
        cap=self.validate_created(data,address)
        cap["p"]=1
        with self.service.lock:
            inbox=self.service._put(address,cap["i"],"api",data.get("messages",[]),cap["end"])
        return cap,inbox

    def validate_created(self,data,address):
        if not isinstance(data,dict) or data.get("address")!=address or not UUID.fullmatch(str(data.get("id",""))):
            raise ApiError(502,"Unexpected mailbox response.")
        if self.shared_public and data.get("public") is not True:
            raise ApiError(403,"Mailbox not explicitly shared.")
        if data.get("persistent") is True and data.get("expiresAt") is None:
            # The signed display session lasts one week. Public addresses
            # can be reopened by name through the dedicated public endpoint.
            expiration=int(time.time()*1000)+7*DAY*1000
        else:
            try: expiration=int(data["expiresAt"])
            except (KeyError,ValueError,TypeError):raise ApiError(502,"Missing valid inbox expiry.") from None
        if expiration<=time.time()*1000:
            raise ApiError(404,"Inbox expired.")
        return {"a":address,"i":data["id"],"end":expiration}

    def ensure(self,cap):
        if not cap:
            raise ApiError(401,"Create a temporary email first.")
        a,i,end=cap.get("a"),cap.get("i"),cap.get("end")
        if not isinstance(a,str) or not ADDRESS.fullmatch(a) or not isinstance(i,str) or not UUID.fullmatch(i) or type(end) is not int or end<=time.time()*1000:
            raise ApiError(404,"Inbox session expired.")
        with self.service.lock:
            cached=self.service.opened.get(a)
            if cached and cached["id"]==i and cached["kind"]=="api":
                return a
            # A restart or cache eviction can be restored only by the signed
            # browser capability, never by username/address supplied by callers.
            data=self.api.call("/inboxes/"+i)
            verified=self.validate_created(data,a)
            if verified["i"]!=i:
                raise ApiError(403,"Inbox access mismatch.")
            self.service._put(a,i,"api",data.get("messages",[]),min(end,verified["end"]))
        return a

    def inbox(self,cap):
        with self.service.lock:
            address=self.ensure(cap)
            data=self.service.poll([address])
            snap=data["inboxes"].get(address)
            if not snap or self.service.opened.get(address,{}).get("id")!=cap["i"]:
                raise ApiError(404,"Open an inbox first.")
            if self.shared_public:
                cutoff=int(time.time()*1000)-20*DAY*1000
                snap["messages"]=[row for row in snap.get("messages",[]) if row.get("receivedAt",0)>cutoff]
            return {"inbox":snap,"error":data.get("error") or snap.get("error") or ""}

    def message(self,cap,message_id):
        with self.service.lock:
            address=self.ensure(cap)
            return self.service.message(address,message_id,archive=False)


def handler_factory(cfg,password,base,hosts,*,upstream=None):
    shared=upstream or Upstream(cfg["api_key"])
    public_windows=(Window(85,60),Window(12,60))
    public=PublicMail(cfg,shared,public_windows,True)
    legacy=PublicMail(cfg,shared,public_windows,False)
    # Preserve legacy signed sessions without ever opening private addresses by name.
    def selected_service(cap):
        return public if cap and cap.get("p")==1 else legacy
    owner=MailService(cfg,upstream=shared,persist_links=False)
    signer=Signer(cfg["api_key"],password)
    login_limit=Window(12,60)
    Parent=handler_for(owner,"original.html",hosts,password,hosted=True)

    class Handler(Parent):
        def setup(self):
            super().setup()
            self.connection.settimeout(25)
        def path_only(self):
            try:return urlsplit(self.path).path
            except ValueError:return "/invalid"
        def host_ok(self):
            try: host=urlsplit("//"+self.headers.get("Host","")).hostname
            except ValueError: host=None
            return host in hosts
        def cookie(self,name):
            try:
                cookies=SimpleCookie()
                cookies.load(self.headers.get("Cookie","")[:8000])
                return cookies[name].value if name in cookies else ""
            except (CookieError,ValueError):return ""
        def cookie_header(self,name,value,seconds):
            # Host-only, HTTPS, inaccessible to JavaScript.
            return f"{name}={value}; Path=/; Max-Age={max(0,int(seconds))}; Secure; HttpOnly; SameSite=Lax"
        def owner_session(self):
            return bool(signer.verify("owner",self.cookie(OWNER_COOKIE)))
        def capability(self):
            return signer.verify("inbox",self.cookie(INBOX_COOKIE))
        def authorized(self):
            # Override Basic authentication from the original viewer.
            if not self.host_ok():
                self.send(403,{"error":"Host not allowed."});return False
            if not self.owner_session():
                self.send(401,{"error":"Owner session expired. Sign in at /owner."});return False
            return True
        def origin_ok(self):
            origin=self.headers.get("Origin")
            fetchsite=self.headers.get("Sec-Fetch-Site")
            if fetchsite in ("cross-site","same-site"):return False
            if origin and origin!="https://"+self.headers.get("Host","") and not (
                os.environ.get("NIGASMAIL_LOCAL_TEST")=="1" and origin=="http://"+self.headers.get("Host","")):
                return False
            return True
        def send(self,status,body,content_type="application/json; charset=utf-8",extra=None):
            if isinstance(body,str):body=body.encode("utf-8")
            elif not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode("utf-8")
            p=self.path_only()
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store" if p not in PUBLIC_ROUTES else "public, max-age=300")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","same-origin" if p.startswith("/owner") else "no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Strict-Transport-Security","max-age=31536000")
            self.send_header("Permissions-Policy","camera=(), microphone=(), geolocation=()")
            if p.startswith(("/owner","/api/","/public-api/")) or p=="/healthz":
                self.send_header("X-Robots-Tag","noindex, nofollow")
            # Only the retained owner frontend needs inline handlers/styles.
            script="'self' 'unsafe-inline'" if p.startswith("/owner") else "'self'"
            style="'self' 'unsafe-inline' https://fonts.googleapis.com" if p.startswith("/owner") else "'self'"
            self.send_header("Content-Security-Policy",f"default-src 'self'; script-src {script}; style-src {style}; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
            for k,v in (extra or {}).items():self.send_header(k,v)
            self.end_headers()
            if self.command!="HEAD":
                try:self.wfile.write(body)
                except (BrokenPipeError,ConnectionResetError):pass
        def page(self,content,status=200,extra=None):
            self.send(status,content,"text/html; charset=utf-8",extra)
        def redirect(self,path,extra=None):
            self.send(303,b"","text/plain; charset=utf-8",{"Location":path,**(extra or {})})
        def read_body(self,limit=16384):
            try:length=int(self.headers.get("Content-Length","0"))
            except ValueError:raise ApiError(400,"Invalid request size.") from None
            if not 0<length<=limit:raise ApiError(400,"Invalid request size.")
            return self.rfile.read(length)
        def read_json(self):
            if self.headers.get("X-NigasMail-Client")!="1" or "application/json" not in self.headers.get("Content-Type","") or not self.origin_ok():
                raise ApiError(403,"Request not allowed.")
            try:data=json.loads(self.read_body())
            except (ValueError,TypeError):raise ApiError(400,"Invalid JSON.") from None
            if not isinstance(data,dict):raise ApiError(400,"Invalid request.")
            return data
        def fail(self,err):
            retry=getattr(err,"retry_after",0)
            self.send(err.status,{"error":str(err),"retryAfter":retry},extra={"Retry-After":str(retry)} if retry else None)
        def do_HEAD(self):self.do_GET()
        def do_GET(self):
            p=self.path_only()
            if p=="/healthz":
                self.send(200,{"status":"ok"});return
            if not self.host_ok():
                self.send(403,{"error":"Host not allowed."});return
            try:
                if p in PUBLIC_ROUTES:
                    file,mime=PUBLIC_ROUTES[p];self.send(200,(ROOT/file).read_bytes(),mime);return
                if p=="/robots.txt":
                    self.send(200,"User-agent: *\nAllow: /\nDisallow: /owner\nDisallow: /api/\nDisallow: /public-api/\nDisallow: /healthz\nSitemap: "+base+"/sitemap.xml\n","text/plain; charset=utf-8");return
                if p=="/sitemap.xml":
                    self.send(200,views.sitemap(base),"application/xml; charset=utf-8");return
                if p=="/":self.page(views.home(base));return
                if p=="/blog":self.page(views.blog(base));return
                if p.startswith("/blog/") and p[6:] in views.POST_BY_SLUG:
                    self.page(views.article(base,views.POST_BY_SLUG[p[6:]]));return
                if p=="/founder":self.page(views.founder(base));return
                if p[1:] in views.LEGAL and p.startswith("/"):
                    self.page(views.legal(base,p[1:]));return
                if p=="/public-api/domains":
                    self.send(200,{"domains":public.domains(),"preferred":cfg.get("preferred_domain")});return
                if p=="/public-api/inbox":
                    cap=self.capability()
                    if not cap:self.send(200,{"inbox":None});return
                    try:self.send(200,selected_service(cap).inbox(cap))
                    except ApiError as err:
                        if err.status in (401,404):self.send(200,{"inbox":None,"error":"Inbox expired or unavailable."},extra={"Set-Cookie":self.cookie_header(INBOX_COOKIE,"",0)})
                        else:raise
                    return
                if p=="/owner/login":
                    if self.owner_session():self.redirect("/owner");return
                    self.page(views.owner_login(base));return
                if p in ("/owner","/owner/lite"):
                    if not self.owner_session():self.redirect("/owner/login");return
                    self.page((ROOT/("lite.html" if p.endswith("/lite") else "original.html")).read_bytes());return
                if p in ("/common.js","/viewer.js","/lite.js","/api/domains"):
                    return super().do_GET()
                self.page(views.not_found(base),404)
            except ApiError as err:self.fail(err)
            except (OSError,ValueError,TypeError):self.send(500,{"error":"Service error. Try again."})
        def do_POST(self):
            p=self.path_only()
            if not self.host_ok():
                self.send(403,{"error":"Host not allowed."});return
            try:
                if p=="/owner/login":
                    if not self.origin_ok():raise ApiError(403,"Request origin not allowed.")
                    wait=login_limit.take()
                    if wait:
                        self.page(views.owner_login(base,"Too many attempts. Wait a minute."),429,{"Retry-After":str(wait)});return
                    form=parse_qs(self.read_body(4096).decode("utf-8"),keep_blank_values=True,max_num_fields=4)
                    submitted=form.get("password",[""])[0]
                    if not hmac.compare_digest(submitted.encode(),password.encode()):
                        self.page(views.owner_login(base,"Incorrect owner password."),401);return
                    age=30*DAY if form.get("remember")==["1"] else DAY
                    self.redirect("/owner",{"Set-Cookie":self.cookie_header(OWNER_COOKIE,signer.sign("owner",{},age),age)});return
                if p=="/owner/logout":
                    if not self.origin_ok():raise ApiError(403,"Request origin not allowed.")
                    self.redirect("/",{"Set-Cookie":self.cookie_header(OWNER_COOKIE,"",0)});return
                # Only the owner-authenticated legacy API is reachable here.
                if p.startswith("/api/"):
                    if not self.origin_ok():raise ApiError(403,"Request origin not allowed.")
                    return super().do_POST()
                if not p.startswith("/public-api/"):
                    self.send(404,{"error":"Not found."});return
                data=self.read_json()
                if p=="/public-api/create":
                    if data.get("public") is not True:
                        raise ApiError(400,"Use the Create / open public email button and read the public-inbox notice.")
                    cap,inbox=public.create(data.get("domain"),data.get("username",""))
                    age=min(7*DAY,max(1,int(cap["end"]/1000-time.time())))
                    token=signer.sign("inbox",cap,age)
                    self.send(201,{"inbox":inbox},extra={"Set-Cookie":self.cookie_header(INBOX_COOKIE,token,age)});return
                if p=="/public-api/message":
                    cap=self.capability()
                    self.send(200,{"message":selected_service(cap).message(cap,data.get("id",""))});return
                if p=="/public-api/clear":
                    self.send(200,{"ok":True},extra={"Set-Cookie":self.cookie_header(INBOX_COOKIE,"",0)});return
                self.send(404,{"error":"Not found."})
            except ApiError as err:self.fail(err)
            except (ValueError,TypeError,UnicodeError):self.send(400,{"error":"Invalid request."})
            except OSError:self.send(502,{"error":"Mail service unavailable. Try again."})
    return Handler


def run():
    cfg,password=load_render_config()
    base,hosts=site_settings()
    try:
        port=int(os.environ.get("PORT","10000"))
        if not 1<=port<=65535:raise ValueError()
    except ValueError:raise SystemExit("Invalid PORT.") from None
    server=ThreadingHTTPServer(("0.0.0.0",port),handler_factory(cfg,password,base,hosts))
    print(f"NigasMail listening on port {port}.",flush=True)
    try:server.serve_forever()
    finally:server.server_close()


if __name__=="__main__":run()
