# FareSight release checklist

This is a release candidate. Keep real clients out of the demo. A passing test run covers local software and synthetic cases. It does not establish supplier approval, provider accuracy, agency compliance or available server capacity.

## Three environments

- Private portfolio preview. Build with `python preview/build.py /tmp/preview` and serve that directory as a static site at the origin root. It reuses the real UI and a separate browser-local adapter. Only fictional records belong here. Role switching is a simulation. Reset via Account. No back-end mail, push, OCR, payments, authentication or live research.
- Docker demo. The README commands run the full server with per-browser demo workspaces, a sample directory of real options and simulated identities. Each session lasts up to 12 hours. Use the sample flow and switch roles in the same browser.
- Agency service. Set MODE=private, a separate volume and a dedicated database. Root paths are required. One worker and process per deployment. JSON records support SQLite or PostgreSQL. Configure production integrations only in the server’s protected environment.

## Configuration and launch

1. Verify Little Hours has spare memory, disk and CPU while the portfolio is under load. Create a dedicated FareSight directory and origin. Keep its private container port bound to loopback. Use a distinct HTTPS router and certificate. If the proxy runs inside Docker, explicitly configure a network common to that router and this app only. Do not change the portfolio router. Set an upstream request size limit and per-client traffic limits.
2. Copy .env.example to .env on the server. Set ORIGIN, AGENT_EMAIL, Google credentials, authenticator TOTP_SECRET, SMTP settings and allowlisted PAYMENT_HOSTS (comma-separated exact lower-case hostnames). Use a Google web OAuth callback of ORIGIN/api/callback. Verify both roles and account recovery with controlled test addresses. The agent email is excluded from password sign-in. Password registration and resetting require an email code.
3. Optional web push uses VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY and VAPID_EMAIL. Only supported vendor endpoints are accepted. One registration per email. Alerts contain no client names. Enable from the account menu. Test the opt-in, a message, and unsubscribe on the target device.
4. Run `docker compose --profile agency up -d --build --wait`. Verify /healthz, client permissions, advisor verification and proposal downloads. Use the Status tab for process counters. It is agent-only. Billing is not retrieved.
5. The background worker snapshots agency and account records once per UTC hour after the first visit. It retains up to 168 gzip snapshots under DATA_DIR/agency/snapshots. Files are private but not encrypted by this app. Use encrypted storage, independent off-host copies and a deletion policy. Restore with `python operations.py /path/to/snapshot.json.gz` in an isolated fresh environment with MODE=private and an empty database. Sessions, OAuth codes, outbox, credentials in .env and file blobs are excluded. Check role access and sample records before switching traffic. A local snapshot alone does not protect against loss of the VM.
6. Optional automatic deployment runs only after checks pass on main with repository variable FARESIGHT_DEPLOY=enabled. Install infra/receive.sh outside the checkout as a forced SSH command for a dedicated faresight account with rootless Docker, a restricted deploy key, no forwarding, curl and flock. Store the private configuration at ~/faresight/.env. Configure FARESIGHT_HOST, FARESIGHT_KNOWN_HOSTS and FARESIGHT_SSH_KEY in the production environment. Verify the host key independently. The receiver builds in a new release directory, updates only the agency service, checks health and tries the previous release on failure. Test on staging first. The receiver never provisions DNS or changes Traefik.
7. Check business identity, terms, insurance disclosures, promotion permissions, privacy consent and customer support contacts with the agent. No passports, payment card details or sensitive traveler files. Production attachments are disabled. Temporary extraction accepts a selected PDF, image, plain text or plain-text email up to 2 MB for authorized agent review. Only use trusted inputs in an isolated service. Review the extracted data before saving.

## AI and data sources

