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
| **Submission date** | 2026-12-23 |
| **Document version** | 1.1 — final submission, revised after the TA review (23 December 2026) |

## Change Log

| **Version** | **Date** | **Author(s)** | **Section(s) affected** | **Change type** | **Description of change** |
|----|----|----|----|----|----|
| 0.1 | 2026-12-14 | Furkan Efe Öztürk | All | Added | Initial draft from the Project Plan, Requirements Analysis, Requirements Specification, architecture document and ADRs. |
| 0.2 | 2026-12-14 | Furkan Efe Öztürk | All; Appendix B | Updated | Team meeting decisions of 14 December 2026. |
| 0.3 | 2026-12-16 | Furkan Efe Öztürk | All; diagrams; Appendices A–B | Updated | Team review notes: DFD levels, actor labels, class and sequence diagrams, code-accurate endpoints, traceability. |
| 0.4 | 2026-12-16 | Furkan Efe Öztürk | Sections 3.1–3.2; Appendix B | Updated | Class diagrams for the remaining components and sequence diagrams for the remaining use cases. |
| 0.5 | 2026-12-18 | Furkan Efe Öztürk | All; Appendix B | Updated | Aligned with the 18 December main branch; affected diagrams refreshed. |
| 0.6 | 2026-12-18 | Furkan Efe Öztürk | Front matter; Appendix B | Updated | Recorded the WBS-17.4 design review, held within the team: ADR-0006–0014 accepted. |
| 1.0 | 2026-12-20 | Furkan Efe Öztürk | All | Updated | Final submission: Gemini production note, P4 data flows, UC-12 components, formatting and figure fixes. |
| 1.1 | 2026-12-23 | Cemalcan Sağlam | All; diagrams | Updated | TA review: information table and full flows for every use case; types, visibility and signatures in all class diagrams; complete user flows in DFD Levels 0–2; UC-10, UC-11 and missing reply arrows corrected; the design review described as it was held; meeting decisions and implementation status moved to the repository. |

## 1. Introduction

### 1.1 Purpose and scope

This document describes **how HiveITU is designed** to satisfy the requirements in Requirements Specification v1.1. It covers the system architecture, the responsibilities and collaboration of the software components, the low-level class design, representative use-case realisations and the data-flow design. It does not repeat the requirement text, the project schedule or the test plan; these remain in their own deliverables.

The design covers the in-scope HiveITU product: an @itu.edu.tr-only web and mobile platform for course demand, course communities, petitions, study groups, the AI course-document assistant, social listings, campus events and map, check-in badges, notifications, profiles, moderation, administration and cloud deployment. Optional-scope features listed in Project Plan v1.2 §1.1 are outside this design. The Software Test report covers test execution and results.

The diagrams follow the code on the main branch as of 23 December 2026. Implementation status, meeting decisions and evaluation results are kept in the project repository (GitHub issues, docs/architecture.md, docs/evaluations/), not in this document.

### 1.2 Design goals and constraints

The design is driven by five goals:

1.  **Parallel development with low merge risk.** Five members and their AI agents work on twelve functional areas. A modular monolith with automatic router/model discovery and a public-interface rule (ADR-0001) lets each area evolve independently.

2.  **One contract for three clients.** Web, mobile and the embedded web view use the same REST API. FastAPI schemas generate contracts/openapi.json, and @hiveitu/shared generates the TypeScript types and client (ADR-0002).

3.  **Correctness under partial failure.** The AI providers can fail, the email service can be unavailable and two API instances can overlap during a deploy. Stored answers, fallback providers, fail-open moderation and conditional database updates keep the user-visible behaviour predictable (ADR-0004, ADR-0013, ADR-0014).

4.  **Privacy and security by construction.** Only verified ITU accounts are accepted; authorization is checked on every request; passwords are hashed; sessions are revocable; the device position is read once at check-in and never stored (ADR-0007, ADR-0010).

5.  **A small, affordable deployment.** One API service, a static web service (Caddy), MySQL 8.4 and a Chroma volume run on Railway Hobby. AI spending is capped at 20 USD per month and logged per call (ADR-0012, NFR-12).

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

- docs/architecture.md, system, request and deployment diagrams.

- ADR-0001–ADR-0015 under docs/decisions/.

- contracts/openapi.json and packages/shared/src/generated/api.d.ts.

## 2. System Architecture

### 2.1 System Architecture Diagram

![Figure 1 — HiveITU system architecture](ds_fig01_hiveitu_system_architecture_target.png)

*Figure 1 — HiveITU system architecture*

The system is a client–API–data architecture with two external service groups: communication services (Brevo for verification email) and AI services (Claude as the primary model; a Gemini fallback is designed but not configured in production, ADR-0004). Web and mobile clients never access MySQL or Chroma directly. Every request passes through the FastAPI service, which authenticates the user, checks authorization and calls a module. The document assistant is the only feature that reads Chroma; all other modules use MySQL.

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
| **CMP-07 Communities, study groups and notifications** | communities, study_groups, notifications, profile modules | Course communities, announcements, threads, comments, polling, groups, invitations, join requests, in-app notifications and profiles. |
| **CMP-08 Petitions** | petitions module | Petition creation, signatures, withdrawal, threshold handling, AI-assisted draft and PDF export. |
| **CMP-09 Documents and question cache** | slides module | PDF ingestion, page-tagged chunks, per-course Chroma collection, cited answers, exact/similar question cache and shared question list. |
| **CMP-10 Campus** | locations, events, badges, listings modules | Campus locations, events, map data, check-in radius, badges and social listings. |
| **CMP-11 Moderation and administration** | moderation, admin modules | Reports, moderation queue, AI content checks, removal/dismissal, user/role administration, CSV uploads, clubs, locations and thresholds. |
| **CMP-12 LLM abstraction** | app.core.llm | Provider interface, primary and fallback provider, timeouts, stop_reason, concurrency limit (LLMSlots); a fake provider for tests, rejected in production. |
| **Data stores** | MySQL 8.4; Chroma | Transactional data and migrations; per-course chunk and question-cache vectors. |
| **CMP-14 AI usage and budget** | ai_usage module | Per-call token records, monthly totals, monthly budget check and daily limit per user. |

