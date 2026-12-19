# Job Search Autopilot: Build Plan

*Build spec for an AI coding agent (Antigravity or Claude Code). Single user, runs locally or on one small VM.*

## 1. How to use this plan

1. Save this document as `PLAN.md` in an empty git repo. In Claude Code, add one line to `CLAUDE.md`: Read PLAN.md before any task. In Antigravity, keep it open as the workspace spec.
2. Build one phase at a time, using this prompt for each phase: `Read PLAN.md. Implement Phase N only. Follow every rule in section 2. Write tests. Stop when the Phase N acceptance checks pass, then summarize what changed and what to verify manually.`
3. Commit after each phase. Do not start the next phase until the acceptance checks pass.
4. Phases 1 and 2 already replace manual job searching. Phases 3 and 4 add submission and email on top.

## 2. Goal and non-negotiable rules

**Goal:** a personal system that crawls company career pages continuously, filters and ranks jobs against one resume, prepares tailored applications and recruiter emails for approval, submits them, tracks replies, and shows everything on a dashboard.

The agent must follow these rules in every phase:

1. **Sources:** only company career pages and public ATS feeds (Greenhouse, Lever, Ashby, SmartRecruiters, Workable; Workday read-only). Never automate LinkedIn, Naukri, Indeed, Glassdoor or any site whose terms forbid it. Accounts get banned.
2. **Approval gate:** nothing is submitted or emailed without an explicit approval click in the dashboard. Auto-submit is a per-ATS setting, off by default.
3. **Dry run by default:** `DRY_RUN=true` fills forms, takes screenshots and renders emails, but does not submit or send.
4. **No fabrication:** resume tailoring may reorder, rephrase and emphasize. It may not add skills, employers, titles, dates, degrees or metrics that are absent from the master resume. A validator enforces this (section 8, Phase 2).
5. **Email contacts:** only from (a) a name or address on the job post, (b) the company’s public pages, or (c) a verified lookup provider (Hunter, Apollo or Snov) with status `verified`. No scraped, leaked or purchased email databases.
6. **Caps:** at most 15 applications per day, at most 20 emails per day, at most 1 email per company domain per 14 days, and a random 30 to 120 second delay between submissions. A global kill switch (dashboard and env var) halts all sending and submitting.
7. **Stop on uncertainty:** unknown required form field, captcha, login wall or unexpected page means the job moves to `needs_input` with a screenshot. Never guess an answer.
8. **Idempotent:** unique constraints guarantee one application and one email per job. Re-running any task never duplicates anything.
9. **Secrets:** `.env` only, never committed. Gmail OAuth tokens encrypted at rest.

## 3. Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.12 |
| API | FastAPI, Pydantic v2 |
| DB | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Worker and scheduler | One worker process using APScheduler (no Redis or Celery needed at this scale) |
| Browser automation | Playwright (Chromium) |
| LLM | Anthropic Python SDK. Scorer model default `claude-haiku-5-5`, writer model default `claude-sonnet-5-5`, both set by env vars |
| Resume PDF | HTML template rendered to PDF with Playwright `page.pdf()` |
| Email | Gmail API (OAuth2, scopes `gmail.send` and `gmail.readonly`) |
| Frontend | React, TypeScript, Vite, Tailwind, TanStack Query, React Router |
| Packaging | Docker Compose with services `db`, `api`, `worker`, `web` |
| Tests | pytest, pytest-asyncio, Playwright test fixtures |

## 4. Repo layout

```
jobpilot/
  PLAN.md
  docker-compose.yml
  .env.example
  config/
    profile.yaml          # applicant details and preferences
    companies.yaml        # target companies: name, ats, slug
    resume.master.yaml    # structured master resume (source of truth)
  backend/
    app/
      main.py             # FastAPI app
      api/                # routers
      core/               # settings, logging, security
      db/                 # models, session, migrations
      crawl/              # one adapter per ATS + detect_ats()
      score/              # filters, years extraction, LLM scorer
      tailor/             # resume tailoring, validator, PDF render
      submit/             # Playwright submitters per ATS
      outreach/           # contact finder, drafter, gmail sender, reply tracker
      worker/             # scheduler and job definitions
    tests/
      fixtures/           # saved ATS responses and saved application-page HTML
  frontend/
    src/ (pages, components, api client)
  scripts/
    seed_companies.py
    gmail_auth.py
```

## 5. Configuration

### config/profile.yaml (example)

