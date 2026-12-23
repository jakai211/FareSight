# FareSight

A travel advisor’s workspace and client website. Describe a trip, compare vacation ideas, ask an advisor for a quote, then review proposals, messages and booking details in one place.

![Illustrative tropical coastline](web/bay.webp)

**Release candidate.** See [configuration, backups, deployment and release checks](RELEASE.md). The demo uses fictional inventory. No automatic bookings, card processing or supplier logins. [SPEC.md](SPEC.md) describes the broader product goals.

## Try it locally

With Docker Compose, from the repository root:

```sh
docker compose --profile demo up --build
```

Open [localhost:8111](http://localhost:8111). If Compose requires the inactive agency environment file, copy .env.example to .env first. To run without Docker, use Python 3.12 in a virtual environment:

```sh
python -m pip install -r requirements.txt
MODE=demo python -m uvicorn app:app --port 8111 --no-access-log
```

On Windows PowerShell set `$env:MODE = "demo"` first, then run the Python command without the MODE prefix.

1. Choose **A family beach trip**. Enter Newark, future dates, and ages. Select one or both Bahamas resorts and request quotes. Use fictional details.
2. Open **Sign in → Open advisor demo** in the same browser. Find the inquiry under the price watchlist. Check its research report, record supplier quotes and choose **Use in proposal**. Review what will be visible, set an expiry date and publish.
3. Switch through **Advisor → Open traveler demo**, open the request, download the PDF, send a message and accept or decline. Accepting a proposal never confirms a booking.
4. Switch back to the advisor to record the actual reservation, share a document, log prices using one comparable reference, and set follow-ups. Check another browser session to verify demo isolation.

Each demo session lasts up to 12 hours. Closing a tab can clear unsent drafts. Signing out keeps this browser’s demo workspace available until expiry. Never enter real personal or agency data in the demo.

## Architecture

A single FastAPI service serves a responsive, installable web client, same-origin API and durable job queue. Browser-native modules keep the UI build small. A single worker handles research, mail and scheduled checks. SQLite is the local default. Set DATABASE_URL to a dedicated PostgreSQL database for the optional psycopg backend. Each workspace is stored as one JSON record. Run **one instance and one process**, since write serialization is process-local. Separate the demo from business data with distinct origins, volumes and databases. Neither a Redis service nor a Node server is needed.

- app.py handles authorized commands, session views, sign-in, PDF and attachment access.
- engine.py provides intake, keyword retrieval, model and guide lookup, package comparisons and document parsing.
- jobs.py runs queued reports and scheduled checks. store.py persists state under DATA_DIR.
- web/ contains the public and authenticated UI, generated illustrative photography and PWA assets. Browser installation requires a supported secure origin. There is no offline access to private files.
- extension/ is an unpacked Chromium extension. Select permitted text on a supplier page, open the extension, review, copy and paste into the offer form. No automatic collection or network access.
- tests/ contains API, rendering and browser journey checks.

## Private staging

Copy .env.example to .env outside source control. Configure a dedicated HTTPS ORIGIN without trailing slash, Google web client ID and secret, redirect URI ORIGIN/api/callback, AGENT_EMAIL and a personal authenticator TOTP_SECRET provisioned off-repository. Google-verified email controls access to matching inquiries. The configured agent must also provide a fresh authenticator code. Review that address carefully before publishing a proposal or itinerary. Google login is disabled until configured.

Run `docker compose --profile agency up --build -d`. The private service binds only to 127.0.0.1:8112. The example does not provision a domain, reverse proxy or server. Inspect RAM, disk, CPU, port usage, TLS and existing portfolio routing before deploying on Little Hours. Keep its current router intact. Use a dedicated host rule and volume. Back up database and files together before updates, and test recovery into an isolated staging instance.

### Optional integrations (see RELEASE.md for current defaults)

- MODEL_URL points to one trusted OpenAI-compatible chat completions endpoint, with MODEL_NAME and optional MODEL_KEY. Without it, the app uses local intake rules and keyword retrieval. Public chat uses public sources only. Private research sends the brief and matching sources to the configured model. Review data handling first. No paid travel APIs are required.
- RESEARCH_CONTACT enables [Wikivoyage guide search](https://www.mediawiki.org/wiki/API:Search) for the destination only. Set a legitimate operator contact. Links are for research, never live prices. Agents can verify public or private sources under Knowledge. Exact public rates need matching dates, origin, party, child ages and a validity date. Demo totals use illustrative math.
- WATCH_FEED accepts an authorized HTTPS JSON map from a provider you control. Example: `{"package-key":{"usd":2100,"asof":"2027-02-11","disruption":false}}`. The agent sets the reference under Manage reservation. Each key must represent equivalent inventory and terms. The scheduler checks once per minute and records one observation per matching key at the selected interval. Use only with sufficient free quota. No feed means manual observations. No fabricated history or forecasts.
- SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM enable TLS mail for updates, deadlines, departure and review reminders. The demo never sends mail. Times are UTC. Email imports are selected .eml files, with local plain-text extraction. Agent review is required before saving a reservation.

## Verification

```sh
python -m unittest discover -s tests
node --check web/site.js
node tests/render.mjs
python -m pip install playwright
python -m playwright install chromium
python tests/browser.py
```

## Before real customer use

This is a working development build. Validate authentication, PostgreSQL, email, file safety, sender reputation, provider rights, time zones, accessibility and mobile behavior in staging. Add upload isolation and malware scanning, abuse controls at the proxy, retention and consent policies, backups, monitoring and a tested recovery procedure. Persistent production uploads are disabled. Do not collect passports or card details.

The generic feed has no bundled live inventory or disruption provider. Automated points optimization, automated alternate-airport searches, automatic mailbox synchronization, automatic interpretation of arbitrary screenshots beyond local OCR, vector indexing, personalized insurance products, translated UI and full operational analytics remain outside this build. Current add-ons are requests for an advisor to price. Generated travel imagery illustrates trip styles and does not depict verified properties. Confirm the agency name, advertising policies and real data permissions before launch.

## Price comparisons

Use a distinct reference for each equivalent package and enter cancellation terms on the first observation. Changed terms require a separate reference. If terms were entered, connected feed items must include a matching `terms` string. Rebooking math is shown only for the booking’s selected reference. Each offer can include an alternative departure, ground costs and a verified reward credit.

The experimental seven-day outlook requires 70 daily observations through today. It compares the trailing seven-day median against the last observed price at 49 historical cutoffs. It abstains unless its mean absolute error beats the baseline. The range uses historical errors and is neither a calibrated guarantee nor a booking recommendation. The demo does not populate synthetic history.