#### External Components

| **External component** | **Direction** | **Data exchanged** | **Design note** |
|----|----|----|----|
| **Brevo** (UT-07) | API → Brevo | Verification email and link | Failure leaves the account unverified; the user can request a new link (NFR-09). |
| **Claude API** (UT-06) | API → Claude | Prompt, document chunks, expected JSON or text | Primary LLM. Without a configured fallback, a failure returns LLM_UNAVAILABLE. |
| **Gemini API** (UT-06) | API → Gemini | Same logical request | Designed fallback for transient and configuration errors; no key is configured in production. |
| **Device location** (UT-08) | Mobile → API, once | Latitude and longitude at check-in | The server checks the radius and discards the position; no history is stored (ADR-0010). |

**System architecture notes.** Arrows show the direction of the initiating call. Clients call /api/v1 over HTTPS with a Bearer access token; the API returns JSON or the standard error envelope. MySQL is the system of record. Chroma stores only embeddings and retrieval metadata; a hit is always checked against MySQL before reuse. Only the API holds secrets for external services.

**Architectural decisions and constraints.** The modular monolith (ADR-0001) is chosen over microservices because the team is small and the hosting plan is limited; tests/test_architecture.py enforces that a module imports only another module's public.py. The OpenAPI-first contract (ADR-0002) prevents silent drift between backend and clients. The hybrid client design (ADR-0003) keeps native screens for campus features and reuses the web course screens in a WebView; the one-time handoff avoids putting a JWT in a URL. An access JWT is short-lived and its server-side AuthSession can be revoked (ADR-0007).

### 2.2 Component (Package) Diagram

![Figure 2 — Component (package) diagram with CMP IDs](ds_fig02_component_package_diagram_with.png)

*Figure 2 — Component (package) diagram with CMP IDs*

**Component diagram notes.** The diagram groups the system by deployable boundary and by module. The three clients share CMP-13, so one generated client serves web, mobile and the embedded view. CMP-04 is the only entry point into the backend. Each feature module owns its router, service, models and tests and exposes a small public interface. Modules call AI providers only through CMP-12.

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
| CMP-12 | LLM adapter | Prompt, system message | Text, stop_reason, concurrency slot | Claude, Gemini (designed fallback) |
| CMP-13 | Shared packages | OpenAPI contract, tokens | Types, client, theme tokens | CMP-01, CMP-02, CMP-03 |
| CMP-14 | AI usage and budget | LLM result, month | Usage records, monthly total, budget and limit status | CMP-08, CMP-09, CMP-11, MySQL |

## 3. Low Level Design

This section explains how the components in Section 2 are implemented and how they collaborate to realise the use cases. In the class diagrams + is public, - is private and / is derived. Backend features are written as function modules, shown with the «module» stereotype; internal helpers, request/response schemas and test doubles are omitted. Types and signatures are those of the source code.

### 3.1 Class Diagrams

#### 3.1.1 Document Assistant and Question Cache (CMP-09)

![Figure 3 — Class diagram for the document assistant and question cache](ds_fig03_class_diagram_for_the.png)

*Figure 3 — Class diagram for the document assistant and question cache*

CourseDocument is the document header and current version. DocumentQA is one distinct question per document version: question_hash is unique together with document_id and document_version, and answer_version identifies an answer for moderation. slides.documents handles upload, replacement and questions; slides.service handles retrieval, the prompt and the answer; slides.qcache does the exact and similar lookups. VectorStore (chunks) and QuestionCacheVectors (question vectors) are separate interfaces with in-memory and Chroma implementations. AIUsageRecord stores no question or answer text.

A stored answer is reusable only while is_stale and is_removed are false. Replacing a document increments document_version and marks earlier rows stale; a removed answer keeps its row for history but its text is hidden. A vector match is never trusted alone: every candidate is read again from MySQL and checked for document, version, removal and staleness.

#### 3.1.2 Authentication, Roles and Moderation (CMP-05/CMP-11)

![Figure 4 — Class diagram for authentication, roles and moderation](ds_fig04_class_diagram_for_authentication.png)

*Figure 4 — Class diagram for authentication, roles and moderation*

User holds identity and verification state; AuthSession is the revocable client session, UsedRefreshToken detects a replayed refresh token and AuthHandoffCode is the one-time code of the mobile WebView. UserRole holds only the role; community scope is in CommunityModerator and club scope in ClubRepresentative. Roles are read from the database on every request, and suspension increments session_version, which ends open sessions (FR-43). ModerationItem is the queue row, ModerationReport one user report and ModerationCheck the state of the AI check. moderation.service commits first and notifies afterwards, so a notification failure cannot undo a decision.

#### 3.1.3 Class design coverage

| **Component** | **Key classes / interfaces** | **Diagram** |
|----|----|----|
| CMP-01, CMP-02, CMP-03 | FeatureRoute, AppShell, SessionProvider, TokenStore, CoursesScreen, HandoffPage, BridgeMessage | Section 3.1.4 |
| CMP-04 | AppError hierarchy, ErrorResponse, CursorParams, Page | Section 3.1.4 |
| CMP-05, CMP-11 | User, UserRole, AuthSession, AuthHandoffCode, EmailVerification, ModerationItem, ModerationReport, ModerationCheck | Section 3.1.2 |
| CMP-06 | Term, Course, Section, CourseDemand, ParsedCsv | Section 3.1.4 |
| CMP-07 | Community, CommunityThread, ThreadComment, StudyGroup, JoinRequest, GroupInvitation, Notification | Section 3.1.4 |
| CMP-08 | Petition, PetitionSignature, PetitionSettings, PetitionDocument | Section 3.1.4 |
| CMP-09 | CourseDocument, DocumentQA, VectorStore, QuestionCacheVectors, AnswerResult | Section 3.1.1 |
| CMP-10 | Club, CampusLocation, Event, CheckIn, UserBadge, BadgeProgress, Listing, ListingParticipant | Section 3.1.4 |
| CMP-12 | LLMService, LLMProvider, LLMResult, LLMSlots | Section 3.1.4 |
| CMP-13 | ApiClient, ApiClientOptions, AuthTokens, UnauthorizedReason | Section 3.1.4 |
| CMP-14 | AIUsageRecord, UsageTotal, DailyQuota | Section 3.1.4 |

