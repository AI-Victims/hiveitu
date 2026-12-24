# ADR-0012: Deployment and Environments — One Railway Production Environment for the API, MySQL and Chroma; Expo Go for Mobile

- **Status:** Accepted (WBS-17.4 design review, held within the team). Open questions 1, 3 and the Railway part of 4 were answered by M-01 on PR #80 (2026-12-06); question 9 (periodic jobs) by M-01 and M-03 on 2026-12-13 (Section 2.7); the Anthropic part of 4 in the meeting of 2026-12-14; the Brevo part of 4 and question 8 on 2026-12-16 (#249); the remaining questions in the design review (2026-12-18, see *Open questions*). The database reset before the release was dropped on 2026-12-24 (Section 1, #479). Implemented by #43 (PR #87, merged 2026-12-07), #88 (PR #100, merged 2026-12-09) and #243 (web service); the API has been live on Railway since 2026-12-06, and what that setup showed is recorded below as "observed in #43" (2026-12-07). The design review accepted those observations as the team's decisions.
- **Related:** WBS-13.1 Docker environment, WBS-13.2 CI, **WBS-13.3 Railway deployment, secrets & migrations (#43, PR #87; setup guide [`docs/deploy/railway.md`](../deploy/railway.md))**, **WBS-13.4 code freeze & v1.0.0 release (#39)**, WBS-14.4 load and security tests (#37), WBS-17.2 (#51); #67 / PR #78 (production JWT secret); ADR-0001, ADR-0003, ADR-0004 (amended for production: no fallback key, Section 5.2), ADR-0005, ADR-0007 (PR #68)
- **Requirements:** Project Plan v1.2 §1.2 **D-05** (and D-02, D-03), §1.1 Technology / Budget / Out of scope, §1.4 Security, Performance, Reliability and Cost, §6 **R-03**, R-04, R-17; Requirements Specification v1.1 §2.2 **NFR-02, NFR-03, NFR-09, NFR-12** (and NFR-04, NFR-11)

## Context

- **D-05** requires: "Docker environment, mock API server, CI/CD pipelines, Railway deployment with managed secrets and migrations, v1.0.0 release". It is accepted when "main deploys automatically; the application is reachable at a public URL; AI API spending limit and alerts set; v1.0.0 tagged on 2026-12-25" (Project Plan v1.2 §1.2).
- **WBS-13.3** (owner M-05, backup M-01): "main deploys automatically to Railway; secrets and migrations handled; AI API spending limit and alerts set". **WBS-13.4** (M-01 and M-03, 25% AI): "Code freeze; v1.0.0 release tagged on main and deployed", 2026-12-21 – 2026-12-24 (Project Plan v1.2 §2, §4.2, §5.3).
- **Technology and budget:** Docker, GitHub Actions and Railway; "only free tiers and small costs: Railway Hobby plan (about 5 USD per month after deployment starts)", Claude Haiku API usage, and an API key "with a monthly spending limit with budget alerts" (Project Plan v1.2 §1.1 Assumptions and constraints).
- **Non-functional targets that depend on deployment:**
  - NFR-03 / Plan §1.4 Performance: list and detail pages within **500 ms for 95% of requests with 50 concurrent users**, measured by a load test **on the deployed system**. Comments refresh every 5–10 s "without noticeable load".
  - NFR-04: stored assistant answers within 1 s, new answers within 10 s (95%).
  - NFR-09 / Plan §1.4 Reliability: if the AI or email service fails, the user sees a clear message, stored answers still work and all other features keep working. The Plan adds "database migrations reversible; automatic redeploy from main", checked by "deployment checks after each merge (WBS-13.3)".
  - NFR-12 / Plan §1.4 Cost: AI spending **within 20 USD per month**, alert at **80%**, usage of every AI request recorded, checked in the provider console (WBS-13.3).
  - NFR-02 / Plan §1.4 Security: sessions expire after **1 day on the web and 30 days on mobile** (ADR-0007); "secrets never stored in the repository", checked by a review of the secrets configuration.
- **Out of scope:** app store publishing, push notifications and offline mode (Project Plan v1.2 §1.1). The mobile app is accepted when it "runs on Android and iOS via Expo" (D-03).
- **R-03** (owner M-05, probability 2, impact 3): "Railway deployment problems or plan limits/costs block the cloud deployment". Mitigation: "deploy early; identical Docker images locally and on Railway; spending limit set". Contingency: "run the demo from a local Docker deployment; switch to a free alternative (e.g. Render + Aiven MySQL)" (Project Plan v1.2 §6.1, §6.2).
- **What is already in the repository:**
  - `services/api/Dockerfile` builds the API image. AI dependencies are installed only with the build argument `EXTRAS="[ai]"`.
  - The API service's deploy settings (pre-deploy `alembic upgrade head`, health check `/api/v1/health`, restart on failure) are entered in the Railway panel ([`docs/deploy/railway.md`](../deploy/railway.md) §3.6). `services/api/railway.json` was removed in #103: Railway's Config as Code is deprecated and is not applied to services created after that, so the file never took effect on the `api` service.
  - `.github/workflows/deploy.yml` (PR #87, PR #100) runs after CI is green on `main` (`workflow_run`). It reads the commit running in production from `/api/v1/health` and runs `railway up` for `services/api` when `services/api/**` or `deploy.yml` changed since that commit, or when that commit is unknown (`scripts/deploy_changes.py`). It then waits up to 10 minutes until the health endpoint reports the deployed commit. It runs only when the repository variable `ENABLE_RAILWAY_DEPLOY` is `true`.
  - `docker-compose.yml` starts MySQL 8.4 and the API locally; Chroma data is in `./data/chroma`.
  - `.env.example` and `app/core/config.py` list the settings; `ENV` is `dev`, `test` or `prod`.

## Decision

### 1. Environments

| Environment | Where | Database | AI / email | Purpose |
|---|---|---|---|---|
| `dev` | Each member's machine: `docker compose up` (WBS-13.1) | Local MySQL 8.4 (`hiveitu`) | `fake` LLM; emails printed to the console when `BREVO_API_KEY` is empty | Development; manual tests until #43 is done (Test Strategy §7, PR #58) |
| `test` | GitHub Actions and local `pytest` | MySQL 8.4 `hiveitu_test` (name must end in `_test`) | `fake` only; no network | Automated tests (`ci.yml`) |
| `prod` | **Railway, one project, one environment** | Railway MySQL | Real providers: Claude Haiku 5.5 (ADR-0004; no Gemini key, Section 5.2) and Brevo | Public URL (D-05), manual test rounds after #43, regression 14–18 Dec, campus field test, demo and v1.0.0 |

- **No separate staging environment** on Railway. Test data is written to the production database~~, and before the release the database is reset and only seed data is loaded (Test Strategy §7, PR #58; release check in WBS-13.4, #39)~~ (changed on 2026-12-24, see the next item). Reason: Budget (Project Plan v1.2 §1.1). A second Railway environment would double the running cost. Whether the Hobby plan allows a cheap staging environment: `TBD`.
- **Changed on 2026-12-24 (M-01, M-03; #479): the production database is not reset before v1.0.0.** A reset would permanently delete the courses, accounts, petitions and slides in production just before the demo, and neither the database nor the Chroma volume is backed up. Instead, the leftovers of the test rounds are cleaned up as part of WBS-13.4 (#39): test content is removed, test accounts are suspended and the demo accounts are not touched. A copy of the database is taken before the cleanup.
- `ENV=prod` on Railway. `app/core/config.py` refuses to start in `prod` with the development JWT secret, and after #67 (PR #78) with a secret shorter than 32 bytes.

### 2. Services on Railway

1. **API:** one service built from `services/api/Dockerfile` (detected by Railway), the same image as locally (R-03 mitigation). It listens on Railway's `PORT`.
   *Observed in #43:* the service `api` is an Empty Service that is not connected to the GitHub repository; code is uploaded from `services/api` with the CLI (`railway up`), the first time by hand and afterwards by `deploy.yml` (Section 3.1). Railway sets `PORT=8080`, so the public domain's target port is 8080 (`docs/deploy/railway.md`, PR #87).
2. **Production image with AI dependencies.** Petitions, the document assistant and moderation need the `ai` extras (ADR-0004, ADR-0005), so the production image is built with `EXTRAS="[ai]"`. How the build argument is passed on Railway: `TBD` (must be checked during #43). Where the embedding model is downloaded (image build or first start): `TBD`.
   *Observed in #43:* `EXTRAS=[ai]` is set as a service variable on `api`, and Railway passes service variables to the Dockerfile's `ARG`s; the Dockerfile in PR #87 downloads the embedding model at image build. The build log of 2026-12-06 shows `pip install ".[ai]"` and a `+cpu` torch with no `nvidia-` packages, so the extras are installed (PR #87).
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* this approach is accepted: `EXTRAS=[ai]` stays a service variable, and the embedding model is downloaded at image build (open question 7).
3. **MySQL:** a Railway MySQL service in the same project. Version: `TBD`; CI and local use 8.4 (ADR-0001: MySQL 8).
   *Observed in #43:* the Railway MySQL service runs 8.4.13 with `utf8mb4` / `utf8mb4_0900_ai_ci`, the same as CI and local (checked 2026-12-06).
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* MySQL 8.4 on Railway is accepted (open question 6).
4. **Chroma (RAG data):** a **Railway volume** attached to the API service, mounted at `CHROMA_PATH` (ADR-0005: one collection per course). A volume is attached to one service, so the **API runs as a single instance** (Railway volume limits to be confirmed in #43). Mount path and volume size: `TBD`.
   *Observed in #43:* the volume is mounted at `/data/chroma` (the image's `CHROMA_PATH`), size 500 MB (the Hobby default), replicas 1. Railway mounts it as `root`; the image's entrypoint gives the folder to the unprivileged `app` user and then runs the app as that user (PR #87, `8eba482`).
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* the 500 MB volume, one replica and Railway's default instance size for the Hobby plan are accepted (open question 6). Neither the volume nor the database is backed up (see *Consequences*).
5. **Web application (static build): a separate Railway service** in the same project and the same `production` environment as the API (decided by M-01 on PR #80, 2026-12-06). It must be reachable at a public URL and work against the deployed API (D-02, D-05). The static build is served by a web server; whether through a Dockerfile or Railway's static site support was decided when the web service was set up (#243: a Dockerfile with Caddy, see the implementation note below). Reason: one platform, one account and one access management; the deploy flow and health check follow the API's pattern. Cost: the web service uses the Hobby plan's usage credit. See *Options considered*. The web service's Railway address (`https://…up.railway.app`) fixes:
   - API: `CORS_ORIGINS` and `WEB_BASE_URL` (after #65 the API does not start in `prod` unless `WEB_BASE_URL` is an https, non-local address);
   - web: `VITE_API_URL` (read at build time);
   - mobile: `EXPO_PUBLIC_WEB_URL`, the URL the web view opens (ADR-0003).

   *Implementation note (#243, M-01, 2026-12-15):* the web service is built from **`apps/web/Dockerfile`**, not with Railway's static site support. The build stage runs the Vite build with pnpm from the repository root (the web app depends on the workspace packages `@hiveitu/shared` and `@hiveitu/tokens`, and Railpack misreads the repository root, as seen in #43); the serving stage is **Caddy**, which falls back to `index.html` for client-side routes, answers `/healthz` for Railway's health check and runs as a non-root user. Reason: the same image runs locally and on Railway (R-03 mitigation), as for the API. `VITE_API_URL` is a build argument and the build stops when it is empty; `GIT_SHA` is written to `/version.json`. The service is created like the API (Empty Service, uploaded with `railway up` from the repository root, `RAILWAY_DOCKERFILE_PATH=apps/web/Dockerfile`); its address and setup steps are in [`docs/deploy/railway.md`](../deploy/railway.md) §3.4. Since the follow-up change of #243, `deploy.yml` also deploys the web service when the files its image copies change, and checks `/version.json` afterwards; the CLI upload remains the fallback.
6. **Region:** `TBD`. It affects NFR-03 latency for users in Istanbul.
   *Observed in #43:* the services were created in EU West (`europe-west4`, Netherlands), the option closest to Istanbul.
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* EU West is accepted (open question 6).
7. **Periodic jobs** (decided by M-01 and M-03 on 2026-12-13; open question 9): periodic jobs run **inside the API process** as `asyncio` loops started and stopped in the FastAPI `lifespan`, the mechanism ADR-0013 §3.6 chose for the moderation retry job. The first two jobs are the auth session cleanup (`delete_finished_sessions`, ADR-0007, #79) and the moderation retry (ADR-0013 §3). No new package and no separate Railway service are added.
   - **One API process:** the API runs as one replica (item 4) and one uvicorn process (the Dockerfile starts uvicorn without `--workers`), so normally one copy of each job runs.
   - **Overlap is safe:** during a deploy the old and the new container can run together for a short time (ADR-0013 §3.5), so two copies of a job may run at once. Every job must be safe when that happens: the moderation job claims items with a conditional `UPDATE` (ADR-0013 §3.5), and the session cleanup is a single `DELETE` by age, which can run twice without harm.
   - **Jobs run only while the API runs.** A loop catches its own errors, so one failed run does not stop it.
   - **Interval:** each job sets its own interval. The moderation retry runs about every 10 minutes (ADR-0013 §3.3); for the session cleanup once a day is enough, because finished sessions are kept for 30 days before they are deleted.
   - **Off in tests:** a setting turns the loops off, so they do not write to the database while tests run (tests that open `TestClient` with `with` also run the `lifespan`) and can be left off in local development.
   - If the API ever runs more than one instance or process, this decision is reviewed; a Railway cron job service is the alternative (*Options considered*).

### 3. Deployment pipeline

1. **Deploys wait for CI** (decided by M-01 on PR #80, 2026-12-06): after a merge to `main`, `deploy.yml` runs only when the CI workflow on `main` is green (`workflow_run`) and deploys the commit that CI tested (`head_sha`); it runs `railway up` for the API (#43, PR #87). Whether to deploy is decided against the commit running in production, not only the last merge, so an API change is not lost when merges follow each other quickly (#88, PR #100). This is the "automatic redeploy from main" of Plan §1.4 Reliability and D-05. The workflow is turned on by setting `ENABLE_RAILWAY_DEPLOY=true` once Railway is set up (#43).
2. **Migrations run before the new version starts:** Railway runs `alembic upgrade head` as the pre-deploy command (set in the Railway panel; #103). If it fails, the new version is not started and the running version keeps serving (Railway behavior; to be confirmed in #43). Migrations are reversible and tested `upgrade → downgrade → upgrade` in CI (ADR-0001).
   *Observed in #43:* on the first deploys the pre-deploy step did not run at all: Railway did not apply `railway.json`'s deploy settings to the new `api` service (#103), the production database was empty, and `alembic upgrade head` was run by hand on 2026-12-07 (#103). Since #103 the panel is the single source for this setting; #114 proposes running the migration when the container starts as a backup, and #115 evaluates Railway's Infrastructure as Code before Config as Code ends on 2027-01-01. A failing migration was deliberately not tried in production, so the failure behavior is still unconfirmed.
   *Implementation note (#115, 2026-12-11):* the panel stays the single source of the deploy settings (option A, M-05 and M-01). After `railway up`, a separate job in `deploy.yml`, next to the health check, reads the new deployment's settings (`railway deployment list`) and fails if the pre-deploy command or the health check path is missing or differs from [`docs/deploy/railway.md`](../deploy/railway.md) §3.6, so the silent failure of #103 is caught on the next deploy. Railway's Infrastructure as Code (`.railway/railway.ts`) is not used for now; a read-only trial (`railway config pull` and `plan`, not committed) follows the 25 December release. The 2027-01-01 end of Config as Code does not affect the `api` service, which never used it.
3. **Health check:** `/api/v1/health` returns the version, the environment and the commit of the running image (`commit`, baked into the image as `BUILD_GIT_SHA`; #88, PR #100) and calls no database, AI or email service. A failing AI or email provider therefore does not make the deployment unhealthy (NFR-09).
4. **Deployment check after each merge** (Plan §1.4 Reliability, WBS-13.3): automated by `deploy.yml` (#88, PR #100): after `railway up` it polls `/api/v1/health` for up to 10 minutes and fails unless `env` is `prod` and `commit` is the deployed commit. Because the health check does not touch the database, it proves that the new image runs, not that its migrations were applied; after a deploy with a migration, `alembic current` is checked by hand ([`docs/deploy/railway.md`](../deploy/railway.md) §3.6, check 3). Who follows up a red check: **M-01, with M-05 as backup** (design review, 2026-12-18; open question 2).
5. **Rollback:** **M-01 rolls back, with M-05 as backup** (design review, 2026-12-18; open question 2). The previous deployment is redeployed in Railway (Deployments → previous deployment → Redeploy). If the schema changed, the database is first brought back to the schema the old version expects with `alembic downgrade`. Steps: [`docs/deploy/railway.md`](../deploy/railway.md) §10. **After a rollback, the faulty change is reverted on `main` with a revert PR.** Otherwise the next merge deploys it again, because `deploy.yml` deploys `main`, and the pre-deploy `alembic upgrade head` reapplies a migration that was rolled back.
6. **Release (WBS-13.4):** code freeze and v1.0.0 tagged on `main` and deployed on 2026-12-25; release preparation 21–24 Dec (Project Plan v1.2 §1.2 D-05, §5.2, §5.3). The release checklist of Project Plan v1.2 §6.2 R-02 applies.

### 4. Secrets and configuration

1. **Secrets live only in Railway service variables and GitHub Actions secrets, never in the repository** (Plan §1.4 Security; `AGENTS.md` golden rule 6). Every new setting is added to `.env.example` and `app/core/config.py`.
2. **Railway (API service):**

| Variable | Value / rule | Source |
|---|---|---|
| `ENV` | `prod` | `config.py` |
| `JWT_SECRET` | **At least 32 bytes of random data**; the app refuses to start in `prod` otherwise. Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. | #67 / PR #78, RFC 7518 §3.2 |
| `DATABASE_URL` | `mysql+pymysql://…` built from the Railway MySQL service's connection values | `config.py` |
| `CORS_ORIGINS` | The web service's public origin on Railway (Section 2.5; address in [`docs/deploy/railway.md`](../deploy/railway.md) §3.4, #243) | `config.py` |
| `WEB_BASE_URL` | The web service's https address on Railway; the verification email link opens it (Section 2.5; #243) | `config.py` (#65) |
| `BREVO_API_KEY`, `EMAIL_FROM` | Brevo key (restricted to transactional email); a sender verified in Brevo, `hiveitu.noreply@gmail.com` since 2026-12-16 (#249) | `.env.example` |
| `LLM_PRIMARY_PROVIDER` | `anthropic`; the API refuses to start in `prod` with `fake` (#246) | ADR-0004; `config.py` |
| `AI_MONTHLY_TOKEN_BUDGET` | Monthly token limit of all AI calls (Section 5.3); required in `prod` (#246) | `config.py` (#84) |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Claude Haiku 5.5 | ADR-0004 |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Fallback provider; **not set in production** (Section 5.2) | ADR-0004 |
| `CHROMA_PATH`, `EMBEDDING_MODEL` | Volume mount path; embedding model | ADR-0005 |

3. **GitHub Actions:** secret `RAILWAY_TOKEN` (Railway project token, set by M-01); variables `ENABLE_RAILWAY_DEPLOY`, `RAILWAY_API_SERVICE` and `RAILWAY_API_URL` (`deploy.yml`, PR #87).
4. **Client build settings** (not secret, embedded in the build): `VITE_API_URL` (web), `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_WEB_URL` (mobile) point to the production URLs.
5. **Changing `JWT_SECRET` logs everyone out:** existing access tokens stop working, and users refresh or log in again. Session lengths of NFR-02 (1 day web, 30 days mobile) are enforced by the server-side sessions of ADR-0007, not by the secret. When and how the secret is rotated: `TBD`.
6. **Railway account and `RAILWAY_TOKEN`: M-01** (PR #80, 2026-12-06). M-01 owns the Railway account and invites M-05 and M-03 to the project; M-05 sets up the services and variables (#43). Who owns the Anthropic, Google and Brevo accounts and who else can access those keys: `TBD` (team meeting).
   *Implementation note (#258, M-01, 2026-12-15):* the meeting of 2026-12-14 gave the Anthropic account and key to M-05, who also sets `AI_MONTHLY_TOKEN_BUDGET`. Production has used `LLM_PRIMARY_PROVIDER=anthropic` since 2026-12-15. Before that it ran with `fake` and no AI keys (#43). Since #246 the API, and with it the pre-deploy migration, does not start in `prod` with `fake` or without a token budget, so a forgotten variable stops the deploy instead of returning fake AI text ([`docs/deploy/railway.md`](../deploy/railway.md) §7.1). The Brevo account owner was settled in #249 (below); no Google account is used in production (Section 5.2).
   *Implementation note (#249, M-01, 2026-12-16):* M-01 owns the Brevo account (free plan) and its key. The key is restricted to transactional email and is entered only in the Railway dashboard. The sender is a project Gmail address verified as a single sender, because the team owns no domain and `itu.edu.tr` cannot be used (the team does not control its DNS, so mail would fail İTÜ's SPF/DKIM/DMARC checks). Brevo discourages free-mail senders. In the production test on 2026-12-16 the email was delivered but landed in the İTÜ junk folder; verification itself worked. This is accepted for the test period, with users told to check their junk folder. The design review of 2026-12-18 decided not to buy a domain (*Open questions*, question 9 of the design review); if one is bought later, it is authenticated in Brevo and only `EMAIL_FROM` changes. Details and checks: [`docs/deploy/railway.md`](../deploy/railway.md) §3.7.
7. The step-by-step setup (services, variables, first deploy, checks) is in [`docs/deploy/railway.md`](../deploy/railway.md) (#43, PR #87).

### 5. Cost limits

1. **Railway:** Hobby plan, about 5 USD per month after deployment starts (Project Plan v1.2 §1.1 Budget). **M-01 pays the plan and sets Railway's usage limit and alert** (PR #80, 2026-12-06). The amount of the usage limit: `TBD`.
2. **AI:** a monthly spending limit of **20 USD** with an alert at **80%** is set **in the provider console** (NFR-12; Plan §1.4 Cost; D-05; WBS-13.3). The usage of every AI request is recorded by the LLM layer (ADR-0004). How the 20 USD is split between the Claude and Gemini keys: `TBD` (team meeting).
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* **no Gemini key is set in production**, so the whole 20 USD limit is the Anthropic console limit (open question 4). Production therefore runs **without a fallback provider**: when Claude fails, the Gemini attempt fails at once without a network call (`api_key_missing`, logged as an error), petition drafts and new slide questions return `503 LLM_UNAVAILABLE`, moderation checks stay `unchecked`, and stored answers keep being returned (NFR-09). The fallback code of ADR-0004 stays and is still tested; adding a key later needs no code change.
3. If the AI limit is reached, R-17's contingency applies: pause AI petition drafting and moderation calls (Project Plan v1.2 §6.2). The document assistant keeps returning stored answers (NFR-09, FR-24).
   *Implementation note (#258, M-01, 2026-12-15):* the application enforces the limit itself with `AI_MONTHLY_TOKEN_BUDGET` (#84), compared with the input and output tokens of all modules in the current UTC month. It is kept below the console limit, so the application stops spending and the console limit stays as a backstop; at the meeting's assumed average price (0.50 USD per million tokens), 40 million tokens would equal the 20 USD limit and leave no margin. When it is used up, all paid AI calls stop (#216 decision A, #244; ADR-0013 §3.4): petition drafts and new slide questions return `503 LLM_UNAVAILABLE`, moderation checks stay `unchecked`, and stored answers keep being returned. Only the console (item 2) alerts at 80%; the application does not. The value is in [`docs/deploy/railway.md`](../deploy/railway.md) §4: 4,000,000 tokens for the test period from 2026-12-15; the production value is confirmed as 30,000,000 tokens, to be set before the demo.
4. Brevo plan and daily email limit: `TBD`.
   *Implementation note (#249, M-01, 2026-12-16):* Brevo free plan, 300 emails per day, no cost. This covers the regression runs, the field test and the demo; the per-address and per-IP limits on registration and resending (#86) keep abuse from using up the quota.

### 6. Mobile (Expo)

1. The mobile app is **not published to app stores** (Project Plan v1.2 §1.1 Out of scope). Testers and the demo run it on Android and iOS **with Expo Go** (D-03; Test Strategy §10.2, PR #58). Native screens call the production API through `EXPO_PUBLIC_API_URL`; course features open the production web app in the web view (ADR-0003).
2. How testers get the app (development server with a tunnel, EAS Update or another channel): `TBD`.
   *Design review decision (WBS-17.4, M-01, 2026-12-18):* testers and the demo open the app from a **development server on a team member's computer** (`pnpm --filter @hiveitu/mobile start`), scanned with Expo Go: on the same Wi-Fi through the LAN address, otherwise with `--tunnel`. `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_WEB_URL` point to production. EAS Update is not used (open question 5). The app therefore runs only while that computer serves it.
3. Expo Go supports only the current Expo SDK, so the SDK is upgraded before the regression window (Test Strategy §14, PR #58).

## Options considered

### Hosting platform

| Option | For | Against | Result |
|---|---|---|---|
| **Railway (API + MySQL + volume in one project)** | Named in the Plan's technology and budget (§1.1) and in D-05; deploys a Dockerfile from GitHub; pre-deploy command for migrations | Hobby plan costs about 5 USD/month; plan limits (R-03); one volume means one API instance | **Chosen** |
| Render + Aiven MySQL | Free alternative named in R-03's contingency | Two providers to set up; the free tiers' limits are not assessed in the documents (`TBD`) | **Fallback** (R-03) |
| Local Docker deployment for the demo | No hosting cost; same image (R-03 mitigation) | No public URL (fails D-05); not usable for the campus field test | **Fallback for the demo only** (R-03) |
| Separate services per module | — | Rejected in ADR-0001: complicates local setup and Railway Hobby deployment | Rejected |

### Web hosting (decided by M-01 on PR #80, 2026-12-06)

| Option | For | Against | Result |
|---|---|---|---|
| **Separate web service on Railway** (same project and environment) | One platform, one account, one access management; deploy flow and health check follow the API's pattern | Uses the Hobby plan's usage credit | **Chosen** |
| Free static hosting: Cloudflare Pages (proposed by M-05), Netlify, Vercel | No cost; CDN | Another account and secret; separate deploy workflow | **Not chosen; alternative** if Railway's cost or limits become a problem (R-03) |
| Served by the API container | One URL, no CORS | Node build in the Python image; frontend changes redeploy the API | Not chosen |

### Periodic jobs (decided by M-01 and M-03 on 2026-12-13)

| Option | For | Against | Result |
|---|---|---|---|
| **`asyncio` loop in the FastAPI `lifespan`** | No new package or service; the same mechanism as ADR-0013 §3.6; jobs call the modules' public functions directly | Runs only while the API runs; every job must be safe when two copies overlap during a deploy | **Chosen** |
| Railway cron job service | Runs on a schedule, independent of the API process | Another service to set up and deploy with the same code and secrets as the API; uses the Hobby plan's usage credit | Not chosen; **alternative** if the API runs more than one instance |
| Scheduler package in the API process (APScheduler or similar) | Ready-made intervals, cron syntax and missed-run handling | A new dependency (`AGENTS.md` golden rule 9) for one or two simple interval jobs | Rejected (as in ADR-0013, *Scheduling the periodic job*) |
| Cron outside the app (for example a scheduled GitHub Actions workflow that calls the API) | No change to the API process | Needs an authenticated endpoint for each job and another secret in GitHub; scheduled workflows can start late | Not chosen |

## Consequences

- **#43 implements this ADR** (PR #87). Its scope (`.github/workflows/deploy.yml`, `services/api/Dockerfile`, `docs/deploy/**`) covers the pipeline and the image. Railway and provider console settings are documented in [`docs/deploy/railway.md`](../deploy/railway.md); the R-03 fallback in [`docs/deploy/fallback-render-aiven.md`](../deploy/fallback-render-aiven.md).
- **Web service on Railway:** set up in #243 (Section 2.5). Until then `CORS_ORIGINS` and `WEB_BASE_URL` had no production value, and after #65 the API does not start in `prod` without an https `WEB_BASE_URL`. The web service also spends the Hobby plan's usage credit. Changing `VITE_API_URL` needs a new web build, because the value is embedded in the built files.
- **Schedule risk (R-03):** WBS-13.3 was planned for 2026-10-31 – 11-04 (Project Plan v1.2 §5.3) and is not done; #43 is open. Railway must work before the regression window starts on 14 Dec (Test Strategy §12, PR #58). The WBS-14.4 load test (NFR-03) also needs the deployed system. If Railway is not ready by `TBD`, R-03's contingency applies.
- **Migrations must not break the running version:** the pre-deploy command migrates the database while the previous version still serves requests. A migration that removes or renames a column the old code uses is split across two releases.
- **Periodic jobs depend on the single instance:** with more replicas or uvicorn workers every job would run once per process (Section 2.7). The jobs stay correct, but they repeat the work.
- **Single API instance:** NFR-03 (50 concurrent users) and the 5–10 s comment polling must be met by one instance. The WBS-14.4 load test checks this on Railway; the instance size is Railway's default for the Hobby plan (design review, 2026-12-18).
- **Image size:** the `ai` extras include sentence-transformers and its dependencies, which make the image large. Build time and memory against the Hobby plan's limits: `TBD`.
- **Chroma and uploaded documents:** Chroma data is on the volume. The original PDFs are not stored: the API keeps only their metadata in MySQL and the extracted text in Chroma, so the index can be rebuilt only by uploading the PDFs again (checked in the code on 2026-12-24, #479). **Neither the volume nor the database is backed up** (design review, 2026-12-18, open question 6). This is an accepted risk. ~~The production data is test data until the release, and the database is reset and loaded from seed data before v1.0.0 (Section 1).~~ Since 2026-12-24 that reason no longer holds: the data is kept (Section 1, #479), so a lost database or volume also loses the demo content. The risk itself remains. The single copy taken before the cleanup covers only the database, not the Chroma volume, and nothing written after it. Data lost after that copy cannot be restored.
- **Question cache on the same volume (ADR-0006, PR #54):** the per-course question-cache collections (`qcache_course_<course_id>`) are stored on the same 500 MB Chroma volume as the chunk collections and grow with every distinct question asked. Their vectors are deleted with removed answers and removed documents (ADR-0006 §5). The volume size (`TBD`) must account for both.
- **Deploys are gated on CI** (Section 3.1). Branch protection cannot be enabled (free organization), so a red backend job can still be merged, but it is not deployed. The API is redeployed only when `services/api/**` or `deploy.yml` changed since the commit running in production (Section 3.1, PR #100); a merge that changes only other files does not redeploy it.
- **Production test data:** manual tests and the field test write to the production database and spend real AI budget (NFR-12). ~~The reset before the release is part of WBS-13.4 (#39).~~ Since 2026-12-24 the database is not reset; the test leftovers are cleaned up in WBS-13.4 (Section 1, #39, #479).

## Open questions for the review

### Answered on PR #80 (M-01, 2026-12-06)

1. ~~Where is the web application hosted?~~ A separate Railway service in the same project and environment (Section 2.5). Cloudflare Pages was proposed by M-05 and kept as an alternative (*Options considered*).
3. ~~Should `deploy.yml` deploy only after CI is green on `main`?~~ Yes: `workflow_run` and the `head_sha` that CI tested (Section 3.1, PR #87).
4. *(Railway part)* ~~Who owns the Railway account and pays the Hobby plan?~~ M-01: account, payment, usage limit and alert, project invites (M-05, M-03) and the `RAILWAY_TOKEN` GitHub secret (Sections 4.3, 4.6, 5.1).

### Answered on 2026-12-13 (M-01, M-03)

9. ~~How are periodic jobs run in production, starting with `delete_finished_sessions` (auth session cleanup, #79)?~~ Inside the API process: an `asyncio` loop in the FastAPI `lifespan`, the same mechanism as ADR-0013 §3.6 (Section 2.7). Jobs must be safe when two copies overlap during a deploy. To be confirmed in the design review.

### Answered in the meeting of 2026-12-14

4. *(Anthropic part)* ~~Who owns the Anthropic account and has access to its key?~~ M-05, who also sets the application's monthly token budget (Sections 4.6, 5.3, #258).

### Answered on 2026-12-16 (#249, M-01)

4. *(Brevo part)* ~~Who owns the Brevo account and has access to its key?~~ M-01 (Section 4.6).
8. ~~Is a sender domain verified in Brevo for `EMAIL_FROM`, and what is the daily email limit?~~ No domain: a project Gmail address is verified as a single sender (Section 4.6). Free plan, 300 emails per day (Section 5.4).

### Answered in the WBS-17.4 design review (M-01, 2026-12-18)

The design review accepted the setup observed in #43 and the state of production on 2026-12-18 as the team's decisions.

2. ~~Rollback procedure (Section 3.5) and who performs the deployment check after each merge (Section 3.4).~~ The check is automated by `deploy.yml`. M-01 follows up a red check and rolls back, with M-05 as backup, by redeploying the previous deployment in Railway (Sections 3.4, 3.5; [`docs/deploy/railway.md`](../deploy/railway.md) §10).
4. *(remaining part)* ~~Who owns the Google account and has access to its key? How is the 20 USD AI limit split between Claude and Gemini?~~ No Gemini key is set in production, so no Google account is used and the whole 20 USD limit is Claude's. Production runs without a fallback provider (Section 5.2).
5. ~~How do testers install the mobile app with Expo Go (tunnel, EAS Update)?~~ From a development server on a team member's computer, over the LAN or with `--tunnel`; EAS Update is not used (Section 6.2).
6. ~~Railway region, MySQL version, API instance size and volume size; are the database and the Chroma volume backed up?~~ EU West, MySQL 8.4, Railway's default instance size, a 500 MB volume and one replica, as observed in #43. Neither the database nor the volume is backed up; this risk is accepted (Sections 2.3, 2.4, 2.6; *Consequences*).
7. ~~How is `EXTRAS="[ai]"` passed to the Railway build, and is the embedding model downloaded at build time?~~ As observed in #43: a service variable on `api`, and the model is downloaded at image build (Section 2.2).
9. ~~Should a domain be bought and authenticated in Brevo before the demo, so that verification emails stop landing in the İTÜ junk folder (Section 4.6, #249)?~~ No. The verified Gmail sender stays, and users are told to check their junk folder (Section 4.6, #267).
