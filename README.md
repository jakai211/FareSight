# FareSight

**Travel planning that starts with a conversation.**

FareSight is a travel-agency web application in active development. It helps travelers describe a specific trip, explore options, request a quote, and communicate with an agent. The private workspace helps a travel advisor research trips, compare supplier offers, manage customers, and build proposals.

> **Status:** Foundation stage. This repository is not a functioning booking service yet. Real pricing, availability, supplier terms, and bookings require independent verification by the travel advisor.

## Core journeys

**Traveler:** Start with a destination, dates, and travelers; answer necessary follow-up questions; explore sourced options; customize a package; request a verified quote; track status and exchange messages with the advisor.

**Advisor:** Receive an inquiry and AI-assisted research report; inspect source freshness; manually compare supplier quotes and cancellation policies; build and send an offer; maintain reservations, travel documents, reminders, and follow-ups.

## Interface principles

- Imagery and interactive cards first, short copy and expandable details.
- One persistent conversation that can switch between a full chat page and bottom-right popup without losing trip context.
- Ask for required trip details before recommendations, but do not insist on a budget when none is provided.
- Show estimated **package totals** rather than fabricated line-item prices. Label estimates, source, and verification status.
- Public assistance and private advisor research operate with separate access permissions.
- No personal customer data, supplier login credentials, or production secrets in repository or portfolio demo.

## Planned architecture

- **Web:** Next.js, TypeScript, Tailwind CSS, responsive PWA.
- **API:** FastAPI and PostgreSQL; authorization scoped by customer and agent.
- **Background work:** Redis, task workers and scheduled watches; start with the smallest practical footprint.
- **Deployment:** Docker Compose behind the existing DigitalOcean reverse proxy, once the server is inspected. Avoid interfering with the Little Hours portfolio.
- **CI:** GitHub Actions after runnable code and tests exist.
- **Demo:** Fictional records in an isolated environment, never production client data.

## Delivery strategy

Develop locally, test, and combine related changes into meaningful commits to keep repository history readable. Start with the public planning experience and inquiry submission, then the agent workflow, followed by advanced price research, document processing, and integrations. Do not enable unattended supplier scraping, automated booking, live-price claims, or card collection.

See [SPEC.md](SPEC.md) for the product blueprint.

## Deployment

Not deployed. DigitalOcean server resources, domains, and reverse-proxy configuration have not yet been confirmed. The application will be designed to be portable.

## License

No license selected yet. All rights reserved until one is explicitly chosen.