#### 3.1.4 Class Diagrams for Remaining Components

##### CMP-01 — Web application

![Figure CMP-01 — Web application class diagram](ds_cmp_01_web_application_class.png)

*Figure CMP-01 — Web application class diagram*

Features register their own FeatureRoute entries, so a new page does not change the router. auth/storage owns the browser tokens.

##### CMP-02 — Mobile application

![Figure CMP-02 — Mobile application class diagram](ds_cmp_02_mobile_application_class.png)

*Figure CMP-02 — Mobile application class diagram*

Tokens are kept in SecureStore behind TokenStore. Course features open through the WebView handoff.

##### CMP-03 — Embedded web view / bridge

![Figure CMP-03 — Embedded web view / bridge class diagram](ds_cmp_03_embedded_web_view.png)

*Figure CMP-03 — Embedded web view / bridge class diagram*

Routes with embed: true are also served under /embed. BridgeMessage asks the app to download a petition PDF. When the web session ends, CoursesScreen detects the redirect to the login page and requests a new handoff code.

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

A user can sign a petition once. The AI draft is returned for editing and never stored. Only an unoffered-course petition opens a community at the threshold.

##### CMP-10 — Campus

![Figure CMP-10 — Campus class diagram](ds_cmp_10_campus_class_diagram.png)

*Figure CMP-10 — Campus class diagram*

Events require a club representative or an administrator. A check-in stores the location, never the device position. Listing capacity is checked under a row lock.

##### CMP-12 — LLM abstraction

![Figure CMP-12 — LLM abstraction class diagram](ds_cmp_12_llm_abstraction_class.png)

*Figure CMP-12 — LLM abstraction class diagram*

LLMService uses the fallback provider on transient or configuration errors when one is configured; otherwise it raises LLMUnavailableError. LLMSlots bounds concurrency; FakeProvider is for tests.

##### CMP-14 — AI usage and budget

![Figure CMP-14 — AI usage and budget class diagram](ds_cmp_14_ai_usage_and.png)

*Figure CMP-14 — AI usage and budget class diagram*

Each call produces one AIUsageRecord. Totals exclude the fake provider and drive the monthly budget check and the daily user limit.

### 3.2 Sequence or Collaboration Diagrams

#### 3.2.1 Use Case Design Coverage Matrix

| **Use case ID** | **Use case name** | **Related FR(s)** | **Participating component(s)** | **Diagram reference** |
|----|----|----|----|----|
| UC-01 | Register and Verify Account | FR-01, FR-02 | CMP-01, CMP-05, CMP-13 | Section 3.2.2 |
| UC-02 | Log In | FR-03–FR-05, FR-43 | CMP-01/02/03, CMP-05 | Section 3.2.5 |
| UC-03 | Mark Wanted Courses and View Demand | FR-06–FR-08 | CMP-01/02/03, CMP-06 | Section 3.2.5 |
| UC-04 | Take Part in a Course Community | FR-09–FR-12, FR-36, FR-41 | CMP-01/02/03, CMP-07, CMP-11 | Section 3.2.5 |
| UC-05 | Create and Sign a Petition | FR-13–FR-16 | CMP-01/02/03, CMP-08, CMP-12, CMP-14 | Section 3.2.5 |
| UC-06 | Propose an Unoffered Course | FR-13, FR-14, FR-17, FR-36, FR-46 | CMP-01/02/03, CMP-07, CMP-08 | Section 3.2.5 |
| UC-07 | Manage a Study Group | FR-18–FR-21, FR-36 | CMP-01/02/03, CMP-07 | Section 3.2.5 |
| UC-08 | Ask a Course Document | FR-23–FR-25, FR-27, FR-40 | CMP-01/02/03, CMP-09, CMP-12, CMP-14 | Section 3.2.3 |
| UC-09 | Add Course Documents | FR-22, FR-26 | CMP-01/02/03, CMP-09 | Section 3.2.5 |
| UC-10 | Create and Join a Listing | FR-28, FR-29, FR-36, FR-41 | CMP-01/02, CMP-07, CMP-10, CMP-11 | Section 3.2.5 |
| UC-11 | Publish an Event | FR-30 | CMP-01, CMP-10 | Section 3.2.5 |
| UC-12 | Browse Events | FR-31, FR-32 | CMP-01/02, CMP-10 | Section 3.2.5 |
| UC-13 | Check In and Earn Badges | FR-33–FR-36 | CMP-02, CMP-07, CMP-10 | Section 3.2.5 |
| UC-14 | View Notifications and Profile | FR-36–FR-38, FR-48 | CMP-01/02, CMP-07, CMP-10 | Section 3.2.5 |
| UC-15 | Report and Moderate Content | FR-24, FR-36, FR-40–FR-42 | CMP-01/02/03, CMP-07, CMP-09, CMP-10, CMP-11, CMP-12, CMP-14 | Section 3.2.4 |
| UC-16 | Administer Users, Courses and Locations | FR-04, FR-43–FR-47 | CMP-01, CMP-05, CMP-06, CMP-08, CMP-10, CMP-11 | Section 3.2.5 |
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

