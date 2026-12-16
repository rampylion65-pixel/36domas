NIGASMAIL — Professional Render Website
=====================================
Public temporary inbox, 33 original learning articles, founder page,
privacy policy, terms, disclaimer, public sitemap and robots.txt.
Existing Ask2Mail Worker and database remain unchanged.

UPGRADE YOUR EXISTING RENDER SERVICE
1. Extract this ZIP. In your existing GitHub repository, replace the
   old frontend files with the extracted files (including assets/).
   Do not upload API keys, passwords, private mail, or config.json.
2. Commit and push. In Render, open your existing web service.
   Build Command: pip install -r requirements.txt
   Start Command: python render_app.py
   Health Check Path: /healthz
3. Render > Environment:
   ASK2MAIL_API_KEY = your existing full ak_live_... developer key
   VIEWER_PASSWORD = your existing strong owner password (16+ ASCII
                     characters, without spaces)
   PUBLIC_SITE_URL = https://nigasmail.com (optional; default)
   PREFERRED_DOMAIN = happyworkers.autos (optional)
   SESSION_SECRET = optional strong random secret
   ASK2MAIL_WEBSITE_INBOXES = optional existing owner access-ID JSON map
   Keep credentials on Render; never add them to HTML, JS, or GitHub.
4. Redeploy latest commit and open your existing onrender.com address.
   The homepage opens without a login. /owner opens the owner login;
   checking Remember me keeps the owner browser signed in for 30 days.
   /owner/lite is the original single-inbox owner viewer.

CUSTOM DOMAIN
Render service > Settings > Custom Domains > Add Custom Domain.
Enter nigasmail.com, then copy the exact DNS records Render instructs
you to create in the DNS provider for this domain. Keep existing MX/TXT
email records intact. Verify the domain and HTTPS certificate in Render.
If using www.nigasmail.com, follow Render's instructions for that host.
No DNS changes are performed by this ZIP.

GOOGLE
Once the domain is live, verify your property in Google Search Console.
Submit https://nigasmail.com/sitemap.xml. Public homepage, founder,
33 articles and legal pages are server-rendered and indexable.
Inbox API endpoints and owner pages are excluded from the sitemap and
robots rules. Indexing and search rankings are not guaranteed.

HOW INBOXES WORK
- Public visitors may create new addresses on currently authorized domains.
  The list loads dynamically from Ask2Mail; no hardcoded domain count.
- An existing/reserved address is NOT restored by the public site.
  Public access is scoped to the new inbox's signed browser cookie.
  Clearing cookies or opening a new inbox may end access to that inbox.
  Private existing inboxes are only opened from the owner workspace.
- Owner viewer preserves old single/multi inbox and password restore flows.
- The active public page checks for new messages every 3 seconds.
  Delivery depends on the sender, Cloudflare, network, and rate limits.
  Public access is receive-only; there is no outbound SMTP feature.
- Upstream expiry is retained. The public session lasts up to 7 days,
  or less if the mailbox expires earlier. Owner-managed private-domain
  addresses may persist after public browser access ends; the existing
  private message retention (20 days) is unchanged. Forget inbox removes
  access, not stored email. Public use of persistent domains can accumulate
  address records; monitor storage or restrict public domains before high
  traffic. No backend deletion changes are included.
- Anonymous requests are throttled to conserve the shared API allowances.
  Render free services may sleep or experience cold-start delays.
  Review public traffic, privacy policies, and hosting quotas before launch.
- Changing the owner password, API key, or SESSION_SECRET invalidates
  existing session cookies. Prefer a dedicated deployment API key with only
  the domains you want publicly offered, if you later split the service.
- The existing Telegram scripts remain separate and are not modified.

No credentials are bundled. No Worker deployment or database migration
is needed for this frontend update.
