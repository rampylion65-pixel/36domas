"""Private/local Ask2Mail viewer. Standard library only; optional pyngrok tunnel."""
import argparse
import base64
import hmac
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.json"
BASE = "https://ask2mail.rampylion65.workers.dev"
ADDRESS = re.compile(r"[a-z0-9._-]{1,32}@[a-z0-9-]+(?:\.[a-z0-9-]+)+\Z")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z", re.I)
POLL = 3.0
MAX_OPEN = 50


class ApiError(Exception):
    def __init__(self, status, message, retry_after=0):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Upstream:
    def __init__(self, key):
        self.key = key
        self.backoff = {}
        self.lock = threading.Lock()

    def call(self, path, method="GET", body=None, web=False, params=None):
        bucket = ("web-" if web else "api-") + ("read" if method == "GET" else "write")
        with self.lock:
            wait = self.backoff.get(bucket, 0) - time.monotonic()
        if wait > 0:
            raise ApiError(429, "Ask2Mail rate limit; retrying automatically.", max(1, int(wait + 0.99)))
        url = BASE + ("/api" if web else "/api/v1") + path
        if params: url += "?" + urlencode(params)
        headers = {"Accept": "application/json", "User-Agent": "Ask2Mail-Private-Viewer/1.0"}
        if not web: headers["Authorization"] = "Bearer " + self.key
        encoded = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            encoded = json.dumps(body).encode()
        req = Request(url, data=encoded, headers=headers, method=method)
        try:
            with build_opener(NoRedirect()).open(req, timeout=12) as res:
                raw = res.read(32 * 1024 * 1024 + 1)
                if len(raw) > 32 * 1024 * 1024:
                    raise ApiError(502, "Inbox response too large.")
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ApiError(502, "Unexpected response from Ask2Mail.")
                return data
        except HTTPError as err:
            if err.code == 429:
                try: delay = max(1, min(3600, int(err.headers.get("Retry-After", "10"))))
                except (TypeError, ValueError): delay = 10
                with self.lock:
                    self.backoff[bucket] = time.monotonic() + delay
                raise ApiError(429, "Ask2Mail rate limit; retrying automatically.", delay) from None
            if err.code in (400, 401, 403, 404, 409):
                # Never echo upstream response bodies or authentication details.
                message = "Check your Ask2Mail developer API key." if not web and err.code in (401,403) else "Ask2Mail rejected the request."
                raise ApiError(err.code, message) from None
            raise ApiError(502, "Ask2Mail is temporarily unavailable.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ApiError(502, "Cannot reach Ask2Mail. Check your connection.") from None


def load_config():
    try: cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise SystemExit("Open config.json and fill your Ask2Mail developer API key.")
    if not isinstance(cfg, dict) or not re.fullmatch(r"ak_live_[a-fA-F0-9]{64}", str(cfg.get("api_key", ""))):
        raise SystemExit("Fill api_key in config.json with your full ak_live_ developer key.")
    links = cfg.setdefault("website_inboxes", {})
    if not isinstance(links, dict) or any(not ADDRESS.fullmatch(str(a)) or not UUID.fullmatch(str(i)) for a, i in links.items()):
        raise SystemExit("Invalid website_inboxes mapping in config.json.")
    return cfg


def save_config(cfg):
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    if os.name != "nt": os.chmod(tmp, 0o600)
    tmp.replace(CONFIG)


def normalize_address(value):
    a = str(value or "").strip().lower()
    if len(a) > 254 or not ADDRESS.fullmatch(a):
        raise ApiError(400, "Enter a valid username and authorized domain.")
    return a


def normalize_msg(m):
    if not isinstance(m, dict) or not UUID.fullmatch(str(m.get("id", ""))):
        return None
    stamp = m.get("receivedAt", m.get("received_at", 0))
    try:
        stamp = int(stamp)
        date = datetime.fromtimestamp(stamp / 1000, tz=timezone.utc).strftime("%d %b %H:%M:%S UTC")
    except (ValueError, OverflowError, OSError, TypeError):
        stamp, date = 0, "Unknown time"
    return {"id": m["id"], "from": str(m.get("from") or m.get("sender") or "Unknown")[:500],
            "subject": str(m.get("subject") or "(No subject)")[:998], "date": date, "receivedAt": stamp,
            "text": str(m.get("text") or m.get("body") or "")[:100000],
            "html": str(m.get("html") or "")[:600000]}


def summary(m):
    return {k: m[k] for k in ("id", "from", "subject", "date", "receivedAt")}


class MailService:
    def __init__(self, cfg, upstream=None, *, persist_links=True):
        self.cfg = cfg
        self.persist_links = persist_links
        self.api = upstream or Upstream(cfg["api_key"])
        self.lock = threading.RLock()
        self.poll_lock = threading.Lock()
        self.domains_cache = []
        self.domain_at = 0
        self.owned = {}
        self.owned_at = 0
        self.opened = {}
        # Initial per-inbox reads include history; feed then catches new arrivals.
        self.cursor = (max(0, int(time.time()*1000) - 15000), "")
        self.feed_due = 0
        self.feed_error = ""

    def domains(self, refresh=False):
        with self.lock:
            if refresh or not self.domains_cache or time.monotonic() - self.domain_at > 60:
                data = self.api.call("/domains")
                domains = data.get("domains")
                if not isinstance(domains, list):
                    raise ApiError(502, "Invalid domain response.")
                self.domains_cache = list(dict.fromkeys(d for d in domains if isinstance(d, str) and ADDRESS.fullmatch("a@" + d)))
                self.domain_at = time.monotonic()
            return list(self.domains_cache)

    def owned_inboxes(self, refresh=False):
        if refresh or not self.owned_at or time.monotonic() - self.owned_at > 60:
            rows = self.api.call("/inboxes").get("inboxes", [])
            if not isinstance(rows, list): raise ApiError(502, "Invalid inbox list.")
            self.owned = {x["address"].lower(): x for x in rows if isinstance(x,dict)
                          and isinstance(x.get("address"),str) and UUID.fullmatch(str(x.get("id","")))}
            self.owned_at = time.monotonic()
        return self.owned

    def _web_data(self, address, inbox_id):
        data = self.api.call("/inboxes/" + inbox_id, web=True)
        if data.get("address") != address or data.get("access") not in ("owner", "public-read"):
            raise ApiError(403, "This website access ID does not belong to the requested inbox.")
        return data

    def _put(self, address, inbox_id, kind, rows, expires_at=0):
        messages = {}
        for row in rows:
            msg = normalize_msg(row)
            if msg:
                # Keep only summaries in memory. Bodies are fetched for the
                # selected email, preventing unbounded multi-inbox HTML caches.
                msg["text"] = msg["html"] = ""
                messages[msg["id"]] = msg
        if len(self.opened) >= MAX_OPEN and address not in self.opened:
            oldest = min(self.opened, key=lambda k: self.opened[k]["used"])
            self.opened.pop(oldest)
        self.opened[address] = {"id": inbox_id, "kind":kind, "messages":messages, "expiresAt": expires_at,
                                "used":time.monotonic(), "next":time.monotonic()+POLL, "error":""}
        return self.snapshot(address)

    def _remember_web(self, address, inbox_id):
        links = self.cfg["website_inboxes"]
        prev = links.get(address)
        links[address] = inbox_id
        if not self.persist_links: return
        try: save_config(self.cfg)
        except OSError:
            if prev is None: links.pop(address, None)
            else: links[address] = prev
            # The current session remains authorized even if saving failed.

    def open(self, address, password="", create=True):
        address = normalize_address(address)
        domain = address.rsplit("@",1)[1]
        with self.lock:
            if domain not in self.domains():
                # Newly verified domains can become available without restart.
                if domain not in self.domains(refresh=True):
                    raise ApiError(403, "This domain is not enabled for your API key.")
            owned = self.owned_inboxes()
            info = owned.get(address)
            if info:
                try:
                    data = self.api.call("/inboxes/"+info["id"])
                    if data.get("address") != address:
                        raise ApiError(403, "Inbox address mismatch.")
                    return self._put(address,info["id"],"api",data.get("messages",[]),data.get("expiresAt",0))
                except ApiError as e:
                    if e.status != 404: raise
                    self.owned.pop(address,None)
            link = self.cfg["website_inboxes"].get(address)
            if link:
                try:
                    data = self._web_data(address,link)
                    return self._put(address,link,"web",data.get("messages",[]),data.get("expiresAt",0))
                except ApiError as e:
                    if e.status not in (403,404): raise
            # A public-read restore explicitly opted in by the owner, or a correct
            # password for a protected website inbox, is permitted. No admin DB access.
            try:
                data = self.api.call("/restore","POST",web=True,body={"address":address,"password":password})
            except ApiError as e:
                if e.status == 401:
                    raise ApiError(401,"This inbox requires its correct restore password.") from None
                if e.status in (400,403):
                    raise ApiError(403,"This inbox is private. Use its existing owner link or enable password-free restore in the original owner browser.") from None
                if e.status != 404: raise
            else:
                inbox_id = data.get("id","")
                if (data.get("address") != address or not UUID.fullmatch(str(inbox_id))
                    or (data.get("access") != "public-read" and not (password and data.get("access") == "owner"))):
                    raise ApiError(403,"The restore response did not grant authorized access.")
                self._remember_web(address,inbox_id)
                return self._put(address,inbox_id,"web",data.get("messages",[]),data.get("expiresAt",0))
            if not create: raise ApiError(404,"Inbox no longer exists or has expired.")
            username,domain = address.split("@")
            try:
                info = self.api.call("/inboxes","POST",body={"username":username,"domain":domain})
            except ApiError as e:
                if e.status != 409: raise
                # Another client may have created it. Re-check API ownership once.
                found = self.owned_inboxes(refresh=True).get(address)
                if not found:
                    raise ApiError(409,"Address is reserved, expired or owned elsewhere; no changes made.") from None
                info = self.api.call("/inboxes/"+found["id"])
            if info.get("address") != address or not UUID.fullmatch(str(info.get("id",""))):
                raise ApiError(502,"Unexpected inbox creation response.")
            self.owned[address]=info
            return self._put(address,info["id"],"api",info.get("messages",[]),info.get("expiresAt",0))

    def snapshot(self,address):
        row=self.opened.get(address)
        if not row: return {"address":address,"messages":[],"error":"Open this inbox first."}
        row["used"]=time.monotonic()
        return {"address":address,"messages":[summary(m) for m in sorted(row["messages"].values(),key=lambda m:(m["receivedAt"],m["id"]),reverse=True)],
                "error":row["error"],"kind":row["kind"],"expiresAt":row["expiresAt"]}

    def _poll_api(self):
        if time.monotonic() < self.feed_due: return
        self.feed_due=time.monotonic()+POLL
        try:
            # One cursor feed for every active API-owned inbox, not one read per row.
            for _ in range(4):
                since,after=self.cursor
                page=self.api.call("/messages",params={"since":since,"afterId":after})
                for item in page.get("messages",[]):
                    if not isinstance(item,dict): continue
                    row=self.opened.get(item.get("address"))
                    if not row or row["kind"]!="api" or item.get("inboxId")!=row["id"]: continue
                    msg=normalize_msg(item)
                    if msg:
                        old=row["messages"].get(msg["id"])
                        if old: msg.update({"text":old["text"],"html":old["html"]})
                        row["messages"][msg["id"]]=msg
                        if len(row["messages"])>500:
                            row["messages"].pop(min(row["messages"],key=lambda k:row["messages"][k]["receivedAt"]))
                nxt=page.get("nextCursor",{})
                next_cursor=(int(nxt.get("since",since)),str(nxt.get("afterId",after)))
                if next_cursor>self.cursor: self.cursor=next_cursor
                elif page.get("hasMore"): raise ApiError(502,"Invalid message cursor.")
                if not page.get("hasMore"): break
            self.feed_error=""
        except ApiError as e:
            self.feed_error=str(e)
            self.feed_due=time.monotonic()+max(POLL,e.retry_after)

    def _poll_web(self,address,inbox_id):
        try: return address,inbox_id,self._web_data(address,inbox_id),None
        except ApiError as e: return address,inbox_id,None,e

    def poll(self,addresses):
        addresses=list(dict.fromkeys(normalize_address(a) for a in addresses))[:6]
        # A single polling request for all visible inboxes; if another tab is
        # polling, return its current snapshot instead of making duplicate reads.
        if self.poll_lock.acquire(blocking=False):
            try:
                with self.lock:
                    if any(a in self.opened and self.opened[a]["kind"]=="api" for a in addresses):
                        self._poll_api()
                    jobs=[]
                    for address in addresses:
                        row=self.opened.get(address)
                        if not row: continue
                        if row["expiresAt"] and row["expiresAt"] <= time.time()*1000:
                            row["messages"].clear();row["error"]="Inbox expired.";continue
                        if row["kind"]=="web" and time.monotonic()>=row["next"]:
                            row["next"]=time.monotonic()+POLL
                            jobs.append((address,row["id"]))
                    if jobs:
                        with ThreadPoolExecutor(max_workers=5) as pool:
                            results=list(pool.map(lambda job:self._poll_web(*job),jobs))
                        for address,inbox_id,data,error in results:
                            row=self.opened.get(address)
                            if not row or row["id"] != inbox_id: continue
                            if error:
                                row["error"]=str(error)
                                row["next"]=time.monotonic()+max(POLL,error.retry_after)
                                if error.status in (403,404): row["messages"].clear(); row["error"]="Website access ended or expired. Restore it again."
                            else:
                                self._put(address,inbox_id,"web",data.get("messages",[]),data.get("expiresAt",0))
            finally: self.poll_lock.release()
        with self.lock:
            return {"inboxes":{a:self.snapshot(a) for a in addresses},"error":self.feed_error,
                    "updatedAt":int(time.time()*1000)}

    def message(self,address,msg_id,archive=False):
        address=normalize_address(address)
        if not UUID.fullmatch(str(msg_id)): raise ApiError(400,"Invalid message ID.")
        with self.lock:
            row=self.opened.get(address)
            if not row or msg_id not in row["messages"] or row["error"] and row["kind"]=="web":
                raise ApiError(404,"Message not found in this open inbox.")
            if row["expiresAt"] and row["expiresAt"]<=time.time()*1000:
                raise ApiError(404,"Inbox expired.")
            msg=row["messages"][msg_id]
            if row["kind"]=="api":
                # A summary event contains no body. Verify both message and inbox ID.
                data=self.api.call("/messages/"+msg_id)
                if data.get("inboxId")!=row["id"] or data.get("id")!=msg_id:
                    raise ApiError(403,"Message does not belong to this inbox.")
                full=normalize_msg(data)
                if not full: raise ApiError(502,"Invalid message response.")
                msg=full
            else:
                # Check revocation before returning a cached private/read-only message.
                data=self._web_data(address,row["id"])
                rows=data.get("messages",[])
                raw=next((r for r in rows if isinstance(r,dict) and r.get("id")==msg_id),None)
                self._put(address,row["id"],"web",rows,data.get("expiresAt",0))
                msg=normalize_msg(raw)
                if not msg: raise ApiError(404,"Message no longer exists.")
            if archive:
                try:
                    folder=ROOT/"received_emails";folder.mkdir(exist_ok=True)
                    file=folder/(address.replace("@","_at_")+"_"+msg_id+".json")
                    with file.open("x",encoding="utf-8") as f: json.dump(msg,f,indent=2,ensure_ascii=False)
                except FileExistsError: pass
                except OSError: pass
            return msg


def handler_for(service,html_file,allowed_hosts,password,*,hosted=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass  # Do not log addresses, passwords or messages.
        def send(self,status,body,content_type="application/json; charset=utf-8",extra=None):
            if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
            for key,value in (extra or {}).items():self.send_header(key,value)
            self.end_headers()
            self.wfile.write(body)
        def authorized(self):
            try: host=urlsplit("//"+self.headers.get("Host","")).hostname
            except ValueError:
                self.send(400,{"error":"Invalid host."});return False
            if host not in allowed_hosts:
                self.send(403,{"error":"Host not allowed."});return False
            if password:
                auth=self.headers.get("Authorization","")
                expected="Basic "+base64.b64encode(("admin:"+password).encode()).decode()
                if not hmac.compare_digest(auth.encode(),expected.encode()):
                    self.send(401,{"error":"Private viewer login required."},extra={"WWW-Authenticate":'Basic realm="Ask2Mail Private Viewer", charset="UTF-8"'});return False
            return True
        def do_HEAD(self):
            if hosted and urlsplit(self.path).path=="/healthz":
                self.send_response(200);self.send_header("Content-Length","0");self.end_headers();return
            self.send_response(405);self.send_header("Content-Length","0");self.end_headers()
        def do_GET(self):
            p=urlsplit(self.path).path
            if hosted and p=="/healthz":
                self.send(200,{"status":"ok"});return
            if not self.authorized():return
            try:
                if p=="/" or (hosted and p=="/lite"):
                    page="lite.html" if p=="/lite" else html_file
                    self.send(200,(ROOT/page).read_bytes(),"text/html; charset=utf-8")
                elif p in ("/viewer.js","/lite.js","/common.js"):
                    self.send(200,(ROOT/p[1:]).read_bytes(),"application/javascript; charset=utf-8")
                elif p=="/api/domains":
                    self.send(200,{"domains":service.domains(),"preferred":service.cfg.get("preferred_domain","happyworkers.autos")})
                else:self.send(404,{"error":"Not found."})
            except ApiError as e:self.send(e.status,{"error":str(e),"retryAfter":e.retry_after})
            except Exception:self.send(500,{"error":"Viewer error. Retry or restart."})
        def do_POST(self):
            if not self.authorized():return
            # Browser-only same-site JSON requests prevent drive-by cross-site inbox opens.
            if self.headers.get("X-Ask2Mail-Client")!="1":
                self.send(403,{"error":"Request not allowed."});return
            origin=self.headers.get("Origin")
            if origin and origin not in ("http://"+self.headers.get("Host",""),"https://"+self.headers.get("Host","")):
                self.send(403,{"error":"Request origin not allowed."});return
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=16384: raise ApiError(400,"Invalid request.")
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise ApiError(400,"Invalid request.")
                path=urlsplit(self.path).path
                if path=="/api/open":
                    self.send(200,service.open(data.get("address"),str(data.get("password") or "")[:256],data.get("create",True) is True))
                elif path=="/api/poll":
                    addresses=data.get("addresses")
                    if not isinstance(addresses,list) or len(addresses)>6:raise ApiError(400,"Invalid inbox list.")
                    self.send(200,service.poll(addresses))
                elif path=="/api/message":
                    self.send(200,service.message(data.get("address"),data.get("id"),archive=not hosted and html_file=="original.html"))
                else:self.send(404,{"error":"Not found."})
            except ApiError as e:
                self.send(e.status,{"error":str(e),"retryAfter":e.retry_after})
            except (ValueError,TypeError):
                self.send(400,{"error":"Invalid request."})
            except Exception:self.send(500,{"error":"Viewer error. Retry or restart."})
    return Handler


def run(html_file):
    parser=argparse.ArgumentParser(description="Ask2Mail private inbox viewer")
    parser.add_argument("--port",type=int,default=5000)
    parser.add_argument("--ngrok",action="store_true",help="Optional authenticated HTTPS tunnel (requires pyngrok and web_password)")
    args=parser.parse_args()
    cfg=load_config()
    password=str(cfg.get("web_password",""))
    hosts={"localhost","127.0.0.1"}
    service=MailService(cfg)
    server=ThreadingHTTPServer(("127.0.0.1",args.port),handler_for(service,html_file,hosts,password))
    tunnel=None
    if args.ngrok:
        if len(password)<12:
            server.server_close()
            raise SystemExit("For a public tunnel, set a strong web_password (at least 12 characters) in config.json first.")
        try:
            from pyngrok import ngrok
            # Use your own existing ngrok configuration or NGROK_AUTHTOKEN.
            if os.environ.get("NGROK_AUTHTOKEN"): ngrok.set_auth_token(os.environ["NGROK_AUTHTOKEN"])
            tunnel=ngrok.connect(args.port,"http",bind_tls=True)
            public=str(tunnel.public_url)
            if not public.startswith("https://"):
                ngrok.disconnect(public);raise RuntimeError("TLS required")
            hosts.add(urlsplit(public).hostname)
            print("Authenticated HTTPS link:",public,"(username: admin)")
        except Exception:
            server.server_close()
            raise SystemExit("Could not start secure ngrok tunnel. Check pyngrok/ngrok configuration.")
    print(f"Ask2Mail viewer: http://127.0.0.1:{args.port} | 3-second live updates")
    try:server.serve_forever()
    except KeyboardInterrupt:print("\nStopped.")
    finally:
        server.server_close()
        if tunnel:
            try:ngrok.disconnect(tunnel.public_url)
            except Exception:pass