**Main success flow.** The visitor submits name, ITU email and password; the web calls POST /api/v1/auth/register. The API validates the domain and password policy, creates an unverified User with an EmailVerification and sends the link through Brevo. It returns 201 with verification_email_sent. The visitor opens the link and enters the account password; POST /api/v1/auth/verify-email checks expiry, single use and the password, sets email_verified_at, and the login screen opens.

**Alternative and exception flows.** A registered email returns EMAIL_ALREADY_REGISTERED and the page offers login, or a resend when the account is unverified (POST /api/v1/auth/resend-verification). An expired link returns VERIFICATION_LINK_EXPIRED and a new link is sent. A non-ITU address is rejected before an account is created. If Brevo is unavailable, the account stays unverified and the user can resend later (NFR-09).

#### 3.2.3 UC-08 — Ask a Course Document

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-08 |
| **Use case name** | Ask a Course Document |
| **Related Project Plan task(s)** | T-06; WBS-6.2–6.7 |
| **Related functional requirement(s)** | FR-23, FR-24, FR-25, FR-27, FR-40 |
| **Actor(s)** | Student; UT-06 AI service (only on a miss) |
| **Participating components** | CMP-01/02/03, CMP-09, CMP-12, CMP-14, MySQL, Chroma |
| **Pre-condition(s)** | The user is a community member; the document exists and is not removed. |
| **Post-condition(s)** | A cited or “not covered” answer is returned; a new answer is stored and listed. |

![Figure 6 — UC-08 ask-a-document sequence](ds_fig06_uc_08_ask_a.png)

*Figure 6 — UC-08 ask-a-document sequence*

**Main success flow.** The member opens a document; GET /api/v1/slides/documents/{id}/questions returns earlier questions, most asked first, with questions on earlier versions listed separately. The member asks a question with POST on the same path. The API checks membership and looks for an exact match, then for a similar question whose pages match. A hit increments ask_count and returns the stored answer without an AI call. On a miss, the API builds the prompt from chunks of the current document version, calls the LLM, records the usage and stores the answer with its page references.

**Alternative and exception flows.** A removed or stale answer counts as a miss; regenerating a removed answer updates its row with answer_version + 1. If no chunk is relevant enough, the fixed “not covered” answer is stored and returned without an AI call. With the [ai] command, a labelled explanation that is not from the slides may follow the answer (ADR-0015). When the monthly budget is used up, all LLM slots are busy, or the provider fails or refuses to answer, the API returns 503. An answer cut off at the token limit returns 422 ANSWER_TOO_LONG, and reaching the daily user limit returns 429 AI_USER_LIMIT_REACHED. No answer is stored in these cases and stored answers still work (NFR-09). A non-member receives 403. A wrong answer is reported through UC-15.

#### 3.2.4 UC-15 — Report and Moderate Content

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-15 |
| **Use case name** | Report and Moderate Content |
| **Related Project Plan task(s)** | T-12; WBS-12.1–12.3; document answers also T-06 |
| **Related functional requirement(s)** | FR-24, FR-36, FR-40, FR-41, FR-42 |
| **Actor(s)** | Student; community moderator; administrator; UT-06 AI service |
| **Participating components** | CMP-01/02/03, CMP-07, CMP-09, CMP-10, CMP-11, CMP-12, CMP-14, MySQL |
| **Pre-condition(s)** | The reporter is logged in; the moderator is assigned to the community, or is an administrator. |
| **Post-condition(s)** | The item is removed or dismissed; the author is notified; a removed assistant answer is no longer reused. |

![Figure 7 — UC-15 report and moderate sequence](ds_fig07_uc_15_report_and.png)

*Figure 7 — UC-15 report and moderate sequence*

**Main success flow.** A student reports a listing, thread, comment or assistant answer with a reason. POST /api/v1/reports validates the target and stores a ModerationReport. Listings go to administrators; other items go to the moderators of the community and to administrators. The moderator opens the queue, sees the text and reasons, and removes the item with POST /api/v1/moderation/items/{id}/remove. The service marks the content and the queue row removed, commits, and then notifies the author. Removed content is shown as “removed by a moderator”; a removed answer is not reused.

**Alternative and exception flows.** New listings, threads and comments are published first and checked by AI in the background (FR-41): a suspicious item stays visible and is queued; if AI is unavailable, the item is marked unchecked and stays published. The moderator may dismiss a report without removal. Deciding on one's own content returns 403 CANNOT_MODERATE_OWN_ITEM. A report on an answer that has since been regenerated is rejected with ANSWER_VERSION_OUTDATED.

#### 3.2.5 Remaining Use Cases

##### UC-02 — Log In

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-02 |
| **Use case name** | Log In |
| **Related Project Plan task(s)** | T-01, T-11; WBS-1.1, 1.3–1.5 |
| **Related functional requirement(s)** | FR-03–FR-05, FR-43 |
| **Actor(s)** | Student, moderator, club representative; administrator (web only) |
| **Participating components** | CMP-01/02/03, CMP-05, MySQL |
| **Pre-condition(s)** | An account exists. |
| **Post-condition(s)** | A session with the user's roles is active. |

![Figure UC-02 — Log In sequence diagram](ds_uc_02_log_in_sequence.png)

*Figure UC-02 — Log In sequence diagram*

**Main success flow.** The user submits email and password; the client calls POST /api/v1/auth/login. The API checks the password and the account state, creates an AuthSession and returns a short-lived access JWT and a rotating refresh token. The client stores them (SecureStore on mobile) and opens the home page allowed by the roles.

**Alternative and exception flows.** A mobile user with a valid session goes directly to the home page. Wrong credentials return 401 INVALID_CREDENTIALS. An unverified account returns 403 EMAIL_NOT_VERIFIED and the page offers a new link; a suspended account returns 403 ACCOUNT_SUSPENDED.