```yaml
full_name: Your Name
email: you@example.com
phone: +91XXXXXXXXXX
links: {linkedin: https://..., github: https://...}
target_titles: [software engineer, backend engineer, full stack engineer, sde]
exclude_title_words: [senior, staff, principal, lead, manager, director, intern]
locations: [Bengaluru, India, Remote]
experience_years: 2
max_required_years: 3        # skip jobs requiring more than this
min_fit_score: 70
work_authorization: Indian citizen, no sponsorship needed
notice_period: 30 days
expected_ctc: null            # null = leave blank, route to needs_input
auto_submit: {greenhouse: false, lever: false, ashby: false}
caps: {applications_per_day: 15, emails_per_day: 20, email_domain_cooldown_days: 14}
```

### .env.example

```
DATABASE_URL=postgresql+psycopg://jobpilot:jobpilot@db:5432/jobpilot
ANTHROPIC_API_KEY=
MODEL_SCORER=claude-haiku-5-5
MODEL_WRITER=claude-sonnet-5-5
DRY_RUN=true
KILL_SWITCH=false
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
ENCRYPTION_KEY=
CONTACT_PROVIDER=hunter      # hunter | apollo | snov | none
CONTACT_PROVIDER_KEY=
```

## 6. Data model

Use UUID primary keys and `created_at` / `updated_at` on every table.

| Table | Key columns |
| --- | --- |
| `companies` | name, domain, ats (enum), slug, careers\_url, active, last\_crawled\_at |
| `jobs` | company\_id, external\_id, title, location, remote (bool), url, apply\_url, description\_text, content\_hash, posted\_at (nullable), first\_seen\_at, last\_seen\_at, closed\_at, min\_years, max\_years, status. **Unique:** (company\_id, external\_id) |
| `job_scores` | job\_id, fit\_score (0 to 100), reasons (text), missing\_skills (array), red\_flags (array), model, content\_hash. Re-score only if content\_hash changed |
| `artifacts` | job\_id, tailored\_resume\_json, resume\_pdf\_path, cover\_note, email\_subject, email\_body, approved\_at |
| `applications` | job\_id (unique), status, submitted\_at, screenshot\_paths, failure\_reason, dry\_run (bool) |
| `contacts` | company\_id, name, email, source (job\_post / public\_page / provider), verification\_status, title |
| `emails` | job\_id, contact\_id, gmail\_message\_id, gmail\_thread\_id, kind (initial / followup), status (drafted / approved / sent / bounced), sent\_at |
| `email_events` | email\_id, type (reply / bounce / auto\_reply), classification (interview\_request / info\_request / rejection / other), snippet, received\_at |
| `crawl_runs` | company\_id, started\_at, finished\_at, jobs\_found, jobs\_new, error |
| `settings` | single row: kill\_switch, per-ATS auto\_submit flags, caps |

### Job status lifecycle

```
discovered -> filtered_out
discovered -> shortlisted -> drafted -> approved -> applying
applying -> applied | needs_input | apply_failed
applied -> emailed -> replied -> interview -> offer
replied -> rejected
any -> archived
```

## 7. Crawl sources (verify each response shape at build time)

| ATS | List endpoint |
| --- | --- |
| Greenhouse | `GET https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true` |
| Lever | `GET https://api.lever.co/v0/postings/{slug}?mode=json` |
| Ashby | `GET https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true` |
| SmartRecruiters | `GET https://api.smartrecruiters.com/v1/companies/{slug}/postings` |
| Workable | `GET https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true` |
| Workday | Read-only. Use the JSON the company’s careers site loads. Fragile, build last. |

Adapter contract: every adapter returns a list of `NormalizedJob(external_id, title, location, remote, url, apply_url, description_text, posted_at)`. `posted_at` falls back to `first_seen_at` when the feed has no date. Each adapter has fixture-based tests built from saved real responses.

`detect_ats(careers_url)` fetches a careers URL, follows redirects and links, and infers the ATS and slug from patterns like `boards.greenhouse.io/{slug}`, `jobs.lever.co/{slug}` and `jobs.ashbyhq.com/{slug}`. `scripts/seed_companies.py` reads `companies.yaml` (the user supplies 50 to 100 target companies) and uses `detect_ats` for entries without an `ats` value.

## 8. Phases

### Phase 0: Scaffold

**Tasks**

- Docker Compose with `db`, `api`, `worker`, `web`. Alembic initial migration with all tables from section 6.
- Settings loader (`profile.yaml`, `.env`), structured JSON logging, `/health` endpoint.
- Vite React app that renders a placeholder page and calls `/health`.

**Acceptance**

- `docker compose up` brings up all four services.
- `/health` returns ok and the frontend shows it. `alembic upgrade head` is clean on an empty DB.

### Phase 1: Crawler and job list

**Tasks**

