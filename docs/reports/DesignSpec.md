# Software Engineering — Design Specification

## Cover Page

| **Field** | **Details** |
|----|----|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Design Specification |
| **Project title** | HiveITU |
| **Group name / number** | AI Mağdurları |
| **Group members** | Yusuf Ensar Baştuğ — 150220108; Cemalcan Sağlam — 150220721; Hamza Can — 150220005; Furkan Efe Öztürk — 150230095; Cenk Halis — 150230711 |
| **Instructor** | Prof. Dr. Tolga Ovatman; Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-12-20 |
| **Document version** | 1.0 — final submission (20 December 2026) |

## Change Log

| **Version** | **Date** | **Author(s)** | **Section(s) affected** | **Change type** | **Description of change** |
|----|----|----|----|----|----|
| 0.1 | 2026-12-14 | Furkan Efe Öztürk | All | Added | Initial integrated draft from the Project Plan, Requirements Analysis, Requirements Specification, docs/architecture.md and ADR-0001–0014. Design-review outcomes and remaining diagrams are marked as open items. |
| 0.2 | 2026-12-14 | Furkan Efe Öztürk | All; Appendix B | Updated | Incorporated the 14 December 2026 meeting decisions: 17 December design review, \#216=A budget policy, own-content moderation rule, web scope priority and budget/provider notes. |
| 0.3 | 2026-12-16 | Furkan Efe Öztürk | All; diagrams; Appendices A–B | Updated | Addressed the 15 December review notes: DFD Level 0/1/2, UT actor labels, class and sequence diagrams, code-accurate endpoints, ai_usage/LLMSlots/stop_reason/web-service/fake-ban changes, and traceability. |
| 0.4 | 2026-12-16 | Furkan Efe Öztürk | Sections 3.1–3.2; Appendix B | Updated | Completed class diagrams for all remaining components and sequence diagrams for all remaining use cases; reduced open items to external dependencies. |
| 0.5 | 2026-12-18 | Furkan Efe Öztürk | All; Appendix B | Updated | Updated implementation status against the 18 December main branch (social listings \#23/#24, admin campus/club API \#218, mobile native auth/Explore, web embed/handoff); clarified WBS-17.4 as a written review in progress since 17 December; refreshed the affected component, class, sequence and DFD diagrams. |
| 0.6 | 2026-12-18 | Furkan Efe Öztürk | Front matter; Appendix B | Updated | Recorded WBS-17.4 design-review outcome: ADR-0006–0014 accepted after three TA sessions and the written review of 17–18 December 2026 with no objections; ADR-0012 open questions resolved (#51, PR \#342). Refreshed implementation status after the 18 December merges (#12, \#20, \#27, \#35); petition web screens \#18 merged via PR \#265, leaving only PDF download (FR-16, Should). |
| 1.0 | 2026-12-20 | Furkan Efe Öztürk | All; front matter; §3.3; Appendix B; diagrams | Updated | Final submission after review: corrected \#18 status (petition screens merged in PR \#265; only PDF download FR-16, Should remains), added the Gemini production note (ADR-0004), fixed the P4 DFD outputs and UC-12 components, updated AI_MONTHLY_TOKEN_BUDGET to 4,000,000 from docs/deploy/railway.md, normalised paragraph formatting, removed the working-draft review/open-items blocks and fixed Figures 1, 9 and 10. |

## 1. Introduction

### 1.1 Purpose and scope

This document describes **how HiveITU is designed** to satisfy the requirements in Requirements Specification v1.1. It covers the system architecture, the responsibilities and collaboration of the software components, the low-level class design, representative use-case realisations and the data-flow design. It does not repeat the requirement text, the project schedule or the test plan; these remain in their own deliverables.

The design covers the in-scope HiveITU product: an @itu.edu.tr-only web and mobile platform for course demand, course communities, petitions, study groups, the AI course-document assistant, social listings, campus events and map, check-in badges, notifications, profiles, moderation, administration and cloud deployment. Optional-scope features listed in Project Plan v1.2 §1.1 are outside this design. The Software Test report covers test execution and results.

The design is a target design. By 18 December 2026 the backend modules, database schema, OpenAPI contract, AI layer and deployment pipeline are implemented. The web catalog, course community, study-group, slide-assistant and events screens (#14, \#16, \#20, \#22, \#27), the admin web screens (#35) and the petition web screens (PR \#265) are implemented; only the petition PDF download action (FR-16, Should) remains open under \#18. The social listings API (#23) and web screens (#24) and the admin campus/club management API (#218) are implemented. Mobile native authentication, the Explore map/events screens, check-in/badges and the course WebView handoff (#12) are implemented. Components that are not yet complete are explicitly marked planned or in progress in the diagrams and tables. This distinction prevents the report from claiming that an intended design is already deployed.

The 14 December 2026 team meeting fixed the remaining delivery priority: screens \#14, \#16, \#22 and \#18 were mandatory by 19 December; \#20 and \#35 were the first candidates to drop if the schedule slipped; the Should items \#23, \#24, \#27 and \#218 were decided after the web Must work around 18 December. By 18 December, social listings (#23/#24), admin campus/club management (#218), study groups (#20, PR \#275), mobile course WebView (#12, PR \#325), admin web screens (#35, PRs \#335–#337), the web events calendar (#27, PR \#356) and the web petition screens (#18, PR \#265) are merged; only petition PDF download (FR-16, Should) remains open under \#18. This document records the meeting decisions and the resulting implementation status in Appendix B.

### 1.2 Design goals and constraints

The design is driven by five goals:

1.  **Parallel development with low merge risk.** Five members and their AI agents work on twelve functional areas. A modular monolith with automatic router/model discovery and a public-interface rule (ADR-0001) lets each area evolve independently.

2.  **One contract for three clients.** Web, mobile and the embedded web view use the same REST API. FastAPI schemas generate contracts/openapi.json, and @hiveitu/shared generates the TypeScript types and client (ADR-0002).

3.  **Correctness under partial failure.** The AI providers can fail, the email service can be unavailable and two API instances can overlap during a deploy. Stored answers, fallback providers, fail-open moderation and conditional database updates keep the user-visible behaviour predictable (ADR-0004, ADR-0013, ADR-0014).

4.  **Privacy and security by construction.** Only verified ITU accounts are accepted; authorization is checked on every request; passwords are hashed; sessions are revocable; the device position is read once at check-in and never stored (ADR-0007, ADR-0010).

5.  A small, affordable deployment. One API service, a separate static web service served by Caddy (#248), MySQL 8.4 and a Chroma volume run on Railway Hobby. AI spending is capped at 20 USD per month and logged per call in the ai_usage module; the fake provider is disabled in production (#246) (ADR-0012, NFR-12).

The main constraints are: a five-person team; an eleven-week schedule; one production API instance; a 20 MB PDF limit; a 360 px minimum web width; a 5–10 second comment-refresh target; and a 20 USD monthly AI budget.

### 1.3 Definitions and reference IDs

| **ID family** | **Meaning** |
|----|----|
| T-## | Project task from Project Plan v1.2 |
| D-## | Project deliverable from Project Plan v1.2 |
| WBS-#.# | Work-breakdown activity |
| FR-##, NFR-## | Functional and non-functional requirement from Requirements Specification v1.1 |
| UC-## | Use case from Requirements Analysis v1.0 |
| CMP-## | Software component defined in this document |
| ADR-#### | Architecture decision record under docs/decisions/ |

### 1.4 References

- Project Plan v1.2 (2026-11-26), especially §1.2 deliverables, §1.3–1.4 constraints and WBS-15.4/WBS-17.

- Requirements Specification v1.1 (2026-11-26), FR-01–FR-48 and NFR-01–NFR-13.

- Requirements Analysis v1.0 (2026-11-29), §3 use cases, §4 UI model and §5 data/DFDs.

- docs/architecture.md (2026-12-13), system, request and deployment diagrams.

- ADR-0001–ADR-0014 under docs/decisions/.

- contracts/openapi.json and packages/shared/src/generated/api.d.ts.

## 2. System Architecture

### 2.1 System Architecture Diagram

![Figure 1 — HiveITU system architecture (target design, 20 December 2026)](ds_fig01_hiveitu_system_architecture_target.png)

*Figure 1 — HiveITU system architecture (target design, 20 December 2026)*

The system is a client–API–data architecture with two external service groups: communication services (Brevo for verification email) and AI services (Claude as the primary model; the Gemini fallback is designed but not configured in production — ADR-0004 prod note). Web and mobile clients never access MySQL or Chroma directly. Every request passes through the FastAPI service, which authenticates the user, checks authorization and calls a module. The document assistant is the only feature that reads Chroma; all other modules use MySQL.

#### Internal Components

| **Component** | **Type** | **Responsibility** |
|----|----|----|
| **CMP-01 Web application** | React + Vite + MUI | Student, moderator, club representative and administrator screens; admin panel; /embed/\* routes. |
| **CMP-02 Mobile application** | Expo / React Native | Native auth, map, events, badges, listings, notifications and profile; course features through the embedded web view. |
| **CMP-03 Embedded web view / bridge** | WebView route + typed postMessage bridge | Opens course features without a second login; uses the one-time auth handoff. |
| **CMP-13 Shared packages** | @hiveitu/tokens, @hiveitu/shared | Design tokens; OpenAPI-generated TypeScript types and client. |
| **CMP-04 API core** | FastAPI app.core | Router/model discovery, error envelope, cursor pagination, settings and session dependency. |
| **CMP-05 Auth and users** | auth, users modules | Registration, verification, login/logout, JWT access tokens, rotating refresh tokens, server-side sessions, roles and handoff codes. |
| **CMP-06 Courses and demand** | courses module | Term catalog, sections, instructors, want-to-take demand and CSV import. |
| **CMP-07 Communities, study groups and notifications** | communities, study_groups, notifications modules | Course communities, announcements, threads, comments, polling, groups, invitations, join requests and in-app notifications. |
| **CMP-08 Petitions** | petitions module | Petition creation, signatures, withdrawal, threshold handling, AI-assisted draft and PDF export. |
| **CMP-09 Documents and question cache** | slides module | PDF ingestion, page-tagged chunks, per-course Chroma collection, cited answers, exact/similar question cache and shared question list. |
| **CMP-10 Campus** | locations, events, badges, listings modules | Campus locations, events, map data, check-in radius and badges; social listings API (#23) and web screens (#24) implemented. |
| **CMP-11 Moderation and administration** | moderation, admin modules | Reports, moderation queue, AI content checks, removal/dismissal, user/role administration, CSV uploads, clubs, locations and thresholds. |
| **CMP-12 LLM abstraction** | app.core.llm | Claude primary, Gemini fallback designed but not configured in production (ADR-0004 prod note); fake provider for tests (disabled in production, \#246), concurrency slot limit LLMSlots (#236/#241), stop_reason (#242), JSON/stop_reason and timeouts. |
| **Data stores** | MySQL 8.4; Chroma | Transactional data and migrations; per-course chunk and question-cache vectors. |
| CMP-14 AI usage and budget | ai_usage module | Per-call token records, monthly totals and budget check; budget exhaustion stops paid AI calls (#216=A, \#244). |

#### External Components

| **External component** | **Direction** | **Data exchanged** | **Design note** |
|----|----|----|----|
| **Brevo** (UT-07) | API → Brevo | Verification email and link | Failure leaves the account unverified; the user can request a new link (NFR-09). |
| **Claude API** (UT-06) | API → Claude | Prompt, document chunks, expected JSON or text | Primary LLM in production; timeout and 5xx would trigger the designed fallback, but no Gemini key is configured in production (ADR-0004 prod note), so the request returns LLM_UNAVAILABLE. |
| **Gemini API** (UT-06) | API → Gemini | Same logical request | Designed fallback; not configured in production (ADR-0004 prod note), so no network call is made and usage logging applies only when configured. |
| **Device location** (UT-08) | Mobile → API, once | Latitude and longitude at check-in | The server checks the radius and discards the position; no history is stored (ADR-0010). |
| UT-05 Visitor (actor) | Client → API | Registration request | Prospective student; the @itu.edu.tr domain is a validation constraint, not an external service. |
| UT-03 Club representative (actor) | Client → API | Event publication | Publishes club events (UC-11); club scope is enforced by ClubRepresentative. |

System architecture notes. The arrows show the direction of the initiating call, not the direction of every response. Clients call /api/v1 over HTTPS with a Bearer access token; the API returns JSON or the standard error envelope. MySQL is the system of record for users, courses, communities, petitions, documents metadata, moderation and AI usage. Chroma stores only embeddings and retrieval metadata; a hit is always checked against MySQL before reuse. The API is the only component that holds secrets for Brevo and Claude (the Gemini key is not configured in production).

Architectural decisions and constraints. The modular monolith (ADR-0001) is chosen over microservices because the team is small and Railway Hobby would make service discovery, deployment and observability disproportionate. Module isolation is enforced by tests/test_architecture.py: a module may import only another module's public.py. The OpenAPI-first contract (ADR-0002) prevents silent drift between backend and clients. The hybrid client design (ADR-0003) keeps native mobile screens for campus features while reusing the web course screens in a WebView; the one-time handoff avoids putting a JWT in a URL. The API is intentionally stateless at the edge but stateful in the session table: an access JWT is short-lived and a server-side AuthSession can be revoked (ADR-0007). Deployment is a Railway project with an API service, a separate static web service with Caddy (#248), MySQL 8.4 and a Chroma volume; production rejects the fake LLM provider (#246), and ADR-0012 §2.5 records the web service.

### 2.2 Component (Package) Diagram

![Figure 2 — Component (package) diagram with CMP IDs](ds_fig02_component_package_diagram_with.png)

*Figure 2 — Component (package) diagram with CMP IDs*

Component diagram notes. The diagram groups the system by deployable boundary and by module. CMP-01, CMP-02 and CMP-03 are separate client entry points but share CMP-13; this is why a single generated client can serve web, mobile and the embedded view. CMP-04 is the only entry point into the backend. Each feature module exposes a small public interface and owns its router, service, models and tests. CMP-12 is a cross-cutting adapter: modules call it, but they never import the Anthropic or Google SDKs directly. CMP-14 (ai_usage) owns per-call token records and the monthly budget check. MySQL and Chroma sit behind module services; no client sees them.

#### Component and Service Responsibilities

| **CMP** | **Component** | **Inputs** | **Outputs** | **Main collaborators** |
|----|----|----|----|----|
| CMP-01 | Web app | User actions, REST responses | Screens, requests | CMP-13, CMP-04 |
| CMP-02 | Mobile app | User actions, REST responses, device location | Native screens, requests | CMP-13, CMP-04, CMP-03 |
| CMP-03 | Embed / bridge | Handoff code, WebView route | Session exchange, bridge events | CMP-05, CMP-01 |
| CMP-04 | API core | HTTP request | CurrentUser, Page, error envelope | All modules |
| CMP-05 | Auth and users | Credentials, handoff code, role changes | Session, JWT, user profile | CMP-04, MySQL, Brevo |
| CMP-06 | Courses | CSV, demand changes, search | Catalog, counts | CMP-04, MySQL |
| CMP-07 | Communities and groups | Thread/comment/group actions | Posts, membership, notifications | CMP-04, CMP-11, MySQL |
| CMP-08 | Petitions | Petition data, signature, draft request | Petition, PDF, draft text | CMP-04, CMP-12, MySQL |
| CMP-09 | Documents | PDF, question, report action | Cited answer, Q&A list, vectors | CMP-04, CMP-12, MySQL, Chroma |
| CMP-10 | Campus | Check-in position, event/listing data | Events, map, badges, listings | CMP-04, MySQL |
| CMP-11 | Moderation and admin | Reports, AI flags, admin actions | Queue state, removed content, users/roles | CMP-04, CMP-12, MySQL |
| CMP-12 | LLM adapter | Prompt, system message | Text/JSON, stop_reason, concurrency slot | Claude (primary), Gemini (designed fallback); CMP-14 |
| CMP-13 | Shared packages | OpenAPI contract, tokens | Types, client, theme tokens | CMP-01, CMP-02, CMP-03 |
| CMP-14 | AI usage and budget | LLM result, month | AIUsageRecord, monthly total, budget status | CMP-04, CMP-12, MySQL |

## 3. Low Level Design

This section explains how the components in Section 2 are implemented and how they collaborate to realise the use cases. The class diagrams use representative classes; the full implementation also contains schemas, repositories and test doubles that are not shown to keep the diagrams readable.

### 3.1 Class Diagrams

#### 3.1.1 Document Assistant and Question Cache (CMP-09)

![Figure 3 — Class diagram for the document assistant and question cache](ds_fig03_class_diagram_for_the.png)

*Figure 3 — Class diagram for the document assistant and question cache*

CourseDocument is the document header and current version. DocumentQA is one distinct question per document version; question_hash is the unique key with document_id and document_version, and answer_version is the moderation identity. slides/documents.py, slides/service.py and slides/qcache.py are function modules, not classes: documents handles ingestion and replacement, service handles retrieval and answer assembly, and qcache implements exact → similar with page check → miss. VectorStore (chunks) and QuestionCacheVectors (question vectors) are separate protocols, each with InMemory and Chroma implementations. LLMService is the only class that knows about providers; AIUsageRecord (ai_usage module) stores module, operation, provider, model, input_tokens, output_tokens, subject_type and subject_id, without question or answer text.

The important design rule is visible in the relationships: a CourseDocument owns many DocumentQA rows, but a row is reusable only while is_stale = false and is_removed = false. A replaced document increments document_version and marks earlier rows stale; a removed answer keeps the row for ask_count history but clears reuse and hides the text. The QuestionCache never trusts a vector alone: every candidate is re-read from MySQL and checked for document, version, removal and staleness.

#### 3.1.2 Authentication, Roles and Moderation (CMP-05/CMP-11)

![Figure 4 — Class diagram for authentication, roles and moderation](ds_fig04_class_diagram_for_authentication.png)

*Figure 4 — Class diagram for authentication, roles and moderation*

User holds identity and verification state (email_verified_at, status, session_version); AuthSession holds the revocable client session (client, refresh_token_hash, session_version, expires_at, revoked_at). UsedRefreshToken and EmailVerification are separate tables. UserRole is only (user_id, role); community scope lives in CommunityModerator and club scope in ClubRepresentative. A role change is read from the database on the next request, and suspension increments session_version, invalidating open sessions (FR-43). ModerationItem is the queue row (state, report_count, removed_by, removed_text); ModerationReport is one user report; ModerationCheck is the AI-check state. ModerationService commits the business transaction first and calls NotificationService after commit, so a notification failure cannot undo a moderation decision.

#### 3.1.3 Class design coverage

| **Component** | **Key classes / interfaces** | **Diagram status** |
|----|----|----|
| CMP-05 / CMP-11 | User, AuthSession, UsedRefreshToken, EmailVerification, UserRole, CommunityModerator, ClubRepresentative, ModerationItem, ModerationReport, ModerationCheck, NotificationService | Detailed in Section 3.1.2 |
| CMP-09 | CourseDocument, DocumentQA, VectorStore (Protocol), QuestionCacheVectors (Protocol), slides.documents, slides.service, slides.qcache, LLMService, AIUsageRecord | Detailed in Section 3.1.1 |
| CMP-01 / CMP-02 / CMP-03 | App shell, feature route modules, API client, auth provider, embed bridge | Detailed in Section 3.1.4 |
| CMP-04 | AppError hierarchy, CursorParams, Page, paginate, discovery functions | Detailed in Section 3.1.4 |
| CMP-06 | Course, CourseSection, CourseDemand, CSV importer | Detailed in Section 3.1.4 |
| CMP-07 | Community, CommunityThread, ThreadComment, StudyGroup, StudyGroupRequest, Notification | Detailed in Section 3.1.4 |
| CMP-08 | Petition, PetitionSignature, draft prompt adapter, PDF renderer | Detailed in Section 3.1.4 |
| CMP-10 | Club, CampusLocation, Event, CheckIn, Badge/UserBadge/BadgeProgress, Listing | Detailed in Section 3.1.4 |
| CMP-12 | LLMService, LLMSlots, LLMResult, stop_reason, LLMUnavailableError | Detailed in Section 3.1.4 |
| CMP-14 | AIUsageRecord, record_usage, monthly_usage, budget_exhausted | Detailed in Section 3.1.4 |
| CMP-13 | createApiClient, ApiClient, AuthTokens, UnauthorizedReason, generated api.d.ts, design tokens | Detailed in Section 3.1.4 |

#### 3.1.4 Class Diagrams for Remaining Components

##### CMP-01 — Web application

![Figure CMP-01 — Web application class diagram](ds_cmp_01_web_application_class.png)

*Figure CMP-01 — Web application class diagram*

Web pages use the shared ApiClient and feature route modules; AuthStorage owns the browser token lifecycle.

##### CMP-02 — Mobile application

![Figure CMP-02 — Mobile application class diagram](ds_cmp_02_mobile_application_class.png)

*Figure CMP-02 — Mobile application class diagram*

Native screens keep SecureStore tokens; course features are opened through the WebView handoff route.

##### CMP-03 — Embedded web view / bridge

![Figure CMP-03 — Embedded web view / bridge class diagram](ds_cmp_03_embedded_web_view.png)

*Figure CMP-03 — Embedded web view / bridge class diagram*

Embed routes are registered from each feature's embed: true flag; session expiry is reported to the mobile host.

##### CMP-13 — Shared packages

![Figure CMP-13 — Shared packages class diagram](ds_cmp_13_shared_packages_class.png)

*Figure CMP-13 — Shared packages class diagram*

One typed client serves web, mobile and embed; token refresh is single-flight and retries a rotated token once.

##### CMP-04 — API core

![Figure CMP-04 — API core class diagram](ds_cmp_04_api_core_class.png)

*Figure CMP-04 — API core class diagram*

AppError subclasses are rendered through the standard envelope; discovery loads module routers and models automatically.

##### CMP-06 — Courses and demand

![Figure CMP-06 — Courses and demand class diagram](ds_cmp_06_courses_and_demand.png)

*Figure CMP-06 — Courses and demand class diagram*

Terms own courses; courses own sections; CourseDemand stores one user/course choice with an optional preferred section.

##### CMP-07 — Communities, study groups and notifications

![Figure CMP-07 — Communities, study groups and notifications class diagram](ds_cmp_07_communities_study_groups.png)

*Figure CMP-07 — Communities, study groups and notifications class diagram*

Communities scope announcements, threads and groups; polling uses updated_at; notifications are emitted after commit.

##### CMP-08 — Petitions

![Figure CMP-08 — Petitions class diagram](ds_cmp_08_petitions_class_diagram.png)

*Figure CMP-08 — Petitions class diagram*

Signatures are unique per petition/user; the AI draft is synchronous and never stored; threshold crossing may open a community.

##### CMP-10 — Campus

![Figure CMP-10 — Campus class diagram](ds_cmp_10_campus_class_diagram.png)

*Figure CMP-10 — Campus class diagram*

Events require a club representative or admin; check-ins read position once and award badges; social listings (#23) and their web screens (#24) are implemented with capacity checks and join/leave.

##### CMP-12 — LLM abstraction

![Figure CMP-12 — LLM abstraction class diagram](ds_cmp_12_llm_abstraction_class.png)

*Figure CMP-12 — LLM abstraction class diagram*

LLMService falls back from primary to Gemini on retryable errors in code; production has no Gemini key, so a Claude failure returns LLM_UNAVAILABLE (ADR-0004 prod note). LLMSlots bounds concurrency and FakeProvider is tests-only.

##### CMP-14 — AI usage and budget

![Figure CMP-14 — AI usage and budget class diagram](ds_cmp_14_ai_usage_and.png)

*Figure CMP-14 — AI usage and budget class diagram*

Each call produces one AIUsageRecord; monthly totals exclude the fake provider and drive the budget check.

### 3.2 Sequence or Collaboration Diagrams

#### 3.2.1 Use Case Design Coverage Matrix

| **Use case ID** | **Use case name** | **Related FR(s)** | **Participating component(s)** | **Diagram reference** |
|----|----|----|----|----|
| UC-01 | Register and Verify Account | FR-01, FR-02 | CMP-01, CMP-05, CMP-13 | Section 3.2.2 |
| UC-02 | Log In | FR-03–FR-05, FR-43 | CMP-01/02/03, CMP-05 | Section 3.2.5 |
| UC-03 | Mark Wanted Courses and View Demand | FR-06–FR-08 | CMP-01/02/03, CMP-06 | Section 3.2.5 |
| UC-04 | Take Part in a Course Community | FR-09–FR-12, FR-36, FR-41 | CMP-01/02/03, CMP-07, CMP-11 | Section 3.2.5 |
| UC-05 | Create and Sign a Petition | FR-13–FR-16 | CMP-01/02, CMP-08, CMP-12 | Section 3.2.5 |
| UC-06 | Propose an Unoffered Course | FR-13, FR-14, FR-17, FR-36, FR-46 | CMP-01/02, CMP-07, CMP-08, CMP-11 | Section 3.2.5 |
| UC-07 | Manage a Study Group | FR-18–FR-21, FR-36 | CMP-01/02/03, CMP-07 | Section 3.2.5 |
| UC-08 | Ask a Course Document | FR-23–FR-25, FR-27, FR-40 | CMP-01/03, CMP-09, CMP-11, CMP-12 | Section 3.2.3 |
| UC-09 | Add Course Documents | FR-22, FR-26 | CMP-01, CMP-09, CMP-11 | Section 3.2.5 |
| UC-10 | Create and Join a Listing | FR-28, FR-29, FR-36, FR-41 | CMP-01/02, CMP-10, CMP-11 | Section 3.2.5 |
| UC-11 | Publish an Event | FR-30 | CMP-01, CMP-10 | Section 3.2.5 |
| UC-12 | Browse Events | FR-31, FR-32 | CMP-01/02, CMP-10 | Section 3.2.5 |
| UC-13 | Check In and Earn Badges | FR-33–FR-36 | CMP-02, CMP-10 | Section 3.2.5 |
| UC-14 | View Notifications and Profile | FR-36–FR-38, FR-48 | CMP-01/02/03, CMP-07 | Section 3.2.5 |
| UC-15 | Report and Moderate Content | FR-24, FR-36, FR-40–FR-42 | CMP-01, CMP-09, CMP-11, CMP-12 | Section 3.2.4 |
| UC-16 | Administer Users, Courses and Locations | FR-04, FR-43–FR-47 | CMP-01, CMP-06, CMP-10, CMP-11 | Section 3.2.5 |
| UC-17 | Use Course Features in the Mobile App | FR-05, FR-39 | CMP-02, CMP-03, CMP-05 | Section 3.2.5 |

#### 3.2.2 UC-01 — Register and Verify Account

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-01 |
| **Use case name** | Register and Verify Account |
| **Related Project Plan task(s)** | T-01; WBS-1.1–1.5 |
| **Related functional requirement(s)** | FR-01, FR-02 |
| **Actor(s)** | Prospective student (UT-05); UT-07 Brevo |
| **Participating components** | CMP-01, CMP-05, CMP-13, MySQL, Brevo |
| **Pre-condition(s)** | The person has an @itu.edu.tr mailbox. |
| **Post-condition(s)** | A verified account exists; the user can log in. |

![Figure 5 — UC-01 registration and verification sequence](ds_fig05_uc_01_registration_and.png)

*Figure 5 — UC-01 registration and verification sequence*

Main success flow. The student submits name, ITU email and password from the web form (CMP-01). The form calls POST /api/v1/auth/register through the generated client (CMP-13). AuthService validates the domain and password policy, creates an unverified User, writes EmailVerification, and asks the email adapter to send a verification link; the response carries verification_email_sent (false when Brevo is unavailable). Brevo accepts the message and the API returns 201. The student opens the link at /verify-email?token=...; the web calls POST /api/v1/auth/verify-email with the token and the account password. AuthService checks expiry and single use, verifies the password, marks email_verified_at and returns the login screen. Resend is available at POST /api/v1/auth/resend-verification.

Alternative and exception flows. If the email is already registered, the API offers login or, when the account is still unverified, a resend. Login checks the password first: a wrong password returns 401 INVALID_CREDENTIALS; a correct password for an unverified account returns 403 EMAIL_NOT_VERIFIED with can_resend_verification=true, and the login page keeps the resend path visible. If an expired verification link is opened, the backend sends a new link and returns VERIFICATION_LINK_EXPIRED with new_link_sent=true; the page reports that a new link was sent. A non-ITU address is rejected before an account is created. If Brevo is unavailable, the account stays unverified and the user can resend later (NFR-09).

#### 3.2.3 UC-08 — Ask a Course Document

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-08 |
| **Use case name** | Ask a Course Document |
| **Related Project Plan task(s)** | T-06; WBS-6.2–6.7 |
| **Related functional requirement(s)** | FR-23, FR-24, FR-25, FR-27, FR-40 |
| **Actor(s)** | Student; UT-06 AI service (only on a miss) |
| **Participating components** | CMP-01/03, CMP-09, CMP-11, CMP-12, CMP-14, MySQL, Chroma |
| **Pre-condition(s)** | The user is a community member; the document exists and is not removed. |
| **Post-condition(s)** | A cited or “not covered” answer is returned; a new answer is stored and listed. |

![Figure 6 — UC-08 ask-a-document sequence](ds_fig06_uc_08_ask_a.png)

*Figure 6 — UC-08 ask-a-document sequence*

Main success flow. The member opens the document; the UI calls GET /api/v1/slides/documents/{id}/questions and shows the current-version list, most asked first, then earlier-version questions in a separate collapsed section. The member asks a question; the UI calls POST /api/v1/slides/documents/{id}/questions. SlidesService validates membership and the active document, then asks QuestionCache for an exact match. If none, it embeds the question and searches QuestionCacheVectors for the top candidates; for each candidate it runs a local chunk retrieval and applies the page check. A valid hit increments ask_count and returns the stored answer without an AI call. On a miss, it retrieves chunks from the current document version only from Chroma, builds the versioned prompt, calls LLMService, validates the answer and records AIUsageRecord; a complete answer is cached with its vector and answer_version.

Alternative and exception flows. If the exact or similar answer was removed or is stale, the cache treats it as a miss and a new answer is generated; if the same row was removed, the row is updated with answer_version + 1 rather than duplicated. If retrieval is below threshold, the service returns and stores the fixed “not covered” answer without calling the LLM. Stored answers and “not covered” responses still work when AI is unavailable (NFR-09). On an AI miss, three 503 cases are explicit: the monthly budget is exhausted (#244), all LLMSlots concurrency slots are busy (#241), or the provider returns an incomplete/rejected answer (#247, stop_reason); the usage record is written when a call was made, but a partial/rejected answer is not cached. A non-member receives 403 NOT_COMMUNITY_MEMBER. A member can report a wrong answer via POST /api/v1/reports with item_type: answer, item_id: qa_id and answer_version, routing to UC-15.

#### 3.2.4 UC-15 — Report and Moderate Content

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-15 |
| **Use case name** | Report and Moderate Content |
| **Related Project Plan task(s)** | T-12; WBS-12.1–12.3; document answers also T-06 |
| **Related functional requirement(s)** | FR-24, FR-36, FR-40, FR-41, FR-42 |
| **Actor(s)** | Student; community moderator; administrator; UT-06 AI service |
| **Participating components** | CMP-01, CMP-09, CMP-11, CMP-12, MySQL |
| **Pre-condition(s)** | The reporter is logged in; the moderator is assigned to the community, or is an administrator. |
| **Post-condition(s)** | The item is removed or dismissed; the author is notified; a removed assistant answer is no longer reused. |

![Figure 7 — UC-15 report and moderate sequence](ds_fig07_uc_15_report_and.png)

*Figure 7 — UC-15 report and moderate sequence*

Main success flow. A student reports a listing, thread, comment or assistant answer with a reason. POST /api/v1/reports validates the target, the reporting scope and, for an answer, the current answer_version. ModerationService writes a ModerationReport and routes it to the community moderators or, for listings, only to administrators; reporting does not send a moderator queue notification. The moderator opens the queue; GET /api/v1/moderation/queue returns the reported item with its text and reason. The moderator removes it via POST /api/v1/moderation/items/{id}/remove; the service marks the ModerationItem removed (or, for an answer, sets is_removed), writes the moderation record, commits the business transaction and then calls NotificationService for the author. Removed content is rendered as “removed by a moderator”; a removed answer is no longer reusable.

Alternative and exception flows. New listings, threads and comments are first published and then checked in the background (FR-41). A suspicious item stays visible and is queued; if the AI check is unavailable, the item is marked unchecked and remains published. A moderator may dismiss a report via POST /api/v1/moderation/items/{id}/dismiss without removal. A moderator cannot decide on their own content: the item remains visible in the queue, but remove/dismiss returns 403 CANNOT_MODERATE_OWN_ITEM (ADR-0013 §6.8). If the reported answer was regenerated, the old answer_version is rejected with ANSWER_VERSION_OUTDATED, and the student can report the current version. A removed document deletes its DocumentQA rows; a removed answer keeps the row for history but clears reuse. The author notification is sent after commit, never inside the business transaction.

#### 3.2.5 Sequence Diagrams for Remaining Use Cases

| **UC** | **Design summary** | **Components** | **Diagram** |
|----|----|----|----|
| UC-02 Log In | Validate credentials, create a server session, issue a short access JWT and a rotating refresh token; mobile uses SecureStore. | CMP-01/02/03, CMP-05 | Section 3.2.5 |
| UC-03 Catalog and Demand | Search the current term; toggle a want-to-take row and optional preferred section; recompute counts. | CMP-01/02/03, CMP-06 | Section 3.2.5 |
| UC-04 Community | Open/join community; publish announcement, thread or comment; poll comments with server since; auto-check in background. | CMP-01/02/03, CMP-07, CMP-11 | Section 3.2.5 |
| UC-05 Petition | Create a petition, optionally request an AI draft (#244 budget and \#247 stop_reason may return 503), sign or withdraw, export PDF. | CMP-01/02, CMP-08, CMP-12 | Section 3.2.5 |
| UC-06 Unoffered Course | Create an unoffered-course petition; at the administrator threshold create a community and enrol signers. | CMP-01/02, CMP-07, CMP-08, CMP-11 | Section 3.2.5 |
| UC-07 Study Group | Create public/private group; invite, request, accept, decline or remove; members-only thread. | CMP-01/02/03, CMP-07 | Section 3.2.5 |
| UC-09 Add Documents | Moderator uploads a PDF with sharing consent; ingest page-tagged chunks; replace marks old Q&As stale; remove deletes rows and vectors. | CMP-01, CMP-09, CMP-11 | Section 3.2.5 |
| UC-10 Listing | Create a future listing with capacity; auto-check; join/leave; notify creator. | CMP-01/02, CMP-10, CMP-11 | Section 3.2.5 |
| UC-11 Publish Event | Club representative or administrator enters title, description, start/end and campus location. | CMP-01, CMP-10 | Section 3.2.5 |
| UC-12 Browse Events | Week calendar and map pins; “happening now” filter; empty state. | CMP-01/02, CMP-10 | Section 3.2.5 |
| UC-13 Check-in | Read position once; server-side Haversine radius check; award first-location and activity badges; discard position. | CMP-02, CMP-10 | Section 3.2.5 |
| UC-14 Notifications/Profile | Newest-first alerts, unread markers, mark-all-read, profile badges/communities/listings, hide location badges. | CMP-01/02/03, CMP-07 | Section 3.2.5 |
| UC-16 Admin | CSV upload with rejected-row report; users/roles/suspension; clubs/locations; unoffered threshold. | CMP-01, CMP-06, CMP-10, CMP-11 | Section 3.2.5 |
| UC-17 Mobile Course Access | Mobile obtains a one-time handoff code; WebView exchanges it for a session; expired session returns to login or asks the mobile host to re-handoff. | CMP-02, CMP-03, CMP-05 | Section 3.2.5 |

The diagrams below complete the use-case coverage. Each uses the actual API routes and module operations; a brief flow note after each diagram records the main alternatives and resulting state.

##### UC-02 — Log In

![Figure UC-02 — Log In sequence diagram](ds_uc_02_log_in_sequence.png)

*Figure UC-02 — Log In sequence diagram*

Wrong credentials return 401; unverified accounts return 403 EMAIL_NOT_VERIFIED with resend; suspended accounts return 403 ACCOUNT_SUSPENDED. Successful login creates AuthSession and returns a short access JWT plus a rotating refresh token.

##### UC-03 — Mark Wanted Courses and View Demand

![Figure UC-03 — Mark Wanted Courses and View Demand sequence diagram](ds_uc_03_mark_wanted_courses.png)

*Figure UC-03 — Mark Wanted Courses and View Demand sequence diagram*

The current term catalogue is filtered by search; PUT demand upserts one CourseDemand, optionally records the preferred CRN and returns recomputed counts. DELETE removes the user's demand.

##### UC-04 — Take Part in a Course Community

![Figure UC-04 — Take Part in a Course Community sequence diagram](ds_uc_04_take_part_in.png)

*Figure UC-04 — Take Part in a Course Community sequence diagram*

Posting a thread/comment publishes first and queues the background AI check; comments are polled with the server token and the 2-second settle window.

##### UC-05 — Create and Sign a Petition

![Figure UC-05 — Create and Sign a Petition sequence diagram](ds_uc_05_create_and_sign.png)

*Figure UC-05 — Create and Sign a Petition sequence diagram*

The optional draft calls the LLM under LLMSlots and records usage; budget exhaustion, slot saturation or an incomplete answer returns 503 and is not stored. Signing increments the count and may open a community at the threshold.

##### UC-06 — Propose an Unoffered Course

![Figure UC-06 — Propose an Unoffered Course sequence diagram](ds_uc_06_propose_an_unoffered.png)

*Figure UC-06 — Propose an Unoffered Course sequence diagram*

The unoffered-course petition creates a Community when the administrator threshold is reached; signers are enrolled and notified after the business commit.

##### UC-07 — Manage a Study Group

![Figure UC-07 — Manage a Study Group sequence diagram](ds_uc_07_manage_a_study.png)

*Figure UC-07 — Manage a Study Group sequence diagram*

Public groups support direct join; private groups use invitations and join requests. Members-only threads post GroupMessage and notify the target after commit.

##### UC-09 — Add Course Documents

![Figure UC-09 — Add Course Documents sequence diagram](ds_uc_09_add_course_documents.png)

*Figure UC-09 — Add Course Documents sequence diagram*

Upload validates size and sharing consent before indexing. Replacement increments document_version, marks earlier Q&As stale and replaces vectors; removal deletes DocumentQA rows and vectors.

##### UC-10 — Create and Join a Listing

![Figure UC-10 — Create and Join a Listing sequence diagram](ds_uc_10_create_and_join.png)

*Figure UC-10 — Create and Join a Listing sequence diagram*

Listings are implemented in \#23/#24: they stay visible while the background AI check runs, capacity is checked under a lock on join, and the creator is notified after commit.

##### UC-11 — Publish an Event

![Figure UC-11 — Publish an Event sequence diagram](ds_uc_11_publish_an_event.png)

*Figure UC-11 — Publish an Event sequence diagram*

Only a club representative or an administrator can create or manage an event; time range and active location are validated before publishing or cancelling.

##### UC-12 — Browse Events

![Figure UC-12 — Browse Events sequence diagram](ds_uc_12_browse_events_sequence.png)

*Figure UC-12 — Browse Events sequence diagram*

The week calendar and map query events by date range and optional happening-now filter; empty results render the empty state.

##### UC-13 — Check In and Earn Badges

![Figure UC-13 — Check In and Earn Badges sequence diagram](ds_uc_13_check_in_and.png)

*Figure UC-13 — Check In and Earn Badges sequence diagram*

The device position is sent once and checked with the server-side Haversine radius. A successful daily check-in updates progress and awards first-location/activity badges; coordinates are discarded.

##### UC-14 — View Notifications and Profile

![Figure UC-14 — View Notifications and Profile sequence diagram](ds_uc_14_view_notifications_and.png)

*Figure UC-14 — View Notifications and Profile sequence diagram*

Notifications are listed newest-first with unread counts and mark-read actions. Profile returns roles, badges and communities; location badges can be hidden per privacy setting.

##### UC-16 — Administer Users, Courses and Locations

![Figure UC-16 — Administer Users, Courses and Locations sequence diagram](ds_uc_16_administer_users_courses.png)

*Figure UC-16 — Administer Users, Courses and Locations sequence diagram*

Role, status and demo changes lock the target user; suspension increments session_version. CSV import reports rejected rows per row; threshold, clubs and locations are admin-managed.

##### UC-17 — Use Course Features in the Mobile App

![Figure UC-17 — Use Course Features in the Mobile App sequence diagram](ds_uc_17_use_course_features.png)

*Figure UC-17 — Use Course Features in the Mobile App sequence diagram*

The mobile app requests a one-time handoff code, opens /embed/\* in the WebView, and the WebView exchanges the code for a web session. Expired sessions notify the mobile host for a fresh handoff.

### 3.3 Data Flow Diagram

#### 3.3.1 Level 0 — Context Diagram

![Figure 8 — DFD Level 0 context diagram](ds_fig08_dfd_level_0_context.png)

*Figure 8 — DFD Level 0 context diagram*

Diagram notes. The system boundary contains the web and mobile clients, the API, MySQL and Chroma. UT-01 students exchange course, community, petition, Q&A, listing, event, check-in and report data. UT-02 moderators exchange announcements, documents and moderation decisions. UT-03 club representatives publish events. UT-04 administrators exchange users, courses, locations, clubs and thresholds. UT-05 is the prospective visitor who registers; the @itu.edu.tr domain is a validation constraint, not a separate external entity. UT-06 is the AI service; UT-07 is Brevo for verification email; UT-08 is the device position, read once. The internal design adds the question-cache store and the moderation/AI flow inside the system boundary.

#### 3.3.2 Level 1 — Main System Processes

| **Process ID** | **Process name** | **Input data flows** | **Output data flows** | **Data store(s)** | **Related FR / UC** |
|----|----|----|----|----|----|
| P1 | Accounts and sessions | Registration, credentials, verification link, handoff code | Session, JWT, user profile | D1 Users, roles, sessions | FR-01–05, 43; UC-01/02 |
| P2 | Catalog and demand | CSV, search, demand toggle | Catalog, counts, rejected rows | D2 Courses and demand | FR-06–08, 44; UC-03/16 |
| P3 | Communities and groups | Thread/comment/group actions | Posts, membership, comment polling | D3 Communities and groups | FR-09–12, 18–21; UC-04/07 |
| P4 | Collective petitions | Petition data, signature, AI draft request | Petition, signature count, AI draft text, PDF, community opened at threshold. | D4 Petitions and configuration | FR-13–17, 46; UC-05/06 |
| P5 | AI document assistant | PDF, question, report | Cited answer, shared Q&A list, vectors | D5 MySQL Documents/Q&As/AI usage; Chroma vectors | FR-22–27, 40; UC-08/09 |
| P6 | Listings and events | Listing/event data, filters | Listings, calendar, map pins | D6 Campus data | FR-28–32; UC-10–12 |
| P7 | Check-ins and badges | Position once, location choice | Check-in, badges, notification | D6 Campus data | FR-33–36; UC-13 |
| P8 | Notifications, profiles and moderation | Reports, AI flags, admin actions | Queue, removed content, alerts, profiles | D1/D3/D5/D6/D7 | FR-36–38, 40–48; UC-14–16 |

Diagram notes. The Level 1 diagram connects processes P1–P8, data stores D1–D7, Chroma and the external services UT-06/UT-07/UT-08; the Section 3.3.2 table is the authoritative flow list. The design adds the question-cache lookup before any AI call and the moderation hand-off for a reported answer, both detailed in the Level 2 P5 diagram.

![Figure 9 — DFD Level 1 main system processes (design baseline)](ds_fig09_dfd_level_1_main.png)

*Figure 9 — DFD Level 1 main system processes (design baseline)*

#### 3.3.3 Level 2 — P5 Serve AI Document Assistant

![Figure 10 — DFD Level 2 for the AI document assistant](ds_fig10_dfd_level_2_for.png)

*Figure 10 — DFD Level 2 for the AI document assistant*

| **Field** | **Description** |
|----|----|
| **Parent process ID and name** | P5 — AI document assistant |
| **Related Project Plan subtask** | T-06; WBS-6.1–6.7 |
| **Related use case(s)** | UC-08, UC-09; UC-15 for a reported answer |
| **Related functional requirement(s)** | FR-22–FR-27, FR-40 |
| **Reason for decomposition** | Ingestion, cache lookup, LLM answering, shared-question listing and moderation are separate data transformations with different failure modes and stores. |

| **Subprocess ID** | **Subprocess name** | **Input data** | **Output data** | **Purpose** |
|----|----|----|----|----|
| P5.1 | Validate and index PDF | PDF bytes, title, consent | Document row, page-tagged chunks, embeddings | Enforce 20 MB/PDF/consent; extract text; store chunks in the per-course collection. |
| P5.2 | Check membership and cache | User, document, question | Cached answer or miss | Exact and similar lookup with page check; membership/role check. |
| P5.3 | Answer from document | Question, current-version chunks | Cited answer, “not covered”, usage | Build the versioned prompt; check budget/LLMSlots, call LLM only on a miss, validate citations and stop_reason. |
| P5.4 | Serve shared Q&As | Document, page/cursor | Current/stale list, report route | Most-asked-first list; removed answer placeholder; report action. |

Diagram notes. P5.2 reads D3 (membership), D5 MySQL (DocumentQA and counters) and Chroma (question vectors and chunks). A hit writes only the counters (ask_count, last_asked_at); a miss writes a new row in D5 and its vector in Chroma. P5.3 calls UT-06 directly (P5.3 ↔ UT-06), not through D3, and writes the answer plus AIUsageRecord to D5. P5.4 reads D5 and never returns removed answer text. A report leaves P5 and enters P8. The Level 2 boundary balances with Level 1: the external inputs (PDF, question, report) and outputs (answer, list, usage record) are preserved; D3, D5 MySQL and Chroma are shown separately.

#### DFD Updates from Requirements Analysis

| **Diagram / process affected** | **Change from Requirements Analysis** | **Reason** | **Related requirement/component** |
|----|----|----|----|
| P5 — AI document assistant | Split P5.2/P5.3 and add exact/similar cache lookup before the LLM call | FR-24; ADR-0006; question cache implementation | FR-24, CMP-09 |
| P5.4 — Shared Q&As | Add current-version vs stale ordering; hide removed answer text | FR-25, FR-26, FR-42; ADR-0006 §5 | FR-25/26, CMP-09 |
| P8 — Moderation | Add answer-version identity and the unchecked/retry path | FR-24, FR-41, FR-42; ADR-0013 | FR-40–42, CMP-11 |
| P4 — Petitions | Add AI draft as a synchronous external call that is not stored | FR-15; ADR-0004/ADR-0013 | FR-15, CMP-08/CMP-12 |
| P1/P3/P8 — notifications | Notify after commit, not inside the main transaction | ADR-0009/ADR-0013 | FR-36, CMP-07/CMP-11 |
| All processes | Session/role check on every request; one API instance but conditional updates during deploy | NFR-01; ADR-0007/ADR-0014 | NFR-01, CMP-04 |
| P5 — AI budget, concurrency and stop_reason | Budget exhaustion (#244), LLMSlots saturation (#236/#241) and incomplete/rejected answers (#242/#247) return 503 or are not cached | NFR-12; ADR-0004/ADR-0013 | AI usage (CMP-14), CMP-09/CMP-12 |
| Deployment | Separate static web service with Caddy (#248); fake provider rejected in production (#246) | ADR-0012; NFR-09 | CMP-01, deployment |

## Appendix A — API Surface Summary

The full contract is contracts/openapi.json. All paths below are under /api/v1 and the prefix is shown explicitly for clarity. This table groups the main endpoints; it is not a duplicate of the generated API reference.

| **Area** | **Main endpoints** | **Notes** |
|----|----|----|
| Auth | POST /api/v1/auth/register, /api/v1/auth/verify-email, /api/v1/auth/resend-verification, /api/v1/auth/login, /api/v1/auth/refresh, /api/v1/auth/logout, /api/v1/auth/handoff, /api/v1/auth/handoff/exchange | Bearer access JWT; rotating refresh token; one-time handoff; verification requires token + password; verification_email_sent and new_link_sent flags. |
| Users/roles | GET /users/me, admin user/role/suspension endpoints | Role changes apply on the next request; suspension revokes sessions. |
| Courses | GET /courses, demand toggle/remove, admin CSV upload | Cursor lists; CSV errors are reported per row. |
| Communities | course community, membership, announcements, threads, comments, ?since= polling | Polling uses a server token and a 2-second settle window. |
| Study groups | group create/list, invite, request, accept/decline, members, thread | Public join or private request. |
| Petitions | create/list, sign/withdraw, PDF export, POST /petitions/draft | Draft is editable and not stored; 60 s may be needed. |
| Documents | GET/POST /api/v1/slides/courses/{course_id}/documents, PUT /api/v1/slides/documents/{document_id}/file, DELETE /api/v1/slides/documents/{document_id}, GET/POST /api/v1/slides/documents/{document_id}/questions | PDF ≤20 MB; answer only from opened document; shared Q&A list; Chroma vectors and MySQL cache. |
| Moderation | POST /api/v1/reports, GET /api/v1/moderation/queue, POST /api/v1/moderation/items/{id}/remove, POST /api/v1/moderation/items/{id}/dismiss, GET /api/v1/moderation/unchecked, POST /api/v1/moderation/unchecked/{id}/queue | Answer identity is qa_id + answer_version; own-content remove/dismiss returns 403 CANNOT_MODERATE_OWN_ITEM. |
| Campus | events, locations, listings, check-ins, badges | Check-in radius and demo mode; position not stored. |
| Admin | users, roles, courses CSV, clubs, locations, threshold, demo flag | Web-only; audit through moderation records. |

## Appendix B — Traceability and Review Record

| **Design concern** | **Design response** | **Requirement** |
|----|----|----|
| Authentication and access | JWT + server session; role check on every request; revocable sessions | FR-01–05, 43; NFR-01/02 |
| Parallel module development | Modular monolith; discovery; public.py rule; architecture test | Maintainability; ADR-0001 |
| API consistency | OpenAPI-generated contract and shared client; error envelope; cursor; polling token | NFR-03/09/11; ADR-0002/0008/0009 |
| Document assistant correctness | Opened-document retrieval; page check; exact/similar cache; stale/removed rules | FR-23–27; NFR-04/09/13 |
| AI cost and fallback | Claude primary; Gemini fallback designed but not configured in production (ADR-0004 prod note), so Claude failure returns LLM_UNAVAILABLE; fake provider banned in production (#246); per-call AIUsageRecord in ai_usage (CMP-14); 20 USD cap and AI_MONTHLY_TOKEN_BUDGET; LLMSlots concurrency limit; stop_reason; budget exhausted stops paid AI (#216=A, \#244) | NFR-09/12; ADR-0004/ADR-0013 |
| Privacy | Position read once; no history; hide-location option | NFR-10; FR-48; ADR-0010 |
| Moderation | Publish-first; AI check; human removal; answer version identity | FR-40–42; ADR-0013 |
| Deployment | Railway: API service, separate static web service + Caddy (#248), MySQL, Chroma volume, managed secrets, pre-deploy migrations, health verification; fake provider rejected in production (#246) | NFR-09; ADR-0012 |

### Meeting decisions — 14 December 2026

| **Topic** | **Decision (14 December 2026)** | **Impact on this design** |
|----|----|----|
| WBS-17.4 design review | 17 December 2026; ADRs 0006–0014. Notes: ADR-0006 NFR-13; ADR-0012 web service + Brevo; ADR-0013 \#216=A + Cenk 300 s + own-content rule. | Review completed on 17–18 December 2026; ADR-0006–0014 accepted and ADR-0012 open questions resolved (#51, PR \#342). |
| AI budget | NFR-12 keeps the 20 USD/month API credit limit; the current production setting is AI_MONTHLY_TOKEN_BUDGET = 4,000,000 tokens (docs/deploy/railway.md, 15 December 2026, test/regression period). | Budget policy is fixed; current production token budget is 4M tokens (~2 USD at the meeting's average price); the real stopping limit is the API credit limit; Cenk owns any change to the token budget. |
| \#216 budget exhausted | Option A: all paid AI calls stop. Petition draft returns 503; slides return stored answers only; moderation goes unchecked. | Fixed failure behaviour for AI-backed features; recorded in ADR-0013. |
| \#36 evaluation results (#231 retrieval plan) | \#36 results (Claude Haiku 5.5). First run, 15 December (vector search, TOP_K 5): 29/37, one rater, not counted as evidence. After hybrid retrieval and TOP_K 10 (#231, \#263), 16 December, two raters: 33/37 (89.2%), NFR-05 met; the figure may be optimistic because the same set was used to improve retrieval. Out-of-scope questions: 10/10. NFR-04 met (47/47 new, 47/47 stored). NFR-06 met at threshold 0.5 (45/45 flagged, 1/75 false). NFR-13: no wrong reuse at 0.90, but only 2 reuses, so the target is not proven; the threshold stays provisional (#305). | NFR-05, NFR-04 and NFR-06 met; NFR-13 not proven (2 reuses); 0.90 remains provisional (#305). |
| Web scope | Mandatory by 19 December: \#14, \#16, \#22 and \#18. First candidates to drop: \#20 and \#35. | By 18 December, \#20 (PR \#275), \#35 (PRs \#335–#337) and the web petition screens (#18, PR \#265) are merged and implemented; only petition PDF download (FR-16, Should) remains open under \#18. |
| Should items | \#23, \#24, \#27 and \#218 are decided after the web Must work, around 18 December. | By 18 December, \#23/#24, \#218, \#27 (PR \#356) and \#35 are merged; web petition screens \#18 (PR \#265) are also merged. Only petition PDF download (FR-16, Should) remains open. |
| Moderator own content | ADR-0013 §6.8 (merged via \#255): the queue shows the item, but remove/dismiss on a moderator's own content returns 403 CANNOT_MODERATE_OWN_ITEM. | UC-15 and the DFD notes use the rule as accepted. |
| Provider key | Cenk obtained the Anthropic key; the production provider was switched to Anthropic (Yusuf). | Provider path is active; production uses Anthropic and AI_MONTHLY_TOKEN_BUDGET = 4,000,000 tokens. |
| Brevo / web service | Brevo is installed and working; Railway web service \#248 is live with Caddy and deep-link fallback to index.html. | Both external setups are no longer pending. |

### Design review record

| **Review** | **Date** | **ADRs in scope** | **Outcome** |
|----|----|----|----|
| WBS-17.4 design review | 2026-12-17 | ADR-0006–0014; \#216=A; \#194 own-content rule | Completed — three sessions with the TA and written review of 17–18 December 2026; no objections; ADR-0006–0014 accepted; ADR-0012 open questions resolved (#51, PR \#342) |

### Review response — 15 December 2026 notes

Hamza Can's review of v0.1 was checked against v0.2 and the 16 December codebase. v0.3 applied the review notes; v0.4 completed the remaining class and sequence diagrams; v0.5 updated the implementation status and refreshed the affected diagrams; v0.6 recorded the WBS-17.4 design-review outcome (ADR-0006–0014 accepted; ADR-0012 open questions resolved); v1.0 finalises the document after the 20 December review: \#18 petition screens merged in PR \#265 (only PDF download FR-16, Should remains), the Gemini production note (ADR-0004), P4 DFD flows, UC-12 components, the 4,000,000-token production budget recorded in docs/deploy/railway.md, formatting cleanup and diagram fixes.

Prepared with AI assistance under the course AI policy; the team reviews and owns every design decision. The detailed AI-usage report is maintained separately.