The default AI daily call limit is zero. Use one approved chat-completions endpoint in MODEL_URL, MODEL_NAME and MODEL_KEY. BACKUP_MODEL_URL, BACKUP_MODEL_NAME and BACKUP_MODEL_KEY are optional. Each attempted provider call uses one slot in MODEL_DAILY_CALLS, including fallback. A request cap is not a monetary guarantee. Use provider-side spending controls. PRIVATE_AI=yes allows selected agency context to leave the server. Review both providers’ data policies first. Keep it off for unapproved tiers. Without a model, the app uses local parsing, keyword retrieval, deadline sorting and editable drafts.

RESEARCH_CONTACT allows guide lookup during private research. RESEARCH_URL is an optional authorized HTTPS endpoint. Each search sends destination, origin, start, end and party count. The source must return an offers array. Example synthetic response:

```json
{"offers":[{"title":"Example lodge","category":"Hotel","destination":"Bahamas","origin":"Newark","party":"4","ages":"8, 12","start":"2027-11-01","end":"2027-11-08","currency":"USD","total":3500,"notes":"Breakfast included","expires":"2027-09-04","checked":"2027-09-03T12:30:00Z","source":"https://example.org/offer","public":true}]}
```

The checked date must be today for live prices. FareSight filters disabled categories, hides conflicting totals and requires exact traveler and date matches. Only publish records with approved text. Source URLs stay in the private report. WATCH_FEED is a separate authorized HTTPS map described in the README. Trip settings control observation intervals and absolute USD alert thresholds. Booked watches require a future cancellation date. No automated cancellation, purchase or direct supplier account access.

No provider subscriptions are bundled. Evaluate a local model or a permitted developer tier on fictional prompts first. Paid AI can improve ambiguous dates, travel questions, summaries and draft quality. It cannot supply missing inventory rights. Evaluate 30 representative inquiries against the manual workflow before paying. Record accepted recommendations, corrected fields and cost per inquiry. Do not send real customer data until provider terms and consent are confirmed.

## Outstanding production checks

Verify real-world OAuth, SMTP, push delivery, HTTPS routing, backups and supplier responses in staging. Verify mobile accessibility and browser extension behavior with the agent. Price forecasts require genuine history. The system does not include a universal live inventory, a market-wide trend feed, an autonomous travel search crawler, integrated insurance sales, automatic mailbox access or translated content.

### Private research rollout

The demo enables autoRates by default. With SerpApi configured, eligible inquiries can spend two searches on flights and lodging, up to six for flexible dates, in addition to destination exploration. Disable automatic rates in settings to conserve quota. Review property substitutions, estimates and unknown inclusions before quoting by phone or email. Supplier uploads require review. The container includes Poppler and Tesseract for local document extraction.

Run python3 infra/check_release.py against a backup archive before private rollout. Keep the sandbox separate from durable price history.

### Planner, search and account verification

The sandbox on remote port 8111 uses fictional accounts. Google only runs in the agency profile, which binds to remote 127.0.0.1 port 8112. Keep both services private. Use a separate tunnel to the agency profile for sign-in tests, closing the demo tunnel first.