##### UC-03 — Mark Wanted Courses and View Demand

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-03 |
| **Use case name** | Mark Wanted Courses and View Demand |
| **Related Project Plan task(s)** | T-02; WBS-2.1–2.3 |
| **Related functional requirement(s)** | FR-06–FR-08 |
| **Actor(s)** | Student |
| **Participating components** | CMP-01/02/03, CMP-06, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | The student's list and the demand counts are updated. |

![Figure UC-03 — Mark Wanted Courses and View Demand sequence diagram](ds_uc_03_mark_wanted_courses.png)

*Figure UC-03 — Mark Wanted Courses and View Demand sequence diagram*

**Main success flow.** The student searches the catalogue of the current term and opens a course, which shows the demand for the course and for each instructor. The student marks “want to take” and may choose a preferred section. PUT /api/v1/courses/{course_id}/demand creates or updates one CourseDemand and returns the student's choice; the counts are refreshed.

**Alternative and exception flows.** The student changes the preferred section with the same request or removes the course with DELETE. A section that does not belong to the course returns SECTION_INVALID. If no term is loaded, the page says that the course list is not available.

##### UC-04 — Take Part in a Course Community

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-04 |
| **Use case name** | Take Part in a Course Community |
| **Related Project Plan task(s)** | T-03; WBS-3.1–3.3 |
| **Related functional requirement(s)** | FR-09–FR-12, FR-36, FR-41 |
| **Actor(s)** | Student, moderator, administrator |
| **Participating components** | CMP-01/02/03, CMP-07, CMP-11, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | The post is visible to the members. |

![Figure UC-04 — Take Part in a Course Community sequence diagram](ds_uc_04_take_part_in.png)

*Figure UC-04 — Take Part in a Course Community sequence diagram*

**Main success flow.** The student opens the community of a course and joins it. The page shows announcements, threads, documents and groups. The student posts a thread or comment; it is saved and published, the author of the thread is notified of a reply, and the AI check runs in the background (UC-15). Open threads poll for changes with the server's since token.

**Alternative and exception flows.** A moderator or administrator publishes an announcement and can pin it. A member can leave, after which the content is hidden. An empty post is refused and the text is asked for again. A non-member receives 403 COMMUNITY_MEMBERS_ONLY.

##### UC-05 — Create and Sign a Petition

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-05 |
| **Use case name** | Create and Sign a Petition |
| **Related Project Plan task(s)** | T-04; WBS-4.1–4.4 |
| **Related functional requirement(s)** | FR-13–FR-16 |
| **Actor(s)** | Student; UT-06 AI service |
| **Participating components** | CMP-01/02/03, CMP-08, CMP-12, CMP-14, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | The petition is published with its current signature count. |

![Figure UC-05 — Create and Sign a Petition sequence diagram](ds_uc_05_create_and_sign.png)

*Figure UC-05 — Create and Sign a Petition sequence diagram*

**Main success flow.** The student chooses a course and a type (quota increase or new section), writes the text and publishes it with POST /api/v1/petitions. The petition appears in the list with its count. Another student signs it with PUT /api/v1/petitions/{id}/signature; the API locks the petition, stores one signature per user and increments the count.

**Alternative and exception flows.** The student may request an AI draft, edit it and then publish; the draft is not stored. If AI is unavailable or its budget is used up, the draft returns 503; at the daily user limit it returns 429 AI_USER_LIMIT_REACHED. The student can still write the text. A signature can be withdrawn, which decreases the count. A second signature returns 409 PETITION_ALREADY_SIGNED. The creator can export the petition as PDF; others receive 403 PETITION_NOT_CREATOR.

##### UC-06 — Propose an Unoffered Course

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-06 |
| **Use case name** | Propose an Unoffered Course |
| **Related Project Plan task(s)** | T-04; WBS-4.1, 4.4, 12.3 |
| **Related functional requirement(s)** | FR-13, FR-14, FR-17, FR-36, FR-46 |
| **Actor(s)** | Student |
| **Participating components** | CMP-01/02/03, CMP-07, CMP-08, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | At the threshold, a community exists and the signers are its members. |

![Figure UC-06 — Propose an Unoffered Course sequence diagram](ds_uc_06_propose_an_unoffered.png)

*Figure UC-06 — Propose an Unoffered Course sequence diagram*

**Main success flow.** The student submits the course code, name and reason as an unoffered-course petition. Peers sign it as in UC-05. When a signature reaches the administrator's threshold, the petition service asks the communities module to open the community and enrol the signers in the same transaction. After the commit every signer is notified.

**Alternative and exception flows.** Below the threshold the petition stays open, and signatures can be withdrawn. A student who signs later is enrolled directly. If no threshold is set, no community is opened; when the administrator sets one, petitions that already reach it get their community. A second proposal with the same course code returns PETITION_DUPLICATE_COURSE.

##### UC-07 — Manage a Study Group

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-07 |
| **Use case name** | Manage a Study Group |
| **Related Project Plan task(s)** | T-05; WBS-5.1–5.2 |
| **Related functional requirement(s)** | FR-18–FR-21, FR-36 |
| **Actor(s)** | Student (group owner, invitee) |
| **Participating components** | CMP-01/02/03, CMP-07, MySQL |
| **Pre-condition(s)** | The user is a member of the course community. |
| **Post-condition(s)** | The group exists and only its members can use its thread. |

![Figure UC-07 — Manage a Study Group sequence diagram](ds_uc_07_manage_a_study.png)

*Figure UC-07 — Manage a Study Group sequence diagram*

**Main success flow.** The owner creates a public or private group and invites a community member. The invitation appears on the invitee's groups page and as a notification. The invitee accepts; the API replaces the invitation with a membership and the group thread opens.

**Alternative and exception flows.** A public group is joined directly. For a private group the student sends a join request; the owner accepts or rejects it and the student is notified. The invitee may decline. The owner may remove a member, who loses access and is notified. Inviting someone outside the community returns NOT_COMMUNITY_MEMBER.