- Adapters for Greenhouse, Lever and Ashby (SmartRecruiters and Workable can follow).
- Worker job `crawl_all`: every 2 hours, staggered per company, upsert jobs by (company\_id, external\_id), set `last_seen_at`, mark jobs missing from the feed as `closed_at`. Record a `crawl_runs` row per company. A failing company never stops the run.
- Years-of-experience extraction: a rule-based pass that finds phrases like 2+ years or 2 to 4 years in the description, stored as `min_years` and `max_years`. An LLM fallback only when the rule finds nothing and the job passes the title and location filters.
- Hard filters applied after each crawl: title matches `target_titles`, title lacks `exclude_title_words`, location matches `locations`, `min_years` is at most `max_required_years` (null passes). Failures become `filtered_out` with a reason.
- API `GET /api/jobs` and a Jobs page in the dashboard with filters (company, location, years, status, keyword, posted after) and default sort `posted_at` descending.

**Acceptance**

- Crawling 30 real companies finishes with under 5 percent adapter errors, and a second run creates zero duplicates.
- The Jobs page shows new jobs sorted newest first, and a filter of years at most 2 behaves correctly on fixtures.
- Adapter tests pass on saved fixtures.

### Phase 2: Scoring, tailoring and review queue

**Tasks**

- `resume.master.yaml` schema: summary, skills (flat list), experience (company, title, dates, bullets), projects, education. This is the single source of truth.
- LLM scorer for jobs that passed the hard filters. Input: master resume plus job description. Output (structured): `fit_score`, `reasons`, `missing_skills`, `red_flags`, `min_years`. Cache by `content_hash`. Jobs at or above `min_fit_score` become `shortlisted`.
- Tailor step for each shortlisted job: produce `tailored_resume_json` (same schema as master), a 3 to 4 line cover note and an email draft. Render the resume PDF from an HTML template.
- **Validator (hard gate):** every skill, employer, title, date range, degree and number in the tailored resume must exist in the master resume. Any violation fails the artifact, which is regenerated once and otherwise flagged for manual review.
- Review queue page, one job per screen: job description on the left, tailored resume PDF and email draft on the right. Actions: Approve, Edit, Skip. Keyboard shortcuts: A, E, S, J and K.

**Acceptance**

- Scoring a 50-job fixture set is repeatable and the cache prevents repeat LLM calls.
- Validator unit tests catch an injected fake skill, a fake employer and a changed date.
- Approving a job moves it to `approved` and writes an `artifacts` row with a PDF on disk.

### Phase 3: Submission

**Tasks**

- Playwright submitters for Greenhouse and Lever hosted application pages (Ashby after those are stable). Per-ATS selector maps and a label-based field matcher (name, email, phone, location, links, resume upload, standard yes/no questions answered from `profile.yaml`).
- Any required field the matcher cannot fill from `profile.yaml` sets the application to `needs_input` with a screenshot and the field label. The dashboard lets the user supply the answer, which is saved to a reusable answers table and retried.
- Detect captcha or login walls and stop with `needs_input`.
- Run with `DRY_RUN=true` first: fill the form, capture screenshots of the filled form and the review step, do not click submit. With dry run off and auto\_submit false for that ATS, submission still happens only for jobs the user approved.
- Enforce caps, delays and kill switch inside the submit worker, not only in the UI.
- On success store the confirmation screenshot, set status `applied`, set `submitted_at`.

**Acceptance**

- Dry run on 10 real Greenhouse and 10 real Lever postings fills all standard fields with correct values (verified manually from screenshots).
- Submitters pass against saved page-HTML fixtures. A required unknown question ends in `needs_input`.
- Turning on the kill switch stops a queued batch within one task.

### Phase 4: Email outreach and reply tracking

**Tasks**

- `scripts/gmail_auth.py` runs the OAuth flow once and stores the encrypted token.
- Contact finder order: (1) recruiter or hiring manager named on the posting, (2) public company pages, (3) the configured verified provider. Store `source` and `verification_status`. If no verified address exists, skip the email and leave the application as applied only.
- Drafter: plain-text email of at most 120 words, specific to the role, one concrete reference to the job or team, link to the posting, tailored resume attached. No fake familiarity and no invented facts about the company.
- Sender: only for approved drafts, respecting the daily cap, domain cooldown and kill switch. Store `gmail_message_id` and `gmail_thread_id`.
- One follow-up after 7 days with no reply, drafted automatically and sent only after approval. No further follow-ups.
- Reply tracker, every 15 minutes: read tracked threads, detect new messages from other senders and bounces (mailer-daemon). Classify each reply as `interview_request`, `info_request`, `rejection`, `auto_reply` or `other`, then update the job status (interview request moves it to `interview`, rejection to `rejected`). Never send an automatic reply to any incoming message.
- Outreach page and notification (email or desktop) for interview requests and info requests.

