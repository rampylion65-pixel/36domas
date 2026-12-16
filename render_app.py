"""Private Ask2Mail frontend, Render Web Service entry point."""
import json
import os
import re
from http.server import ThreadingHTTPServer

from mail_front_core import ADDRESS, UUID, MailService, handler_for


def load_render_config():
    key = os.environ.get("ASK2MAIL_API_KEY", "").strip()
    if not re.fullmatch(r"ak_live_[a-fA-F0-9]{64}", key):
        raise SystemExit("Set ASK2MAIL_API_KEY to your full developer API key in Render Environment.")
    password = os.environ.get("VIEWER_PASSWORD", "")
    if len(password) < 16 or not password.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in password):
        raise SystemExit("Set VIEWER_PASSWORD to a unique 16+ character printable ASCII password (no spaces).")
    try:
        links = json.loads(os.environ.get("ASK2MAIL_WEBSITE_INBOXES", "{}"))
    except ValueError:
        raise SystemExit("ASK2MAIL_WEBSITE_INBOXES must be a valid JSON object.") from None
    if not isinstance(links, dict) or any(not ADDRESS.fullmatch(str(a)) or
                                         not UUID.fullmatch(str(i)) for a, i in links.items()):
        raise SystemExit("Invalid website inbox mapping.")
    return {"api_key": key, "website_inboxes": links,
            "preferred_domain": os.environ.get("PREFERRED_DOMAIN", "happyworkers.autos").strip().lower()}, password


def allowed_hosts():
    # Render supplies its public hostname. Explicitly list any custom domain.
    raw = [os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")]
    raw.extend(os.environ.get("VIEWER_ALLOWED_HOSTS", "").split(","))
    hosts = {v.strip().lower().rstrip(".") for v in raw if v.strip()}
    if not hosts:
        raise SystemExit("Missing RENDER_EXTERNAL_HOSTNAME (or VIEWER_ALLOWED_HOSTS for local testing).")
    if any(not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z0-9-]+|localhost", h) for h in hosts):
        raise SystemExit("Invalid allowed hostname. Enter only hostnames, no https:// or path.")
    return hosts


def run():
    cfg, password = load_render_config()
    hosts = allowed_hosts()
    try:
        port = int(os.environ.get("PORT", "10000"))
        if not 1 <= port <= 65535:
            raise ValueError()
    except ValueError:
        raise SystemExit("Invalid PORT.") from None
    service = MailService(cfg, persist_links=False)
    server = ThreadingHTTPServer(("0.0.0.0", port),
                                 handler_for(service, "original.html", hosts, password, hosted=True))
    print(f"Ask2Mail private viewer listening on port {port}.", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