##### UC-09 — Add Course Documents

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-09 |
| **Use case name** | Add Course Documents |
| **Related Project Plan task(s)** | T-06; WBS-6.2 |
| **Related functional requirement(s)** | FR-22, FR-26 |
| **Actor(s)** | Community moderator, administrator |
| **Participating components** | CMP-01/02/03, CMP-09, MySQL, Chroma |
| **Pre-condition(s)** | The user moderates the community or is an administrator. |
| **Post-condition(s)** | Members can open the document and ask questions about it. |

![Figure UC-09 — Add Course Documents sequence diagram](ds_uc_09_add_course_documents.png)

*Figure UC-09 — Add Course Documents sequence diagram*

**Main success flow.** The moderator uploads a PDF with a title and confirms the right to share it. The API checks the role, size, type and consent, extracts the text, stores the CourseDocument and indexes page-tagged chunks in the course's Chroma collection. The transaction is committed only after indexing succeeds.

**Alternative and exception flows.** Replacing the file creates a new version and marks earlier answers stale, so they are not reused. Removing the document deletes its questions and answers, then its vectors. DOCUMENT_TOO_LARGE (over 20 MB), DOCUMENT_NOT_PDF, DOCUMENT_NO_TEXT and SHARE_CONSENT_REQUIRED reject the upload with a reason. If Chroma is unavailable, nothing is saved and SLIDES_INDEX_UNAVAILABLE is returned.

##### UC-10 — Create and Join a Listing

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-10 |
| **Use case name** | Create and Join a Listing |
| **Related Project Plan task(s)** | T-07; WBS-7.1–7.3 |
| **Related functional requirement(s)** | FR-28, FR-29, FR-36, FR-41 |
| **Actor(s)** | Student (creator, peer) |
| **Participating components** | CMP-01/02, CMP-07, CMP-10, CMP-11, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | Participants and free slots are updated. |

![Figure UC-10 — Create and Join a Listing sequence diagram](ds_uc_10_create_and_join.png)

*Figure UC-10 — Create and Join a Listing sequence diagram*

**Main success flow.** The creator submits category, place, a future time and capacity. The listing is published and checked by AI in the background. A peer joins; the API locks the listing, checks the capacity, stores the participant and commits. The creator is then notified and the peer sees the remaining slots.

**Alternative and exception flows.** A participant can leave, which frees the slot and notifies the creator. The creator can edit or cancel the listing, which notifies the participants. A full listing returns LISTING_FULL, a past time LISTING_IN_PAST, and joining one's own listing CANNOT_JOIN_OWN_LISTING.

##### UC-11 — Publish an Event

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-11 |
| **Use case name** | Publish an Event |
| **Related Project Plan task(s)** | T-08; WBS-8.1–8.3 |
| **Related functional requirement(s)** | FR-30 |
| **Actor(s)** | Club representative, administrator |
| **Participating components** | CMP-01, CMP-10, MySQL |
| **Pre-condition(s)** | The user represents the club or is an administrator. |
| **Post-condition(s)** | The event is on the calendar and the map. |

![Figure UC-11 — Publish an Event sequence diagram](ds_uc_11_publish_an_event.png)

*Figure UC-11 — Publish an Event sequence diagram*

**Main success flow.** The representative enters title, description, start, end and a campus location. POST /api/v1/events checks the club role, the time range and that the location is active, then stores the event. No notification is sent.

**Alternative and exception flows.** The representative can edit or cancel an event of the own club. An end before the start returns EVENT_ENDS_BEFORE_START, a user outside the club NOT_CLUB_REPRESENTATIVE, and changing a cancelled event EVENT_CANCELLED.

##### UC-12 — Browse Events

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-12 |
| **Use case name** | Browse Events |
| **Related Project Plan task(s)** | T-08; WBS-8.2–8.4 |
| **Related functional requirement(s)** | FR-31, FR-32 |
| **Actor(s)** | Student |
| **Participating components** | CMP-01/02, CMP-10, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | The events are shown; no data changes. |

![Figure UC-12 — Browse Events sequence diagram](ds_uc_12_browse_events_sequence.png)

*Figure UC-12 — Browse Events sequence diagram*

**Main success flow.** The student opens the events page. The client requests the events of the date range and shows them on the week calendar and as map pins. Selecting an event shows its details and location.

**Alternative and exception flows.** The “happening now” filter returns only events in progress. If there are no events, an empty message is shown.

##### UC-13 — Check In and Earn Badges

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-13 |
| **Use case name** | Check In and Earn Badges |
| **Related Project Plan task(s)** | T-09; WBS-9.1–9.4 |
| **Related functional requirement(s)** | FR-33–FR-36 |
| **Actor(s)** | Student; UT-08 device location |
| **Participating components** | CMP-02, CMP-07, CMP-10, MySQL |
| **Pre-condition(s)** | The user is logged in to the mobile app. |
| **Post-condition(s)** | The check-in and badges are saved; the position is discarded. |

![Figure UC-13 — Check In and Earn Badges sequence diagram](ds_uc_13_check_in_and.png)

*Figure UC-13 — Check In and Earn Badges sequence diagram*

**Main success flow.** The student selects a location and checks in. The app reads the position once and sends it with POST /api/v1/checkins. The API computes the distance, and inside the radius stores the check-in, updates the progress and awards the location and activity badges. After the commit it notifies the student of new badges.

**Alternative and exception flows.** A visit to a location whose badge is owned counts only for activity badges; a second check-in there on the same day returns the first one. A demo account may check in without a position (FR-35); others receive DEMO_MODE_FORBIDDEN. Outside the radius the API returns OUTSIDE_CHECKIN_RADIUS with the distance. If location access is off, the app asks for permission.

