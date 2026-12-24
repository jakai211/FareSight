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
