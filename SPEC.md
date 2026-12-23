# FareSight — Product Blueprint

## Objective
Make it easier for a traveler to explain the vacation they want, get realistic sourced suggestions, and become a qualified lead for a real travel advisor. Give that advisor a private workspace to research, compare, prepare proposals, and manage bookings. The application can be reused for one agency per isolated deployment.

## Public experience
- Photo-first, mobile-first site, light/dark themes, minimal text, relevant testimonials and an approachable agency introduction.
- A full-page vacation conversation that can shrink to a persistent bottom-right popup, preserving state between page changes. On mobile the popup opens into a full-screen overlay.
- Prefer **destination-specific** conversations (for example, Bahamas, first week of November, family of four); support open discovery, known properties, cruises, and existing quotes without forcing a budget.
- Collect the *necessary* details before presenting tailored recommendations: destination, specific dates/year, adults and children/ages when pricing requires it, departure location and relevant preferences. Ask only for missing information; do not invent details.
- Suggest specific hotels, cruises, attractions, and customizable package options through visual cards plus chat. Keep prices, package costs and balances private to the advisor. Travelers may enter a budget. Share pricing by phone or email only. Do not fabricate availability or costs.
- Only show flight-first alternative destinations when given a budget. Rank by party airfare after checking the rest of the stay fits. Preserve the original request.
- Accept vacation screenshots, supplied quotes and URLs; validate and safely process external content.
- Travel-related questions, account-optional exploration, favorites, shareable public options without leaking private chat, and multiple quote requests.
- Client accounts with messaging, quote approval/decline, quote/booking status, itinerary and document access, scheduled calls, opt-in traveler detail reuse, reminders, review requests and referral links.
- No manually curated homepage vacations needed.

## Advisor experience
- Dashboard with inquiry queue; client and traveler profiles; manual leads from phone/email; communication timeline; consultation availability and reminders.
- On new quote request, launch private research job automatically; show sources, timestamps, assumptions, progress and per-task retry/cancel. Research must support agent review; never imply an unverified source or discount is current.
- Supplier directory and detailed comparison by full package cost, inclusions, fees, policies, and refund/cancellation rules. User-initiated browser capture only where permitted; no unattended scraping of supplier portals.
- Package builder, versioned proposals, quote approvals, booking records, individual group travelers, deadlines, uploaded documents, agent-reviewed extraction, internal messages and outbound email.
- Price observation and watchlists for requested trips, alternative airports/dates, post-booking rebooking opportunities, and travel disruptions. Never automatically cancel/rebook. Forecasts only if sufficient comparable historical data actually exists.
- Insurance information only, with conditions clearly reviewed; no automatic binding/sale.
- Manual commissions, expenses and USD summaries. No payment card storage. External payments tracked by status.
- Admin branding, feature toggles, privacy/consent controls, retention/export, API cost monitoring, backup status and error reporting.

## Technical plan
- Web: Next.js with TypeScript and Tailwind; accessible components and installable PWA.
- API: FastAPI, PostgreSQL (pgvector if semantic retrieval is justified), secure authentication and role-based authorization. Optional Google login for customers and an agent allowlist with additional security for admin access.
- Workers: start with one queue/worker and scheduler. Consider Redis, Celery or RabbitMQ based on actual load; avoid excessive services on a small DigitalOcean droplet.
- Store documents in private object storage with scoped, expiring access links.
- AI architecture: provider adapter; tool-assisted research with source provenance; separate public and private retrieval and client-specific authorization; budgets/rate limits and user consent; no exposure of private client or supplier information.
- Repo: web/, api/, infra/, docs/, tests/. CI should lint/test and validate container builds before deployment.
- DigitalOcean: isolated containers and database for FareSight, existing portfolio kept untouched; HTTPS via reverse proxy after confirming actual server resources and routing.
- Demo: fictitious data in a separate database/environment and clearly labeled sample prices.
- Reusable agency branding and settings; no cross-agency databases or shared credentials.

## Initial implementation order
1. Working responsive homepage, chat state machine, visual trip details and controlled floating/full chat switching, plus persistent draft inquiry.
2. API, database schema and safe lead submission with private agent inquiry queue.
3. Authentication, messages, quote statuses and consultation scheduling.
4. Agent supplier directory, quote comparison, proposals and documents.
5. AI research connectors, provenance, automated jobs and operational limits.
6. Watchlists, scheduling, referrals, analytics and internationalization.

## Launch gates
Actual agency identity and contact details; supplier access and terms; verified price/availability sources and permitted usage; privacy and consent terms; email sender setup; hosting resource and backup review; clear disclosures for quotes, bookings and insurance; agent testing of all workflows.

See [README.md](README.md) for implemented functionality, operational limits and remaining work.

## Revised operating decisions

Keep the photo-led, modern coastal design. The customer can browse inspiration before starting a conversation. Require confirmation of trip details before presenting offers, show estimated totals only, and allow up to four options per comparison. Show over-budget warnings, keep source URLs in the private workspace and retain explicit permission for copying old trip details. No automatic repeat-booking solicitation.

The agent chooses research categories and public homepage copy, featured destination, cover and promotion. Offer comparison is private. Automated research is advisory. Staff review discrepancies, eligibility and terms before publishing. Scheduled checks support a per-trip interval, threshold, alternative reference and a cutoff on the cancellation date. Only the agent receives price-drop alerts.

Support one agency, a separate private portfolio preview, Google and verified email login for clients, Google with mandatory second factor for the advisor, externally hosted payment links and temporary document extraction. Back up hourly. Use only approved services. Automated deployment stays off until the dedicated hosting credentials and routing are provisioned. See RELEASE.md for the current scope and external prerequisites.