1. In the repository on the server, run `umask 077; test -f .env || cp .env.example .env` then `chmod 600 .env && nano .env`. Never commit credentials. Set ORIGIN=http://localhost:8111 and set GOOGLE_CLIENT_ID, GOOGLE_SECRET, AGENT_EMAIL and a unique Base32 TOTP_SECRET enrolled in your authenticator. Keep DATABASE_URL blank for a separate agency SQLite volume. Use test identities until verification.
2. Register exactly `http://localhost:8111/api/callback` on the Google web client. For a production domain use HTTPS and replace localhost and port in both ORIGIN and the callback. No trailing slash on ORIGIN.
3. Set SMTP_HOST, SMTP_PORT (implicit TLS, default 465), SMTP_FROM, SMTP_USER and SMTP_PASSWORD for your sending mailbox. Check delivery with controlled addresses. Avoid using real customer details.
4. Optional Geoapify city suggestions require GEOAPIFY_KEY and GEO_DAILY_CALLS (default 0, maximum 1000). For the sandbox export DEMO_GEOAPIFY_KEY and DEMO_GEO_DAILY_CALLS in the shell before running the update script. Use hidden input with `read -rs DEMO_GEOAPIFY_KEY; export DEMO_GEOAPIFY_KEY`. Local airport and city suggestions remain available. Unknown airports, infant seating and multiple rooms require advisor confirmation. Remote city results cannot authorize a new flight and lodging pairing outside the supported boundaries.
5. Start the agency profile with `docker compose -p faresight-agency --profile agency up -d --build --wait agency`. From Windows use `ssh -N -o ExitOnForwardFailure=yes -L 8111:127.0.0.1:8112 root@68.183.198.214`. Open http://localhost:8111. The sandbox tunnel instead ends at port 8111. Stop the agency service with `docker compose -p faresight-agency --profile agency stop agency`. Keep its volume.
6. Before sandbox updates save the old revision with `git rev-parse HEAD > ~/faresight-prior`. To roll back the sandbox code run `git checkout --detach "$(cat ~/faresight-prior)" && python3 infra/update_demo.py`. This does not restore data. Back up agency data separately before updates.

Only tax-inclusive hotel totals matched to a directory title and same-day flights produce a combined public estimate. No agency feed amounts are used. Results include a timestamp and exclusions. New eligible searches can use two SerpApi calls plus up to three Explore calls when a budget is supplied. Automated inquiry research can check up to five weekly departures in month mode (ten calls). The shared server cap still applies. Compare dates by checking another date for the same property, party and duration within 30 minutes. The date graph ranks those observations only. Refresh before quoting.

### Private configuration wizard (supersedes manual first-time setup above)

Run `python3 infra/setup_local.py` once from a private SSH terminal in the repo. It creates .env with mode 0600 and refuses replacement. Existing .env users should edit that file directly with the names in .env.example. Keep credentials and the generated authenticator key out of screenshots, commits and chats. Each deployment uses separate storage and configuration. The agency service does not import sandbox API keys. Set the optional travel keys and monthly limit separately if needed, and divide the provider quota across deployments.

Use GOOGLE_CLIENT_ID and GOOGLE_SECRET from the web OAuth client. The agency profile uses ORIGIN=http://localhost:8111 with the local port forwarded to 8112 on the server. Set the web client's exact callback to http://localhost:8111/api/callback. Add the test accounts to the OAuth test audience. Use the nominated AGENT_EMAIL to test the second factor, then a different Google account to check customer-only access. For an existing configuration, generate TOTP_SECRET with `python3 -c 'import base64,secrets;print(base64.b32encode(secrets.token_bytes(20)).decode())'` in a private terminal. Enroll the key manually as time based, six digits, 30 seconds.

Geoapify is optional. The wizard uses a daily cap of 50. For DigitalOcean select resend for HTTPS delivery. Use a sending-only API key and the email on your Resend account. The wizard sets SMTP_FROM=onboarding@resend.dev and RESEND_TEST_TO to your own inbox. Other recipients are suppressed during testing. For real delivery verify your domain, replace SMTP_FROM and remove RESEND_TEST_TO. Never enable public access while using test settings.

After starting the private agency container, send a single explicit delivery test to your configured test inbox using the following command on the Droplet.

```bash
docker compose -p faresight-agency --profile agency exec -T agency python -c 'import os,jobs; jobs.deliver(dict(to=os.environ["RESEND_TEST_TO"],event="FareSight delivery test"))'
```

Check receipt in your own inbox. Never send customer records during setup.

Multi-room pricing uses separate searches for distinct occupancies. Identical occupancy requests share one result. Combining requires the same property token, name and tax basis. Room estimates require simultaneous availability confirmation. Infant flights require explicit seating. Infants younger than one remain age zero on the inquiry and use age one only for the Google Hotels request. Pausing a watch preserves its observations. Resuming schedules the next check one configured interval later. Up to one flight and one search per distinct room mix can be used per date, including each alternate date and scheduled check.