**Acceptance**

- With a test Gmail account, a sent email, a reply and a bounce each appear correctly on the dashboard within 15 minutes.
- The cap and domain cooldown block a second email to the same domain inside 14 days.
- A job with no verified contact never produces an email.

### Phase 5: Hardening and extras (optional)

- Workday read-only crawler (submission stays manual with a deep link).
- Custom adapters for large employers with public JSON endpoints. Add one only after confirming the endpoint is public. Otherwise list the company’s careers link on the dashboard for manual checking.
- SmartRecruiters and Workable adapters if not done in Phase 1.
- Weekly digest email, daily database backup (`pg_dump`), Sentry or log alerts for crawl failure rates.

## 9. API surface

```
GET    /health
GET    /api/jobs                 ?status&company&q&min_score&max_years&posted_after&sort&page
GET    /api/jobs/{id}
POST   /api/jobs/{id}/approve | skip | requeue | archive
GET    /api/review-queue
PATCH  /api/artifacts/{id}       # edit resume json, email subject or body
GET    /api/applications         ?status
POST   /api/applications/{id}/retry
POST   /api/applications/{id}/answer   # supply value for a needs_input field
GET    /api/outreach
POST   /api/emails/{id}/approve | skip
GET    /api/stats/funnel
GET    /api/settings
PUT    /api/settings
POST   /api/kill-switch          # body: on or off
POST   /api/crawl/run            # manual crawl trigger
```

## 10. Dashboard screens

1. **Overview:** funnel counts (discovered, shortlisted, approved, applied, emailed, replied, interview), today’s applications and emails against caps, failed or needs\_input count, last crawl time, kill switch toggle.
2. **Jobs:** filterable table sorted by posted time, with score, years required and status.
3. **Review queue:** the approve, edit, skip flow from Phase 2.
4. **Applications:** kanban by status with failure reasons and screenshots, and a needs\_input resolver.
5. **Outreach:** every email with status, thread link, reply classification and snippet.
6. **Settings:** profile fields, target titles and locations, years range, minimum score, caps, per-ATS auto-submit switches, company list editor.

## 11. LLM prompts (store in `backend/app/prompts/`)

**Scorer system prompt**

```
You evaluate job fit for one candidate. Use ONLY the resume and job text provided.
Return JSON with: fit_score (0-100), reasons (max 3 short bullets), missing_skills (list),
red_flags (list: visa required, onsite-only outside target location, seniority mismatch,
unrelated stack), min_years (integer or null).
Be strict: 70+ means the candidate would plausibly get an interview.
```

**Tailor system prompt**

```
Rewrite the candidate's resume for the job. You may reorder sections and bullets,
rephrase bullets to use the job's vocabulary where it is truthful, and choose which
projects to feature. You MUST NOT add any skill, employer, title, date, degree, number
or claim that is not present in the master resume. Return the same JSON schema.
```

**Email system prompt**

```
Write a plain-text email to a recruiter, at most 120 words. Include: the exact role
title and link, two sentences on the most relevant experience from the resume, and
a polite ask to be considered. No flattery, no claims about the company beyond what
the job post states, no exclamation marks.
```

## 12. Testing

- Adapter tests use saved real responses in `tests/fixtures/` and run offline.
- Validator tests inject fabricated content and must fail.
- Submitter tests run against saved application-page HTML served locally.
- Idempotency tests: running crawl, score, tailor and send twice yields identical row counts.
- Cap tests: simulate 30 approved jobs and assert only the daily cap is processed.
- End-to-end smoke test with `DRY_RUN=true` and a fake Gmail client.

## 13. Operations

| Worker job | Schedule |
| --- | --- |
| `crawl_all` then `score_new` then `tailor_shortlisted` | every 2 hours |
| `submit_approved` | every 10 minutes, respecting caps and delays |
| `send_approved_emails` | every 10 minutes, respecting caps |
| `poll_replies` | every 15 minutes |
| `queue_followups` | daily |
| `backup_db` | daily |

Run on a laptop or a small VM. Keep the dashboard on localhost or behind a VPN, since it holds your resume and email metadata.

## 14. Known limits

- Large employers with custom career sites (Google, Meta, Amazon, Microsoft, Apple) are not covered by ATS adapters. They need individual adapters and only where a public endpoint exists. Until then, check them manually.
- Captchas, custom essay questions and Workday account creation cannot be automated reliably. They surface as `needs_input` by design.
- Expect more value from discovery, scoring and tailoring (Phases 1 and 2) than from raw submission volume. Fewer, better-matched applications with a verified recruiter email convert better than mass submission.
- Respect each site’s robots.txt and terms, and keep crawl rates low (one request at a time per company, at most every 2 hours).
