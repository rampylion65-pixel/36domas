ASK2MAIL PRIVATE MAIL FRONT — RENDER READY

Your original single/multi (5-row) and lite viewers are included.
Both load EVERY currently authorized domain directly from Ask2Mail API.
No hardcoded domain list and no Catchmail API. The actual domain count
is displayed in the status area. Newly activated domains appear after
refreshing the page (the backend may cache domain list for 60 seconds).

DEPLOY ON RENDER — FREE WEB SERVICE
1. Extract this ZIP. Create a private GitHub repository and upload the
   files INSIDE the extracted folder, including render_app.py and
   requirements.txt, at the repository root. Do not upload any filled
   config.json, credentials, access IDs or received_emails archive.
2. Render Dashboard -> New -> Web Service -> connect your GitHub repo.
   Runtime: Python 3
   Instance: Free
   Build Command: python -m pip install -r requirements.txt
   Start Command: python render_app.py
   Health Check Path: /healthz
   (Alternatively choose New -> Blueprint to use render.yaml.)
3. In Environment, add:
      ASK2MAIL_API_KEY  = your full ak_live_... developer API key
      VIEWER_PASSWORD   = a NEW strong, unique random password (16+ chars)
   Never use API_ADMIN_SECRET. Do not commit these values to GitHub.
   Optional PREFERRED_DOMAIN = happyworkers.autos (or any authorized domain).
4. Deploy. Open your HTTPS *.onrender.com URL.
   Browser private viewer login: username admin, password VIEWER_PASSWORD.
   Main viewer: /
   Lite viewer: /lite
5. Open an inbox and send a real test email. The status line shows the
   number of authorized domains. No Ask2Mail backend redeployment needed.

LOCAL USE (optional)
Copy config.example.json to config.json, fill api_key, run original.py
or New.py. Local-only mode continues using port 5000 unless changed.
Do not upload the filled config.json to GitHub or Render.

PRIVATE INBOXES
API-owned inboxes restore directly using the developer API key. Existing
website inboxes require previously granted access, explicitly password-free
restore, or the correct restore password. Private access is not bypassed.
On Render new website access links are kept only in memory. To retain
already-authorized website inbox links across service restarts, optionally
set ASK2MAIL_WEBSITE_INBOXES to a JSON object containing your own authorized
address-to-access-ID mapping in Render Environment (not GitHub).
The shared viewer login grants all the API key's authorized inbox access.
Do NOT share the password unless you intend to share that access.

LIVE UPDATES
Visible inboxes refresh every 3 seconds while the site is open, with one
combined cursor feed for API-owned inboxes. Provider rate limits and
network speed can affect actual delivery and refresh time. No 25s countdown.
Email HTML is sandboxed; remote tracking images are blocked.
Messages remain in the Ask2Mail backend, subject to its existing expiry.
Hosted mode does not write a local email archive or API key to disk.
Render Free may sleep after 15 minutes without traffic and take about a
minute to wake. Its local filesystem is ephemeral, so do not use it to
store private messages. Local mode retains the original local archive.

OPTIONAL CUSTOM DOMAIN
Render Dashboard -> Settings -> Custom Domains. Add the domain to Render,
and set VIEWER_ALLOWED_HOSTS to its hostname (comma-separated if several).
The default onrender.com hostname is automatically allowed.

TESTING
Local simulated API and HTTP tests have been run. The exact live domain
count, deployment and real mail delivery depend on your Render account
and Ask2Mail API key and have not been verified by this package.
