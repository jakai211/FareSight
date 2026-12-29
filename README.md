# FareSight

A travel advisor’s workspace and client website. Describe a trip, compare vacation ideas, ask an advisor for a quote, then review proposals, messages and booking details in one place.

![Illustrative tropical coastline](web/bay.webp)

**Release candidate.** See [configuration, backups, deployment and release checks](RELEASE.md). The demo uses a curated real directory with fictional travelers, illustrative advisor costs and optional server-side public rate searches. No automatic bookings, card processing or supplier logins. [SPEC.md](SPEC.md) describes the broader product goals.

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

The generic feed has no bundled live inventory or disruption provider. Automated points optimization, automatic mailbox synchronization, automatic interpretation of arbitrary screenshots beyond local OCR, vector indexing, personalized insurance products, translated UI and full operational analytics remain outside this build. Current add-ons are requests for an advisor to price. Generated travel imagery illustrates trip styles and does not depict verified properties. Confirm the agency name, advertising policies and real data permissions before launch.

## Price comparisons

Use a distinct reference for each equivalent package and enter cancellation terms on the first observation. Changed terms require a separate reference. If terms were entered, connected feed items must include a matching `terms` string. Rebooking math is shown only for the booking’s selected reference. Each offer can include an alternative departure, ground costs and a verified reward credit.

The experimental seven-day outlook requires 70 daily observations through today. It compares a rolling choice of seven-day median, fourteen-day median and prior weekday against the last observed price at 49 historical cutoffs. It abstains unless its mean absolute error beats the baseline. The range uses historical errors and is neither a calibrated guarantee nor a booking recommendation. The demo does not populate synthetic history.

## Optional AI for the trip planner

The private hosted demo has a Connect AI button in the planner. Use fictional data and free-tier keys with billing disabled. The demo tests each key separately, keeps accepted keys in tab memory and sends them over HTTPS to the private worker with planner requests. Reload or disconnect to clear them. This mode relies on provider limits. The demo directory contains real options. Its private cost assumptions are illustrative even when chat is connected. The static build has no credentials or connection dialog.

The full app uses GROQ_API_KEY first and GEMINI_API_KEY second. Each overrides the generic endpoint in its own slot. The daily allowance defaults to zero. Set MODEL_DAILY_CALLS to a positive number to enable outbound requests. A backup attempt consumes another call. Keep PRIVATE_AI=no to exclude advisor summaries and drafts. Chat sends free text, basic current trip fields and matching public records. Never enter personal documents, payment information or real client details in free-tier testing. Review provider terms before using customer data.

### Isolated DigitalOcean rehearsal

From a fresh clone on a host with Docker Compose v2, run:

    bash infra/demo.sh
    bash infra/keys.sh

The second step is optional. It prompts without echo, recreates only the sandbox demo with a 90-call UTC daily allowance, and leaves keys in the container environment visible to Docker administrators. Re-run with blank keys to disable. No keys go into source files. To reach the loopback port from a PC with existing SSH access, run:

    ssh -N -L 8111:127.0.0.1:8111 user@server

Open http://127.0.0.1:8111 on that PC. Never expose the demo to public traffic. It permits role switching. To stop, run docker compose -p faresight-sandbox --profile demo down from the same clone. This retains the demo volume.

For a private Sites build use python preview/build.py /tmp/preview /path/to/worker/index.js and the worker ESM starter. The worker requires the platform's authenticated visitor identity.

## Advisor-led pricing and test workflow

Choose **Show advisor workflow** below the homepage hero for an example family inquiry. The dashboard's Knowledge tab includes searchable official references. Real properties and activity ideas are manually curated in destinations.py. Demo imagery illustrates destinations and is not property photography. No availability has been verified.

Traveler cards, comparison, portal and PDF omit supplier rates, quote totals and balances. A traveler can share a personal budget, choose email or phone and accept a proposed itinerary. The advisor contacts them outside FareSight to discuss money. Do not include price information in free text or attachments. Currency filters cannot recognize all prose or images. The browser demo permits role switching and stores test data locally. Never enter confidential data there.

Demo-only package allowances cover example Northeast US flights, up to two adults and four travelers per room, meals, activities, transfers and a fee reserve. No rates are pulled from the linked sites. Enter actual supplier offers separately and confirm current conditions.

To update an existing sandbox from a tested checkout run `python3 infra/update_demo.py`. It reuses the container's two dedicated AI variables in memory, keeps disabled AI disabled and applies a 90-call daily test cap if enabled. Ordinary Compose recreation without the script or keys can reset AI. Port 8111 remains bound to loopback.

### Budget-based alternatives

A positive whole-party budget enables optional departures after the user requests results. With no budget there is no route search. The phone preview and unconfigured Docker demo use clearly marked example fares. Optional destinations require a matching property, category, dates, party, airfare and a full model within budget. The original destination stays visible to the advisor even if it exceeds the target. Lodging assumes up to two adults and four travelers per room. The model omits custom extras and excludes very large or long trips. Verify bags, insurance, taxes and room capacity before sharing a real price.