##### UC-14 — View Notifications and Profile

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-14 |
| **Use case name** | View Notifications and Profile |
| **Related Project Plan task(s)** | T-10; WBS-10.1–10.3 |
| **Related functional requirement(s)** | FR-36–FR-38, FR-48 |
| **Actor(s)** | Student |
| **Participating components** | CMP-01/02, CMP-07, CMP-10, MySQL |
| **Pre-condition(s)** | The user is logged in. |
| **Post-condition(s)** | Opened notifications are marked read. |

![Figure UC-14 — View Notifications and Profile sequence diagram](ds_uc_14_view_notifications_and.png)

*Figure UC-14 — View Notifications and Profile sequence diagram*

**Main success flow.** The user opens the notifications, listed newest first with unread markers. Opening one marks it read and opens its target.

**Alternative and exception flows.** The user can mark all as read. A profile shows badges, communities and listings; on the own profile the user can hide location badges from others. If the target no longer exists, the user is informed.

##### UC-16 — Administer Users, Courses and Locations

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-16 |
| **Use case name** | Administer Users, Courses and Locations |
| **Related Project Plan task(s)** | T-12, T-02, T-04, T-08; WBS-12.2–12.3, 2.1 |
| **Related functional requirement(s)** | FR-04, FR-43–FR-47 |
| **Actor(s)** | Administrator |
| **Participating components** | CMP-01, CMP-05, CMP-06, CMP-08, CMP-10, CMP-11, MySQL |
| **Pre-condition(s)** | An administrator is logged in on the web. |
| **Post-condition(s)** | The change is saved. |

![Figure UC-16 — Administer Users, Courses and Locations sequence diagram](ds_uc_16_administer_users_courses.png)

*Figure UC-16 — Administer Users, Courses and Locations sequence diagram*

**Main success flow.** The administrator uploads the course CSV of a term. The admin service passes it to the courses module, which loads the valid rows and returns a report of the rejected rows with reasons.

**Alternative and exception flows.** The administrator changes roles, effective on the next request, or suspends a user, which ends the open sessions; removing the own administrator role or suspending oneself is refused. Clubs, representatives and locations are managed on their own pages; a location with upcoming events cannot be removed (LOCATION_HAS_UPCOMING_EVENTS). The administrator sets the threshold of UC-06. A file with wrong columns returns CSV_INVALID with the expected columns.

##### UC-17 — Use Course Features in the Mobile App

| **Field** | **Description** |
|----|----|
| **Use case ID** | UC-17 |
| **Use case name** | Use Course Features in the Mobile App |
| **Related Project Plan task(s)** | T-11; WBS-11.1–11.2, 3.3 |
| **Related functional requirement(s)** | FR-05, FR-39 |
| **Actor(s)** | Student |
| **Participating components** | CMP-02, CMP-03, CMP-05, MySQL |
| **Pre-condition(s)** | The user is logged in to the mobile app (UC-02). |
| **Post-condition(s)** | The course feature works with the same data as on the web. |

![Figure UC-17 — Use Course Features in the Mobile App sequence diagram](ds_uc_17_use_course_features.png)

*Figure UC-17 — Use Course Features in the Mobile App sequence diagram*

**Main success flow.** The student opens a course section. The app requests a one-time code with POST /api/v1/auth/handoff and opens /embed/handoff in the WebView. The page exchanges the code for its own web session and opens the feature, which continues as in UC-03–UC-09.

**Alternative and exception flows.** A used or expired code returns INVALID_HANDOFF_CODE. When the web session ends, the app detects the redirect to the login page and repeats the handoff with a new code, so the student does not log in again.

### 3.3 Data Flow Diagram

#### 3.3.1 Level 0 — Context Diagram

![Figure 8 — DFD Level 0 context diagram](ds_fig08_dfd_level_0_context.png)

*Figure 8 — DFD Level 0 context diagram*

**Diagram notes.** The system boundary contains the clients, the API, MySQL and Chroma. Each user group both sends data to the system and receives data from it; Level 1 divides these flows over the processes. UT-06 is the AI service, UT-07 Brevo and UT-08 the device location. The @itu.edu.tr domain is a validation rule, not an external entity.

#### 3.3.2 Level 1 — Main System Processes

| **ID** | **Process name** | **Input data flows** | **Output data flows** | **Data stores** | **Related FR / UC** |
|----|----|----|----|----|----|
| P1 | Accounts and sessions | Registration data, verification token, credentials, handoff code | Registration and verification result, session tokens, verification email | D1 | FR-01–05; UC-01/02/17 |
| P2 | Catalogue and demand | Search, wanted course, preferred section, course CSV | Catalogue, demand counts, import report | D2 | FR-06–08, 44; UC-03/16 |
| P3 | Communities and study groups | Threads, comments, announcements, group requests, messages | Posts, members, invitations; content and events to P8 | D3 | FR-09–12, 18–21; UC-04/07 |
| P4 | Collective petitions | Petition, signature, draft request, threshold | Petitions, count, draft text, PDF; community to open to P3; event to P8 | D4, D5 | FR-13–17, 46; UC-05/06 |
| P5 | AI document assistant | Question, answer report, PDF, title, consent | Cited answer, shared Q&A list, document state; report to P8 | D3, D5, DV | FR-22–27; UC-08/09 |
| P6 | Listings and events | Listing, join or leave, event data, filters, clubs, locations | Listings, free slots, calendar, map pins, published event; content and events to P8 | D6 | FR-28–32, 45, 47; UC-10–12/16 |
| P7 | Check-ins and badges | Chosen location, position once | Check-in result, badges; event to P8 | D6 | FR-33–35; UC-13 |
| P8 | Notifications, profiles and moderation | Reports, read marks, settings, decisions, roles, status; content and events from P3–P7 | Alerts, profiles, queue, removed content, user list | D1, D3, D5, D6, D7 | FR-36–38, 40–43, 48; UC-14–16 |

![Figure 9 — DFD Level 1 main system processes](ds_fig09_dfd_level_1_main.png)

*Figure 9 — DFD Level 1 main system processes*

