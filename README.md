# ADPULSE

### Understand the creative. Question the evidence. Improve the next experiment.

**ADPULSE is a creative intelligence workspace for performance-marketing teams.**

When an advertisement performs well—or fails to—there is usually more to understand than the numbers in an ad dashboard. What did the creative communicate? Was the offer clear? Which parts of the message deserve attention? What should the team test next?

ADPULSE is being built to help answer those questions.

It brings creative analysis, source-linked observations, human review and experiment tracking into one workflow. Instead of treating an AI-generated opinion as the final answer, it gives marketers a way to inspect findings, challenge them and turn useful observations into experiments.

**[Live Application](https://adpulse-dgb.pages.dev) · [GitHub Repository](https://github.com/atharvbhale/ADPULSE)**

> **Project status:** ADPULSE v1.6.0 — submission release candidate. This is an actively developed product prototype, not a production-certified SaaS platform. The live demonstration uses a temporary backend setup and may not always be available.

---

## Why ADPULSE?

Marketing teams have plenty of dashboards showing impressions, clicks and conversions. Understanding the creative itself is a different problem.

Creative feedback is often scattered across spreadsheets, team conversations, screenshots and individual opinions. Even when a team identifies a promising idea, the reasoning behind it can get lost before the next campaign.

ADPULSE explores a more structured approach:

1. Inspect the advertising creative.
2. Identify observations worth investigating.
3. Trace those observations back to source material.
4. Have a person review and validate the findings.
5. Convert accepted findings into opportunities and experiments.
6. Record what happened and preserve the learning.

The goal is not to replace a marketer's judgement. It is to give that judgement a better starting point and a more consistent process.

## What you can do with ADPULSE

### 1. Creative Library

Keep advertising creatives organised in a workspace. Add creatives through supported copy/media capture or a Meta Ad Library reference, and retain useful source information for later analysis.

### 2. Creative X-Ray

Run an AI-assisted review of an advertising creative using the configured Gemini API.

Explore observations about the creative, inspect supporting source material, review quote matches and see where evidence is limited. The intention is to make analysis inspectable rather than present a model's output as unquestionable fact.

### 3. Evidence Review

Not every AI-generated observation deserves to become a marketing decision.

Review individual findings and accept, edit or reject them. Decisions are persisted so the team can retain a record of what it considered useful.

### 4. Creative Compare

Compare two to four creatives in one workspace. Look for differences in messaging, structure, calls to action and other available creative information.

### 5. Opportunities and Experiments

Turn an accepted observation into an opportunity, then create an experiment around it.

Record control and variant details, enter observed results manually or import a CSV, and document what the team learned.

ADPULSE records these observations; it does not automatically declare a winning campaign from an AI score or a single metric.

### 6. Research and Reporting

The project also includes an n8n-based competitor-research workflow. It can collect records through an Apify Actor, normalise available fields, request Gemini synthesis and generate a PDF through Gotenberg.

This workflow is a separate assessment integration. Its output is not automatically written into the core application's PostgreSQL database.

---

## How the workflow fits together

```text
Creative Source
      |
      v
Creative Library
      |
      v
Creative X-Ray
      |
      v
Source-linked Findings
      |
      v
Human Evidence Review
      |
      v
Opportunity
      |
      v
Experiment & Variants
      |
      v
Observed Results
      |
      v
Documented Learning
```

The important distinction is that AI analysis is only one stage. Review, experimentation and learning are part of the product workflow too.

---

## Where this could go: the startup opportunity

ADPULSE is currently a working product prototype. The longer-term opportunity is to develop it into a subscription-based creative intelligence platform for agencies, in-house marketing teams and growing brands.

These are potential future developments, not features being claimed as complete today.

### 1. A connected advertising workspace

Integrate with platforms such as Meta Ads, Google Ads and TikTok Ads through their authorised APIs.

The aim would be to connect creative assets and campaign context, reducing manual imports and helping teams organise creative work across channels.

### 2. Creative performance learning

Connect reviewed creative observations with campaign measurements and experiment outcomes.

Over time, teams could build a searchable history of what they tested, what happened and which creative decisions were worth repeating.

Any performance conclusions would need appropriate attribution context, sample sizes and human interpretation.

### 3. Creative intelligence across an organisation

Develop organisation-level workspaces with team roles, review permissions, shared brand knowledge and approval workflows.

An agency could manage multiple clients while keeping their data and creative histories separated.

### 4. Creative knowledge and pattern discovery

Build a searchable knowledge base across previously reviewed creatives and experiments.

Teams could investigate recurring messaging patterns, creative approaches and previously tested ideas without relying on scattered documents or someone's memory.

### 5. Client-ready reporting

Add scheduled reports, shareable review pages, exportable experiment summaries and collaborative feedback.

This could turn ADPULSE from an internal analysis tool into something agencies can use as part of their client service.

### 6. A commercial SaaS platform

Potential commercial development includes:

- Subscription plans based on workspaces, usage or team size.
- Usage limits and transparent AI-processing costs.
- Organisation administration and team management.
- Secure onboarding, invitations and account recovery.
- Audit trails, data retention controls and deletion workflows.
- Scalable job processing, monitoring and infrastructure.

The long-term direction is a platform that helps teams move from creative guesswork to documented, evidence-informed experimentation.

---

## Technology

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite |
| API | Python, FastAPI, Pydantic |
| Database | PostgreSQL 16, SQLAlchemy 2 |
| Migrations | Alembic |
| AI | Google Gemini SDK |
| Media processing | Pillow, FFmpeg, ffprobe |
| Background processing | Separate Python worker |
| Automation | n8n |
| PDF generation | Gotenberg |
| Deployment | Docker Compose, Cloudflare Pages |

The backend uses server-side sessions, CSRF protection, password hashing and organisation/workspace-scoped resource checks.

## Architecture

The application is divided into a frontend, authenticated API, PostgreSQL database and background worker.

The worker handles persisted jobs with lease/heartbeat and retry handling. Workflow resources are stored through SQLAlchemy models and database migrations.

The n8n research workflow is kept separate from the core application API.

## Running locally

### Requirements

- Python 3.12 or 3.13
- Node.js 22
- Docker Desktop
- FFmpeg and ffprobe for video processing

### Docker Compose

Use your existing `.env` file. Do not overwrite it with `.env.example`.

For a fresh installation only, copy the example configuration and set a strong database password privately.

```powershell
docker compose config --services
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8000/ready
```

Open:

- Frontend: http://localhost:3000
- API: http://localhost:8000
- API documentation: http://localhost:8000/docs

A Gemini API key is required for live model analysis. Demo exploration does not require one.

### Local development

Backend:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = "backend"
python -m alembic upgrade head
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Frontend, in another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Worker, in a third terminal using the backend Python environment:

```powershell
$env:PYTHONPATH = "backend"
python -m app.worker
```

For an existing installation, read `docs/UPGRADE-v1.6.0.md` before replacing files. Preserve existing Compose project names and database volumes. Never use `docker compose down -v` as a routine update command.

---

## Current release and testing

**Version:** v1.6.0

The backend regression suite reported:

- 87 passed
- 1 skipped

The updated n8n workflow JSON and Code-node syntax were statically checked.

The complete frontend build, target Docker Compose deployment, live Apify and Gemini integration, Gotenberg PDF generation and browser end-to-end acceptance have not all been independently verified for this release. See `docs/TEST-REPORT-v1.6.0.md` and `docs/UPGRADE-v1.6.0.md`.

### Release milestones

- **v1.3.0 — Trust and reliability:** Evidence handling, quote matching, timestamp validation and authentication improvements.
- **v1.4.0 — Creative intelligence workspace:** Product facts, human evidence reviews, opportunities and multi-creative comparison.
- **v1.5.0 — Experiment and learning workflow:** Experiment records, variants, result entry, CSV import and learning notes.
- **v1.6.0 — Submission hardening and research reporting:** Overview visualisations, competitor research workflow and improved PDF reporting.

These are cumulative milestones in the current package, not independently certified historical builds.

---

## Important limitations

ADPULSE is being developed with an emphasis on transparent analysis. That also means being clear about what it cannot currently establish.

- A model-generated transcript or OCR match is not independent proof that a statement is true.
- Product facts entered by users remain user-provided unless independently supported.
- Demo creatives, analyses and results are fictional and illustrative.
- The current demo creative records are copy-only; they do not include licensed video/image examples or precomputed frame evidence.
- The White-Space Radar is a keyword-overlap aid against selected/source data, not a market-wide discovery engine.
- Competitor collection must use lawful, authorised sources.
- No CTR, ROAS, revenue, conversion or campaign-lift prediction is claimed.
- There is no complete password-reset, email-verification, invitation or hosted tenant-administration suite yet.
- Production deployment still requires additional security, scaling, retention, monitoring and acceptance work.

## Repository documentation

More detailed technical material is available under `docs/`, including:

- Architecture, security and privacy documentation.
- AI pipeline and operations documentation.
- Feature matrix and release notes.
- Test report and upgrade guide.
- Existing project history documents.

The n8n workflow and setup guidance are available under `n8n/`.

---

## About this project

ADPULSE is an independent product development project exploring how AI can support better creative decisions without hiding the reasoning behind them.

The central idea is simple: **an AI-generated insight should be something a person can inspect, question and use—not just another score on a dashboard.**

Built and developed by [Atharv Bhale](https://github.com/atharvbhale).

**[Explore the live application](https://adpulse-dgb.pages.dev) · [View the source code](https://github.com/atharvbhale/ADPULSE)**