A server can opt into [SerpApi Travel Explore](https://serpapi.com/google-travel-explore-api) with SERPAPI_KEY and FLIGHT_MONTHLY_CALLS from 1 to 200. Only use approved provider access with billing disabled or a separately agreed cap. In the existing Docker sandbox use python3 infra/update_demo.py --search for the hidden key prompt and a shared cap (120 by default). The default update leaves the integration unchanged. One completed search may use up to three requests, cached for 30 minutes by airport and dates. The adapter requests a USD round trip for one adult and scales to the party, so seats, child fares, departure fees and inventory require verification. No traveler contact data is passed. If the configured source fails, FareSight reports limited coverage and does not substitute mock flight prices. The set of supported arrivals and city aliases lives in flights.py.

### Try the expanded beta

Search **Explore the directory** by property or destination. There are 49 curated options. A picture is a location illustration unless explicitly identified. An optional priority changes the order of eligible stays. Try “We're flying from Newark to the Bahamas November 6–13, 2027. Two adults and two kids ages 7 and 12. We want a beachfront resort with a water park. Our total budget is $6,000.”

1. Check the dates, ages and origin. Open Details, go back, and select two options. Request both using fictional contact information.
2. Open the advisor demo in the same browser. Look under the inquiry for the requested stay and alternative routes. Check official references before entering costs.
3. Under **Build a package**, enter party totals and an example source reference. Compare with a bundled supplier offer under **Compare supplier offers**. Track a reference once, then log subsequent observations against the same terms. This records a baseline. Automated updates require a feed matching the reference.
4. Use the offer to prefill a private total. Confirm the chosen property and enter a traveler summary without amounts. Publish a second option. A revision supersedes only the pending proposal for that property. Accepting one closes the other pending proposals.
5. Return to the advisor, draft and edit the itinerary under **Manage reservation**, and record the supplier confirmation and deadlines. Acceptance alone never books a trip. Verify the reservation in traveler view.

Only fictional data belongs in either demo. Browser-local storage and demo role switching provide no confidentiality between people using the same device.

## Live search on an existing DigitalOcean sandbox

Get a dedicated [free SerpApi key](https://serpapi.com/manage-api-key) with paid upgrades disabled. Check the [current allowance](https://serpapi.com/pricing). In the original checkout at a tested revision, run `python3 infra/update_demo.py --search`. The sandbox must already be running. The script checks the free account using the account endpoint, rebuilds just the demo and tries the previous image and settings on startup failure. Enter keeps an existing setting and a dash disables it. Keys stay in the container environment, visible to Docker administrators. Rerun the update script for future updates. A plain Compose recreation can lose the settings.

- One key covers [Explore](https://serpapi.com/google-travel-explore-api), [Flights](https://serpapi.com/google-flights-api) and [Hotels](https://serpapi.com/google-hotels-api). The default limit is 120 attempts per UTC calendar month with a maximum of 45 per rolling hour. All three share the limits. The provider may reset on a different date. The local counter includes failures and excludes use outside FareSight. Repeated identical successful searches reuse 30-minute results. Check the provider dashboard for actual usage.
- Entering an operator email enables [Wikivoyage guide links](https://www.mediawiki.org/wiki/API:Search) and [MET Norway](https://api.met.no/doc/TermsOfService) during private research. Both receive the contact in a User-Agent. Guide queries use the destination. Temperature summaries use approximate city coordinates, UTC dates and available forecast samples only. Converted from Celsius under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These are not disruption or safety alerts.
- Choose **Show advisor workflow** to create a fictional inquiry with dates 90 days ahead. Expand **Live flights & hotels**, confirm the airports, search area, dates and ages, then select **Check live rates**. The first combined check uses up to two requests. Try a different date offset or a specific hotel in the area field. The flight search counts ages 12 and up as adults. Confirm airline rules, return options, occupancy, taxes and baggage directly. The hotel list uses stay totals only. No supplier discounts or inventory guarantees are implied.
- Select an outbound option and a property, then **Draft package from selection**. Confirm the terms before saving. The last ten private search responses per trip are retained as normalized results. The public destination explorer still uses illustrative lodging and estimated extras. It never forwards these private rates.
- **Monitor selected rates** opts in to repeat searches. A combined daily watch can consume 60 requests in 30 days. The comparison requires the same outbound flight identifiers, departure and arrival times, stops and/or hotel name and tax display. It cannot verify identical fare class, return itinerary, room type or cancellation terms. Check alerts before acting. A new watch replaces the previous schedule and preserves observations. Booked trips need a future cancellation cutoff. Stop checks from the inquiry. In demo mode a workspace expires after 12 hours, so only a six-hour interval is offered. Demo alerts are in-app only.
- The browser-only preview has no connection to your droplet. Do not expose the sandbox or enter real customer information. To access it use the SSH tunnel above. Real agency use requires separate secure setup and confirmation of provider permissions.

## Current agency release

Use the existing Google account in AGENT_EMAIL as owner. Under **Advisors**, add the exact verified Google address. Share the site link separately. The advisor signs in with Google, adds the time-based setup key to an authenticator and enters a code within the three-minute sign-in window. If Google consent is in testing, add that email to the project test users. The owner assigns each inquiry from its Trip brief. Advisors see their own assignments, shared research resources and supplier reference data. Suspension, removal and authenticator reset invalidate advisor sessions on the next request. Removal unassigns trips. Protect agency storage and snapshots as credentials because they contain enrollment secrets and private records. No setup codes belong in Git.

The default agency includes airport search and a small set of verified examples. The airport snapshot in airports.tsv contains 4,009 scheduled-service airports with IATA codes, municipality, region and approximate coordinates from [OurAirports](https://github.com/davidmegginson/ourairports-data/tree/43299cf4f504f743eca25bf0ba21758eea37ff1c), public domain. Confirm operating routes with suppliers. Optional destination suggestions use indicative airfare only in connected mode. Opening one checks actual flight and hotel results when available. The customer estimate covers matching flights and the whole stay with reported hotel taxes. Strict budgets exclude missing totals. Private quotes stay in the agency. Google Hotels thumbnails are on by default when provider results include photos. Disable them under Settings if your provider terms do not permit display. Remote images expose the visitor IP to the image host.

### Regional index

Run `bash infra/refresh-atlas.sh` from the server checkout after deploying. This imports [OurAirports](https://ourairports.com/data/) and regional [GeoNames](https://www.geonames.org/export/) extracts (adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) into /store/atlas.sqlite. The default country codes are in atlas.py. Allow disk and download time, particularly for the US. Pass country codes to replace the full selection with a smaller one, for example `bash infra/refresh-atlas.sh AW BS US`. Only a completed import replaces the current index. Check counts and last refresh in Status. The index is rebuildable and separate from agency backups. These records indicate proximity, not popularity, amenities or active inventory. Stays must pass the selected requirements. Nearby sights and restaurants appear in private research. For monthly refresh on this droplet, install a single cron entry after the initial run succeeds.

```cron
15 4 1 * * /bin/bash /root/FareSight/infra/refresh-atlas.sh >>/root/faresight-atlas.log 2>&1
```

Keep an existing Traefik configuration in place. For a clean checkout on the same host only, use `docker compose -p faresight-agency -f compose.yaml -f infra/traefik.yaml --profile agency up -d --build --wait agency` with the existing hosting-web network, letsencrypt resolver and HTTPS origin. Do not enable the demo on the public router.

## Area planning

Mia accepts a place, a trip goal, or an event. A traveler can explore an area before supplying dates. The request form sends up to four selected areas, in preference order, to the advisor. Only the advisor sees research leads. There is no hotel or price guarantee. The private rehearsal also offers the older property comparison under Advanced preferences.

Run `bash infra/refresh-discovery.sh` after updating the agency image. The import swaps in a checked SQLite file, leaving the old atlas in service until the swap. It reads GeoNames regional files (including Egypt), cities15000, and OurAirports. The last step refreshes gateway climate averages from NASA POWER with a 180-day cache. For just that step run `docker compose -p faresight-agency --profile agency exec -T agency python evidence.py`. The atlas stays outside customer records. Location categories and name hints are leads. A name alone never verifies an amenity. Monthly averages describe typical conditions at a gateway and cannot predict your travel dates.

### Optional evidence

* Enable `MLB_SCHEDULE=yes` in the agency environment and recreate the agency service for dated baseball schedule checks. Queries cover up to 31 days. The app caches the league schedule for 15 minutes, and matches the team locally. No visitor names or chat are sent. Confirm game times, tickets and transportation separately.
* For other events a trusted operator can supply `/store/events.json` as an array of objects with `title`, `date`, `area`, `venue`, `source` (HTTPS), `checked`. Use ISO calendar dates. Records must have been checked today.
* `/store/qualification.json` is an optional, operator-provided gateway map. Each record has `checked` (today), `source` (HTTPS), optional `closed`, `available`, `reviewRequired` and `trips`. Each trip needs `area`, `origin`, `start`, `end`, `party`, `ages`, `rooms` and `seating` matching the request, `currency` USD, positive `total` for the party, and `allIn` and `partyConfirmed` set to true. Nonstop confirmation requires `nonstop` true. Never use a supplier's private quote here. Without current evidence, strict caps and required checks go to an advisor.
* Data credits and links are in the public photo credits page. The imported index covers recorded places only. Missing data, weather, entry restrictions and unverified events require advisor review.