**Diagram notes.** Each row shows one process with its users on the left and its data stores, external services and receiving processes on the right. An entity or store that appears in several rows is the same element. The AI service both receives the prompt or content and returns the answer, draft or verdict.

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
| P5.2 | Check membership and cache | Question, membership, stored answers, similar questions and chunks | Stored answer, or question and chunks on a miss | Exact and similar lookup with page check; membership/role check. |
| P5.3 | Answer from document | Question, current-version chunks | Cited answer, “not covered”, usage | Check budget, daily limit and slots; call the LLM only on a miss; validate citations and stop_reason. |
| P5.4 | Serve answers and shared Q&As | Stored or new answer, Q&A list, answer report | Cited answer, shared Q&A list, report to P8 | Return the answer; list questions, most asked first; hide removed answers; pass reports to moderation. |

**Diagram notes.** A cache hit updates only the counters in D5; a miss adds a Q&A and a usage record to D5 and the question vector to Chroma. The external flows of P5.1–P5.4 are those of P5 in Level 1: question, report, PDF, title and consent enter; the answer, the Q&A list and the document state leave. A reported answer goes from P5.4 to P8.

#### DFD Updates from Requirements Analysis

| **Diagram / process affected** | **Change from Requirements Analysis** | **Reason** | **Related requirement/component** |
|----|----|----|----|
| P5 — AI document assistant | Exact and similar cache lookup before the LLM call | ADR-0006 | FR-24, CMP-09 |
| P5.4 — Shared Q&As | Current and stale questions separated; removed text hidden | ADR-0006 | FR-25, FR-26, CMP-09 |
| P4, P5, P8 — AI usage | Usage record per call; budget and daily limit checked before the call | NFR-12; ADR-0013 | CMP-14 |
| P4 — Petitions | AI draft returned to the student and not stored | ADR-0004 | FR-15, CMP-08 |
| P8 — Moderation | Answer version and unchecked state added | ADR-0013 | FR-40–42, CMP-11 |
| P3–P7 → P8 | Notification events sent after the commit | ADR-0009 | FR-36, CMP-07 |

## Appendix A — API Surface Summary

The full contract is contracts/openapi.json. The table groups the main endpoints; all paths are under /api/v1.

| **Area** | **Main endpoints** | **Notes** |
|----|----|----|
| Auth | POST /auth/register, /verify-email, /resend-verification, /login, /refresh, /logout, /handoff, /handoff/exchange | Access JWT, rotating refresh token, one-time handoff code. |
| Users and profiles | GET /users/me, GET /profiles/{user_id}, GET/PUT /profiles/me/settings | Location badges can be hidden. |
| Courses | GET /courses, GET /courses/{course_id}, PUT/DELETE /courses/{course_id}/demand | Search and cursor pagination. |
| Communities | GET /communities/courses/{course_id}, PUT/DELETE /communities/{id}/membership, GET/POST …/announcements, …/threads, /communities/threads/{id}/comments | Comment polling with ?since=. |
| Study groups | GET/POST /study-groups, POST …/invitations, …/invitation/accept, …/invitation/decline, …/join-requests, PUT/DELETE …/membership, GET/POST …/messages | Public join or private request. |
| Petitions | GET/POST /petitions, POST /petitions/draft, PUT/DELETE /petitions/{id}/signature, GET /petitions/{id}/pdf | Draft is not stored; PDF for the creator. |
| Documents | GET/POST /slides/courses/{course_id}/documents, PUT /slides/documents/{id}/file, DELETE /slides/documents/{id}, GET/POST /slides/documents/{id}/questions | PDF up to 20 MB. |
| Campus | GET/POST /events, PATCH /events/{id}, POST /events/{id}/cancel, GET /locations, GET /clubs, GET /badges, POST /checkins | Position is not stored. |
| Listings | GET/POST /listings, PATCH /listings/{id}, POST …/join, …/leave, …/cancel | Capacity checked under a lock. |
| Notifications | GET /notifications, GET /notifications/unread-count, POST /notifications/{id}/read, POST /notifications/read-all | In-app only. |
| Moderation | POST /reports, GET /moderation/queue, POST /moderation/items/{id}/remove, …/dismiss, GET /moderation/unchecked, POST /moderation/unchecked/{id}/queue | Answers are identified by qa_id and answer_version. |
| Admin | /admin/users, /admin/courses/import, /admin/terms/current, /admin/clubs, /admin/locations, /admin/petition-threshold | Administrator role only. |

## Appendix B — Traceability

| **Design concern** | **Design response** | **Requirement** |
|----|----|----|
| Authentication and access | JWT + server session; role check on every request; revocable sessions | FR-01–05, 43; NFR-01/02 |
| Parallel module development | Modular monolith; discovery; public.py rule; architecture test | Maintainability; ADR-0001 |
| API consistency | OpenAPI-generated contract and shared client; error envelope; cursor; polling token | NFR-03/09/11; ADR-0002/0008/0009 |
| Document assistant correctness | Opened-document retrieval; page check; exact/similar cache; stale/removed rules | FR-23–27; NFR-04/09/13 |
| AI cost and fallback | Provider interface with designed fallback; usage record per call; monthly budget, daily user limit and concurrency slots | NFR-09/12; ADR-0004/0013 |
| Privacy | Position read once; no history; hide-location option | NFR-10; FR-48; ADR-0010 |
| Moderation | Publish-first; AI check; human removal; answer version identity | FR-40–42; ADR-0013 |
| Deployment | Railway: API, static web service, MySQL and Chroma volume; migrations before deploy | NFR-09; ADR-0012 |

ADR-0006–ADR-0014 were accepted in the WBS-17.4 design review, which was held within the team. Design decisions are recorded in docs/decisions/, the production AI budget in docs/deploy/railway.md and the evaluation results of the assistant and moderation in docs/evaluations/.

Prepared with AI assistance under the course AI policy; the team reviews and owns every design decision. The detailed AI-usage report is maintained separately.
