# Software Engineering — Project Plan

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E – Software Engineering |
| **Report name** | Project Plan |
| **Project title** | HiveITU |
| **Group name / number** | AI Mağdurları |
| **Group members** | Yusuf Ensar Baştuğ — 150220108, Cemalcan Sağlam — 150220721, Hamza Can — 150220005, Furkan Efe Öztürk — 150230095, Cenk Halis — 150230711 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-11-26 (v1.2); 2026-11-07 (v1.1); 2026-10-25 (v1.0) |
| **Document version** | 1.2 |

---

## Changelog

v1.1 revised the plan after the instructor's feedback (work done until 2026-11-08 kept its v1.0 data); v1.2 aligns it with Requirements Specification v1.1 and changes no dates before 2026-11-26. Section numbers refer to this document.


| Date | Plan version | Section(s) | Change | Reason |
|---|---|---|---|---|
| 2026-10-25 | 1.0 | All | Initial Project Plan released | — |
| 2026-11-07 | 1.1 | 1.3, 2 | New task **T-17 Analysis & Design**: WBS-17.1 analysis models, WBS-17.2 architecture design and design decision records (ADRs), WBS-17.3 document chat and question cache design, WBS-17.4 design reviews | Feedback: effort split should give 40–50% to analysis and design |
| 2026-11-07 | 1.1 | 1.3, 2 | Manual testing added: WBS-14.5 manual test case design, WBS-14.6 manual functional and exploratory testing, WBS-14.7 usability test, WBS-14.8 bug triage and regression testing; WBS-6.5 evaluation made mostly manual | Feedback: 30–40% testing, manual testing included |
| 2026-11-07 | 1.1 | 3 | Member hours of AI-assisted coding counted as 40% specification, 25% review and 35% hands-on coding; resulting split of development work: analysis & design 43%, testing 40%, coding 17% (v1.0: 17%, 18%, 66%) | Feedback: with AI writing code, human work moves to specifying, reviewing and testing |
| 2026-11-07 | 1.1 | 3 | AI share for coding kept at 80% as a provisional assumption; compared with logged hours and tokens at the end of Sprint 3 (22 Nov) | Feedback: AI savings are guesses until measured |
| 2026-11-07 | 1.1 | 1.1, 1.3, 2 | T-06 renamed **AI Course Document Assistant**: course documents are pre-loaded and students chat with them directly; new WBS-6.6 question cache (stored answers reused before calling the AI API) and WBS-6.7 shared questions per document | Feedback on the slide assistant design |
| 2026-11-07 | 1.1 | 2, 5 | New WBS-13.5 mock API server and seed data, so screens are built against the OpenAPI mock before their APIs exist | Feedback: make the work as parallel as possible |
| 2026-11-07 | 1.1 | 2, 7 | New WBS-16.4 effort, token and plan tracking: every WBS activity is an issue on GitHub Projects; hours by category and agent tokens (`ccusage`) logged weekly | Feedback: living plan, token reporting |
| 2026-11-07 | 1.1 | 1.2, 1.4 | Monthly spending limit and budget alerts on the AI API key; token usage of every AI call logged (NFR-12 in Requirements Specification v1.1) | Feedback: keep AI service costs under control |
| 2026-11-07 | 1.1 | 3, 4, 5 | Schedule rebuilt from member availability (8 h/week from 9 Nov, one activity at a time); Gantt and PERT drawn from the same table as the allocations; PERT shows member hand-offs and the critical chain; Gantt shows full activity names | Feedback: inconsistent durations, hand-offs not visible, unreadable charts |
| 2026-11-07 | 1.1 | 3, 5 | Seventeen implementation activities not yet started reduced by one size (S → T, M → S), since their design moved to T-17 | Keep the plan within capacity |
| 2026-11-07 | 1.1 | 5 | Must work and testing end 19 Dec, leaving 5 days before the 25 Dec code freeze; Should activities of T-07–T-10 and WBS-4.3 (28 h) are a fallback: only if the schedule slips, and with the Product Owner's and the TA's approval, they are dropped first; Should work not finished and regression-tested by 18 Dec is not included in v1.0.0; each activity has a named backup | Feedback: buffer before code freeze, single-person dependency |
| 2026-11-07 | 1.1 | 4 | Member effort 286 h → 368 h, 86% of the 426 h capacity | Result of the changes above |
| 2026-11-07 | 1.1 | 6 | New risks R-15 (wrong cached answer reused), R-16 (critical-chain member unavailable), R-17 (AI API cost); R-07, R-09, R-11, R-12 updated | New features and feedback |
| 2026-11-07 | 1.1 | 1.1, 5 | Report deadlines checked against the course calendar; Software Test report moved from 2026-12-27 to 2026-12-24, before the code freeze (its revision deadline); presentation in the week of 2026-12-28 | Feedback |
| 2026-11-26 | 1.2 | 1.1–1.4, 2 | Aligned with Requirements Specification v1.1: assistant answers only from the opened document; clubs and petition threshold added to WBS-12.2/12.3 (club and location parts Should); notifications as in FR-36; AI limit 20 USD/month | Requirements Specification v1.1 |
| 2026-11-26 | 1.2 | 4, 5 | WBS-8.3 and 7.2 moved from Cemalcan to Hamza; Should code work ends by 18 Dec | Should rule (Section 5.2) |
| 2026-11-26 | 1.2 | 1.1, 3, 6, 7 | First AI-share check moved from the end of Sprint 3 (22 Nov) to the end of Sprint 4 (6 Dec); issues may cover several WBS activities and list their WBS IDs | Too few pull requests by 22 Nov; issue structure of the repository |

---

## 1. Introduction

### 1.1 Scope

**Project overview:**
ITU students follow course demand, quota problems and campus life through scattered messaging groups, and there is no shared place to show how many students want a course or to act on it together. HiveITU is a web and mobile application exclusively for ITU students (registration with an `@itu.edu.tr` address). Students mark the courses they want to take and see per-course demand, gather in course communities, run collective petitions for quota increases, new sections or unoffered courses, and ask an AI assistant questions about the course documents, answered only from those documents. Around this core, the platform offers study groups, social listings, a club/university event calendar with a campus map, notifications and a location-based badge game that motivates students to explore the campus. Intended users are ITU students, community moderators, student club / organization representatives and system administrators.

**In scope:**

- Authentication & authorization with `@itu.edu.tr` email verification and four roles (student, community moderator, club/organization representative, administrator)
- Course catalog & demand tracking (want-to-take list, per-course demand and per-instructor preference counts; no ratings or reviews)
- Course communities with announcements, discussion threads and auto-refreshing comments
- Collective petitions with signatures, AI-assisted drafting and PDF export, including proposals for unoffered courses
- Course study groups (public/private, invitations, join requests)
- AI course document assistant: course slides are pre-loaded into each course's document library by moderators; students open a document and ask directly; answers come only from the opened document, with slide/page references; questions and answers are stored per document, shown to other students, and reused before any AI API call
- Social listings (sports, games and other activities) with capacity and join/leave
- Event calendar & campus map based on predefined campus locations
- Campus badge game (location check-in and activity badges)
- In-app notifications & user profiles
- Web application, and an Expo (React Native) mobile application in which course features are reachable through the embedded mobile-optimized web interface
- Moderation & admin panel (web only), cloud deployment and CI/CD
- Automated and manual testing (functional, exploratory, usability, regression)

**Priorities within the scope:** T-07 Social Listings, T-08 Event Calendar & Campus Map (web screens), T-09 Campus Badge Game, T-10 Notifications & Profiles, the petition PDF export (WBS-4.3) and club and location administration (in WBS-12.2/12.3) are **Should** features. They stay in scope as agreed in the project charter and are scheduled after the Must work of their owners. Only if the schedule slips, and with the Product Owner's and the TA's approval, are they the first to be dropped (fallback plan in Section 5.2). All other in-scope features are **Must**.

**Optional scope:**

- Native mobile screens for course features (catalog, communities, petitions, study groups, document assistant) replacing the embedded web view
- Badge leaderboard
- Graduation project showcase
- Physical book exchange listings

**Out of scope:**

- Real-time chat, file sharing and voice/video calls in study groups
- Sharing PDF copies of books; instructor ratings and reviews; document upload by users without the moderator role
- Training or fine-tuning AI models
- Integration with ITU's official student information system (course data is uploaded by administrators as CSV)
- Free-form location picking, continuous/background location tracking and storing location history
- GPS spoofing detection, push notifications, offline mode, app store publishing, payment processing

**Assumptions and constraints:**

- **Time:** The plan covers 11 weeks, from 2026-10-12 (Sprint 1) to 2026-12-28 (week of the final presentation), in two-week sprints. Code freeze and the v1.0.0 release are on 2026-12-25. Report deadlines were checked against the course calendar: Project Plan 2026-10-25, Requirements Specification 2026-11-08, Requirements Analysis 2026-11-29, Software Design 2026-12-13, Software Test 2026-12-24 (due in the week of 2026-12-21; its revision deadline is the code freeze); demo 2026-12-26 and presentation in the week of 2026-12-28.
- **Team:** 5 members. Until 2026-11-08 each member worked 7 hours per week; from 2026-11-09 the plan uses 8 hours per week per member (0.2 FTE, with 1 FTE = 40 hours). Human capacity is 140 h + 286 h = 426 h (10.65 man-weeks).
- **AI agents:** Claude (AI-01) and Gemini (AI-02) work as team members under the supervision of the assigned member. For coding activities the plan assumes the AI agent produces about 80% of the work and the member about 20%. This share is **provisional**: from 2026-11-09 member hours and agent tokens are logged per pull request and compared with the plan at the end of Sprint 4 (2026-12-06); the estimates are updated if the measured share differs (Section 3).
- **Where human effort goes:** with AI agents generating most of the code, the members' part of a coding activity is mostly specifying, reviewing and testing. Member hours of coding activities are therefore counted as 40% specification (analysis & design), 25% review (testing) and 35% hands-on coding (Section 3).
- **Technology:** Python/FastAPI, MySQL 8, React + TypeScript (MUI), Expo (React Native), Claude API (Claude Haiku 5.5), sentence-transformers and Chroma for document search, Brevo for email, Docker, GitHub Actions and Railway; a mock API server generated from the OpenAPI contract for parallel frontend work.
- **Budget:** Only free tiers and small costs: Railway Hobby plan (about 5 USD per month after deployment starts), Claude Haiku API usage for the product and the members' existing AI agent subscriptions. The API key has a monthly spending limit with budget alerts, and every AI call's token usage is logged.
- **Process:** Test-first development; every WBS activity is tracked in a GitHub issue (one issue may cover several WBS activities of one feature) with estimate, owner, backup, priority and status; feature branches and pull requests with at least one approving review; no direct commits to main; hours and tokens logged weekly (WBS-16.4).

### 1.2 Deliverables

These are the products of the project; all reports together form the Documentation deliverable (D-07).

| Deliverable ID | Deliverable name | Description / contents | Acceptance criterion |
|---|---|---|---|
| D-01 | Backend Service & REST API | FastAPI service with MySQL database, business logic, authorization and seed data for all in-scope features | All in-scope endpoints implemented and documented in OpenAPI; backend tests pass in CI |
| D-02 | Web Application | React + TypeScript web client for students, moderators, club representatives and administrators, including the admin panel and the embed mode used by the mobile app | All in-scope web flows work against the deployed API in desktop and mobile browsers; E2E tests pass |
| D-03 | Mobile Application | Expo (React Native) app with native screens for authentication, badge game, campus map & events, listings, notifications and profile; course features through the embedded web interface | App runs on Android and iOS via Expo; every in-scope feature is reachable from mobile; mobile tests pass |
| D-04 | AI Services | Document assistant answering from course documents, with question cache and shared questions; AI-assisted petition drafting; AI content moderation using Claude Haiku 5.5 | Sample questions answered with correct references; a repeated question is answered with no API call; token usage of every call logged; drafting and moderation work on test data |
| D-05 | Cloud Deployment & DevOps Infrastructure | Docker environment, mock API server, CI/CD pipelines, Railway deployment with managed secrets and migrations, v1.0.0 release | main deploys automatically; the application is reachable at a public URL; AI API spending limit and alerts set; v1.0.0 tagged on 2026-12-25 |
| D-06 | Test Suite | Unit, integration, E2E, mobile UI and non-functional tests with coverage reporting; manual test plan, cases and execution records | All tests green in CI; backend coverage ≥ 70%; every user story has a manual test case; high-priority manual cases pass on web, Android and iOS |
| D-07 | Documentation | Project Plan, Requirements Specification, Requirements Analysis, Software Design (with ADRs) and Software Test reports; README/setup guide; user guide; AI usage report with hours and tokens; demo and presentation material | Each report released on GitHub by its deadline and TA comments resolved; guides allow a new developer to run the system |

### 1.3 Functional Requirements / Tasks

| Task ID | Functional requirement / task | Description | Related deliverable ID(s) |
|---|---|---|---|
| T-01 | Authentication & Authorization | Registration only with `@itu.edu.tr`, email verification, login, role-based access for four roles on web and mobile | D-01, D-02, D-03 |
| T-02 | Course Catalog & Demand Tracking | Term course list, "want to take" list, per-course demand and per-instructor preference counts | D-01, D-02 |
| T-03 | Course Communities & Discussions | Course community pages with announcements, threads and comments that auto-refresh while open | D-01, D-02, D-03 |
| T-04 | Collective Petitions | Petition campaigns with signatures, AI-assisted drafting, PDF export; unoffered-course proposals that open a community after a demand threshold | D-01, D-02, D-04 |
| T-05 | Course Study Groups | Public/private groups attached to a course community with invitations, join requests and owner permissions | D-01, D-02 |
| T-06 | AI Course Document Assistant | Course document library loaded by moderators; direct chat with a document; answers only from that document with slide/page references; question cache before the AI API call; shared questions per document; access for community members only | D-01, D-02, D-04 |
| T-07 | Social Listings (Should) | Categorized listings any user can create, with place, time, capacity and join/leave | D-01, D-02, D-03 |
| T-08 | Event Calendar & Campus Map (Should) | Events published by clubs and the university at predefined campus locations; calendar, map and happening-now filter | D-01, D-02, D-03 |
| T-09 | Campus Badge Game (Should) | Check-in at campus locations within a radius, location and activity badges, badge collection | D-01, D-03 |
| T-10 | Notifications & User Profiles (Should) | In-app notification center and profiles showing badges, communities and listings | D-01, D-02, D-03 |
| T-11 | Client Application Foundation | UI/UX design, web and mobile app skeletons, embedded web view and auth handoff between mobile and web | D-02, D-03 |
| T-12 | Moderation & Admin Panel | Content reporting, AI moderation, user/role management, course CSV upload, petition threshold, club and campus location management (web only) | D-01, D-02, D-04 |
| T-13 | Infrastructure & Deployment | Docker environment, mock API server, CI/CD pipelines, Railway deployment, code freeze and release | D-05 |
| T-14 | Testing & Quality Assurance | Test strategy, integration, E2E, mobile UI and non-functional tests, manual test design and execution, usability and regression testing, coverage reporting | D-06 |
| T-15 | Documentation & Reporting | Course reports, user guide, AI usage report, demo and final presentation | D-07 |
| T-16 | Project Management & Coordination | Sprint planning, board management, customer communication, review coordination, effort and token tracking | D-07 |
| T-17 | Analysis & Design | Analysis models, architecture design and design decision records, document chat and cache design, design reviews | D-01, D-04, D-07 |

### 1.4 Non-functional Issues

| Quality attribute | Requirement / concern | How it will be assessed |
|---|---|---|
| Security | Only verified `@itu.edu.tr` users; passwords hashed; JWT expiry; role-based access on every endpoint; study group threads and course documents visible only to members; secrets never stored in the repository | Authorization tests for every role (WBS-14.2); dependency scan and basic OWASP checks (WBS-14.4); review of secrets configuration |
| Performance | API responses under 500 ms (p95) for list/detail endpoints at 50 concurrent users; stored (cached) assistant answers under 1 s, new answers within 10 s; comment refresh every 5–10 s without noticeable load | Load test on the deployed API (WBS-14.4); timing of assistant queries (WBS-6.5) |
| Usability | Responsive web UI usable on phones; consistent MUI-based design across web and mobile; main flows (sign a petition, join a listing, check in) completable in ≤ 3 steps | Wireframe review (WBS-11.4); usability test with 3–5 students (WBS-14.7) |
| Reliability | Clear error messages; failed AI or email calls do not break core flows; database migrations reversible; automatic redeploy from main | Integration tests with mocked external services (WBS-14.2); deployment checks after each merge (WBS-13.3) |
| Privacy | Location checked only at check-in and never stored as history; only the visited campus location and badges saved; course documents shared only within the course community | Code review of location handling; data model review in the Software Design report |
| Maintainability | Test-first development, CI on every PR, shared TypeScript API types for web and mobile, design decisions recorded as ADRs, documented setup | CI status and coverage report (≥ 70% backend); review checklist in the PR template; ADR review (WBS-17.4) |
| Cost | AI API spending stays within 20 USD per month; alerts at 80% of the limit; token usage of every call logged; repeated questions served from stored answers | Provider console configuration (WBS-13.3); token log and cache hit count (WBS-6.5) |

---

## 2. Project Plan — Work Breakdown Structure (WBS)

Each task from Section 1.3 is decomposed into activities sized on the five-level scale T = Tiny · S = Small · M = Medium · L = Large · XL = Extra-large.

| WBS activity ID | Parent task ID | Activity / subtask | Description / completion condition | Size | Priority |
|---|---|---|---|---|---|
| WBS-1.1 | T-01 | User, role & auth API (register/login, JWT, @itu.edu.tr check) | Users can register only with @itu.edu.tr and log in; JWT issued; unit tests pass | M | Must |
| WBS-1.2 | T-01 | Email verification with Brevo | Verification email sent via Brevo; unverified accounts cannot log in | T | Must |
| WBS-1.3 | T-01 | Role-based authorization | Endpoints enforce student, moderator, club representative and admin roles; tests cover denied access | T | Must |
| WBS-1.4 | T-01 | Web authentication screens | Register, login and verification screens work against the API | T | Must |
| WBS-1.5 | T-01 | Mobile authentication screens & secure token storage | Mobile login/register works; token stored with secure storage | T | Must |
| WBS-2.1 | T-02 | Course & term data model, CSV import API | Course and term tables exist; admin CSV import loads a term | S | Must |
| WBS-2.2 | T-02 | Want-to-take list, demand & instructor preference API | Students add/remove courses; demand and instructor preference counts returned | T | Must |
| WBS-2.3 | T-02 | Web course catalog & demand screens | Catalog, course detail and "want to take" list screens show live counts | T | Must |
| WBS-3.1 | T-03 | Community, announcement, thread & comment API (polling) | Communities, announcements, threads and comments CRUD; endpoint returns new comments since a timestamp | S | Must |
| WBS-3.2 | T-03 | Web community pages with auto-refreshing comments | Community pages render; comments auto-refresh while the page is open | T | Must |
| WBS-3.3 | T-03 | Mobile access to community pages via embedded web | Community pages open inside the mobile app without a second login | T | Must |
| WBS-4.1 | T-04 | Petition, signature & unoffered-course proposal API | Petitions can be created and signed; course proposals open a community after the threshold | T | Must |
| WBS-4.2 | T-04 | AI-assisted petition drafting (Claude Haiku 5.5) | Draft petition text generated from campaign data and editable before publishing | T | Must |
| WBS-4.3 | T-04 | Petition PDF export | Signed petition exported as a PDF with signature count | T | Should |
| WBS-4.4 | T-04 | Web petition & course proposal screens | Petition, signing and course proposal flows usable on web | T | Must |
| WBS-5.1 | T-05 | Study group, membership, invitation & join request API | Public/private groups with invitations and join requests; owner permissions enforced | T | Must |
| WBS-5.2 | T-05 | Web study group screens | Group list, creation, invitation and group thread screens work | T | Must |
| WBS-6.1 | T-06 | Slide search prototype (pypdf, sentence-transformers, Chroma) | Prototype answers a question from a sample PDF with a page reference | S | Must |
| WBS-6.2 | T-06 | Course document library: slide upload & indexing | Moderators/admins load slide PDFs; they are chunked, embedded and stored in Chroma per course | S | Must |
| WBS-6.3 | T-06 | Question answering API with slide/page references | Answers only from the opened document with slide/page references; members only | S | Must |
| WBS-6.4 | T-06 | Web document chat screen | Student opens a document and asks directly; answers shown with references | T | Must |
| WBS-6.5 | T-06 | Answer quality & cache evaluation | Accuracy, cache reuse and cached/uncached response time measured on a sample question set; results documented | T | Must |
| WBS-6.6 | T-06 | Question cache (local lookup before API call) | Normalized exact match, then similarity match on stored questions per document; stored answer returned with no API call; stale answers regenerated | S | Must |
| WBS-6.7 | T-06 | Shared questions per document | API and web section list earlier questions with answers per document, most asked first; report-wrong-answer action | S | Must |
| WBS-7.1 | T-07 | Listing API (categories, capacity, join/leave) | Listings CRUD with categories, capacity and join/leave; capacity enforced | S | Should |
| WBS-7.2 | T-07 | Web listing screens | Listing list, detail, create and join screens work on web | T | Should |
| WBS-7.3 | T-07 | Mobile listing screens | Listing list, detail, create and join screens work on mobile | T | Should |
| WBS-8.1 | T-08 | Campus locations dataset & seed data | Seed file with 15–25 Ayazağa locations (coordinates, category, check-in radius) loaded | T | Should |
| WBS-8.2 | T-08 | Event API (club publishing, happening-now filter) | Club representatives publish events at campus locations; happening-now filter works | S | Should |
| WBS-8.3 | T-08 | Web event calendar & campus map | Calendar view and Leaflet map with event pins on web | T | Should |
| WBS-8.4 | T-08 | Mobile event & campus map screens | Event list, calendar and map screens on mobile | S | Should |
| WBS-9.1 | T-09 | Badge & check-in API (geofence, activity badges) | Check-in validated against location radius; location and activity badges awarded | S | Should |
| WBS-9.2 | T-09 | Mobile badge game screens | Map, check-in and badge collection screens on mobile | T | Should |
| WBS-9.3 | T-09 | Location simulation mode for testing & demo | Developer/demo mode simulates a location to trigger check-ins | T | Should |
| WBS-9.4 | T-09 | Campus field test of check-in radii | Check-in tested at several campus locations; radii adjusted | T | Should |
| WBS-10.1 | T-10 | Notification & profile API | Notifications for the events of FR-36; profile API | T | Should |
| WBS-10.2 | T-10 | Web notification center & profile | Notification center and profile pages on web | T | Should |
| WBS-10.3 | T-10 | Mobile notification & profile screens | Notification and profile screens on mobile | T | Should |
| WBS-11.1 | T-11 | Expo learning spike & app skeleton | Expo app runs on Android and iOS with navigation, theme and shared API client | M | Must |
| WBS-11.2 | T-11 | Embedded web view, web embed mode & auth handoff | Course features open in an embedded web view with auth handoff; web embed mode hides web navigation | T | Must |
| WBS-11.3 | T-11 | Web app skeleton (Vite, routing, MUI theme, API client) | Web app runs with routing, MUI theme and shared API client | S | Must |
| WBS-11.4 | T-11 | UI/UX wireframes & design system (web & mobile) | Wireframes for main web and mobile screens and a basic design system approved by the team | S | Must |
| WBS-12.1 | T-12 | Content reporting & AI moderation | Users report content; AI flags inappropriate listings, threads and comments for moderators | T | Must |
| WBS-12.2 | T-12 | Admin panel web screens | Admin screens for users, roles, CSV upload, threshold; clubs and locations (Should) | T | Must |
| WBS-12.3 | T-12 | Admin APIs (users, roles, CSV, threshold, clubs, locations) | Admin endpoints for users, roles, CSV upload, threshold; clubs and locations (Should) | T | Must |
| WBS-13.1 | T-13 | Docker development environment | Backend and MySQL start with one Docker Compose command | T | Must |
| WBS-13.2 | T-13 | CI pipeline for backend, web & mobile | CI runs lint and tests for backend, web and mobile on every PR | S | Must |
| WBS-13.3 | T-13 | Railway deployment, secrets & migrations | main deploys automatically to Railway; secrets and migrations handled; AI API spending limit and alerts set | S | Must |
| WBS-13.4 | T-13 | Code freeze & v1.0.0 release | Code freeze; v1.0.0 release tagged on main and deployed | T | Must |
| WBS-13.5 | T-13 | Mock API server & seed data | Mock server generated from the OpenAPI contract with seed data; web and mobile screens run against it | T | Must |
| WBS-14.1 | T-14 | Test strategy & test plan (automated + manual) | Test-first rules, naming, coverage targets, manual test rounds and devices defined | T | Must |
| WBS-14.2 | T-14 | Backend integration & API tests | Integration and contract tests cover all API modules and run in CI | S | Must |
| WBS-14.3 | T-14 | Web E2E (Playwright) & mobile UI tests | Playwright E2E tests for main web flows and mobile UI tests for native screens pass in CI | S | Must |
| WBS-14.4 | T-14 | Non-functional tests (performance, security) & coverage report | Response time and basic security checks done; coverage report published | T | Must |
| WBS-14.5 | T-14 | Manual test case design | Manual test cases written from the acceptance criteria; every user story covered | S | Must |
| WBS-14.6 | T-14 | Manual functional & exploratory testing | Test rounds at sprint ends on web, Android and iOS; defects recorded as issues | S | Must |
| WBS-14.7 | T-14 | Usability test with 3–5 students | Task-based walkthrough held; findings recorded and prioritized | T | Must |
| WBS-14.8 | T-14 | Bug triage & regression testing | Defects triaged; fixes re-tested; manual regression suite passed before code freeze | T | Must |
| WBS-15.1 | T-15 | Project Plan report | Released as project-plan-v1.0, v1.1 and v1.2 | S | Must |
| WBS-15.2 | T-15 | Requirements Specification report (user stories) | Requirements Specification with user stories released | S | Must |
| WBS-15.3 | T-15 | Requirements Analysis report | Requirements Analysis report released | S | Must |
| WBS-15.4 | T-15 | Software Design report | Software Design report (architecture, ADRs, data model, API, UI) released | S | Must |
| WBS-15.5 | T-15 | Software Test report & AI usage report | Software Test report and AI usage report (hours and tokens) released | T | Must |
| WBS-15.6 | T-15 | Demo, final presentation & user guide | Demo given from v1.0.0; final presentation and user guide delivered | T | Must |
| WBS-16.1 | T-16 | Sprint planning, board & meeting management | Sprints planned and closed on the GitHub board; meetings held with notes | T | Must |
| WBS-16.2 | T-16 | Customer communication & requirement intake | Customer meetings attended; customer-requests issues opened within 48 hours | T | Must |
| WBS-16.3 | T-16 | Review coordination & AI usage tracking | Every PR reviewed by a teammate; AI usage section filled in every PR | T | Must |
| WBS-16.4 | T-16 | Effort, token & plan tracking | Hours by category and agent tokens (ccusage) logged weekly; issues and their WBS IDs kept current; plan re-estimated each sprint | T | Must |
| WBS-17.1 | T-17 | Analysis models | Use case, domain, activity and sequence diagrams for the main flows reviewed | S | Must |
| WBS-17.2 | T-17 | Architecture design & decision records (ADRs) | Architecture drawn; each major decision recorded as an ADR with options, choice and reason | M | Must |
| WBS-17.3 | T-17 | Document chat & question cache design | Ingestion, retrieval, prompt, cache lookup order, similarity threshold and stale-answer rule documented | T | Must |
| WBS-17.4 | T-17 | Design reviews | Three review sessions with the team and the TA; decisions recorded in the ADRs | T | Must |

**WBS decomposition notes:**

- **Design before build.** T-17 holds the analysis and design work of the remaining project: analysis models (input of the Requirements Analysis report), architecture and design decision records and design reviews (input of the Software Design report), and the design of the document chat and question cache.
- **Parallel work.** Every functional task is split by layer (backend API, web screens, mobile screens). WBS-13.5 publishes a mock API server generated from the OpenAPI contract, with seed data, so web and mobile screens are built and tested before their APIs exist; integration is verified in WBS-14.2 and WBS-14.3.
- **Testing.** Unit tests are part of each implementation activity (test-first). WBS-14.x covers cross-cutting automated tests and the manual testing added in v1.1: test case design, test rounds at sprint ends, a usability test and regression testing before the code freeze.
- **Mobile.** Course features on mobile are delivered through the embedded web view (WBS-11.2, WBS-3.3); converting them to native screens is optional scope and is not estimated.
- **Continuous work.** Report activities (WBS-15.x) follow the fixed course deadlines; project management and tracking (WBS-16.x) run over the whole project.
- **Size.** No activity is larger than M, so every activity fits into one sprint.

> **Course guideline note:** User stories for these subtasks are written in the separate requirements document (Requirements Specification v1.1, 2026-11-26); this project plan defines and sizes the subtasks.

---

## 3. Estimates

Total effort is the work one developer would need without AI support; member hours are the part done by the team. Member hours are also divided into analysis & design (A), testing (T), coding (C) and management/reports outside the split (M), as explained under the table.

| WBS activity ID | Size | Estimated effort (man-weeks) | Basis / assumptions |
|---|---|---|---|
| WBS-1.1 | M | 1 | API module comparable to a typical CRUD module; AI 80% / members 20% → 8 member h (specification 3.2 h, review 2.0 h, coding 2.8 h). |
| WBS-1.2 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-1.3 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-1.4 | T | 0.25 | List, detail and form screens of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-1.5 | T | 0.25 | List, detail and form screens of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-2.1 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-2.2 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-2.3 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-3.1 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). Sized M in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-3.2 | T | 0.25 | List, detail and form screens of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-3.3 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-4.1 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-4.2 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-4.3 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-4.4 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-5.1 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-5.2 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-6.1 | S | 0.5 | Learning spike with a technology new to the team, sized one level higher; AI 80% / members 20% → 4 member h, counted as coding. |
| WBS-6.2 | S | 0.5 | Implementation work of typical size; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-6.3 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-6.4 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-6.5 | T | 0.25 | Test work of typical size for the scope; AI 20% / members 80% → 8 member h (testing). |
| WBS-6.6 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-6.7 | S | 0.5 | Implementation work of typical size; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-7.1 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-7.2 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-7.3 | T | 0.25 | List, detail and form screens of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-8.1 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-8.2 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-8.3 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-8.4 | S | 0.5 | List, detail and form screens of typical size; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-9.1 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-9.2 | T | 0.25 | List, detail and form screens of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-9.3 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-9.4 | T | 0.25 | Hands-on testing with devices or students; 100% human → 10 member h (testing). |
| WBS-10.1 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-10.2 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-10.3 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-11.1 | M | 1 | Learning spike with a technology new to the team, sized one level higher; AI 80% / members 20% → 8 member h, counted as coding. |
| WBS-11.2 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-11.3 | S | 0.5 | API module comparable to a typical CRUD module; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-11.4 | S | 0.5 | Analysis and design work; AI agents draft diagrams and text (50%), members make and justify the decisions (50%) → 10 member h (analysis & design). |
| WBS-12.1 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-12.2 | T | 0.25 | List, detail and form screens built against the mock API; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). Sized S in v1.0; one level lower in v1.1 because its design moved to T-17. |
| WBS-12.3 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-13.1 | T | 0.25 | Implementation work of typical size; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-13.2 | S | 0.5 | List, detail and form screens of typical size; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-13.3 | S | 0.5 | Implementation work of typical size; AI 80% / members 20% → 4 member h (specification 1.6 h, review 1.0 h, coding 1.4 h). |
| WBS-13.4 | T | 0.25 | Release checklist, tagging and deployment check; AI 25% / members 75% → 7.5 member h (testing). |
| WBS-13.5 | T | 0.25 | API module comparable to a typical CRUD module; AI 80% / members 20% → 2 member h (specification 0.8 h, review 0.5 h, coding 0.7 h). |
| WBS-14.1 | T | 0.25 | Test work of typical size for the scope; AI 50% / members 50% → 5 member h (testing). |
| WBS-14.2 | S | 0.5 | Test work of typical size for the scope; AI 80% / members 20% → 4 member h (testing). |
| WBS-14.3 | S | 0.5 | Test work of typical size for the scope; AI 80% / members 20% → 4 member h (testing). |
| WBS-14.4 | T | 0.25 | Test work of typical size for the scope; AI 80% / members 20% → 2 member h (testing). |
| WBS-14.5 | S | 0.5 | Test work of typical size for the scope; AI 50% / members 50% → 10 member h (testing). |
| WBS-14.6 | S | 0.5 | Hands-on testing with devices or students; 100% human → 20 member h (testing). |
| WBS-14.7 | T | 0.25 | Hands-on testing with devices or students; 100% human → 10 member h (testing). |
| WBS-14.8 | T | 0.25 | Test work of typical size for the scope; AI 20% / members 80% → 8 member h (testing). |
| WBS-15.1 | S | 0.5 | Report comparable to earlier course reports; AI 50% / members 50% → 10 member h; fixed deadline window. |
| WBS-15.2 | S | 0.5 | Report comparable to earlier course reports; AI 50% / members 50% → 10 member h; fixed deadline window. |
| WBS-15.3 | S | 0.5 | Report comparable to earlier course reports; AI 50% / members 50% → 10 member h; fixed deadline window. |
| WBS-15.4 | S | 0.5 | Report comparable to earlier course reports; AI 50% / members 50% → 10 member h; fixed deadline window. |
| WBS-15.5 | T | 0.25 | Report comparable to earlier course reports; AI 50% / members 50% → 5 member h; fixed deadline window. |
| WBS-15.6 | T | 0.25 | Report comparable to earlier course reports; AI 50% / members 50% → 5 member h; fixed deadline window. |
| WBS-16.1 | T | 0.25 | Continuous effort until 2026-12-28; 100% human → 10 member h (outside the effort split). |
| WBS-16.2 | T | 0.25 | Continuous effort until 2026-12-28; 100% human → 10 member h (outside the effort split). |
| WBS-16.3 | T | 0.25 | Continuous effort until 2026-12-28; 100% human → 10 member h (outside the effort split). |
| WBS-16.4 | T | 0.25 | Continuous effort until 2026-12-28; 100% human → 10 member h (outside the effort split). |
| WBS-17.1 | S | 0.5 | Analysis and design work; AI agents draft diagrams and text (50%), members make and justify the decisions (50%) → 10 member h (analysis & design). |
| WBS-17.2 | M | 1 | Analysis and design work; AI agents draft diagrams and text (50%), members make and justify the decisions (50%) → 20 member h (analysis & design). |
| WBS-17.3 | T | 0.25 | Analysis and design work; AI agents draft diagrams and text (30%), members make and justify the decisions (70%) → 7 member h (analysis & design). |
| WBS-17.4 | T | 0.25 | Three team review sessions with the TA; 100% human → 10 member h (analysis & design). |
| **Total** | — | **26.25** | — |

**Member hours by phase** (from the basis column above):

| Phase | Member hours | Share of development work |
|---|---|---|
| Analysis & design (A) | 135 | 43% |
| Testing (T) | 124 | 40% |
| Coding (C) | 54 | 17% |
| Management and Project Plan/demo reports (outside the split) | 55 | — |
| **Total member hours** | **368** | |

**Effort split.** Of the 312 h of development work (A + T + C), analysis & design takes **43%**, testing **40%** and coding **17%**, inside the ranges of the Week 3 estimation slides (40–50% / 30–40% / 15–20%). In v1.0, counted the same way as written (all member hours of coding activities as coding), the split was 17% / 18% / 66%.

**Estimation method:**

1. **Sizing:** The team sized each activity on the T–XL scale by comparing it with typical pieces of work (a CRUD API module, a list/detail screen, a report chapter). Activities with a technology new to the team were sized one level higher. In v1.1, implementation activities not yet started were sized one level lower, because their analysis, architecture and API contract are now produced in T-17 and WBS-13.5.
2. **Size → effort:** T = 0.25, S = 0.5, M = 1, L = 1.5, XL = 2.5 man-weeks (1 man-week = 40 hours) of total effort.
3. **AI agents:** Coding activities 80% AI / 20% members (provisional, see below); reports and test strategy 50/50; analysis and design 30–50% AI (agents draft diagrams, ADR text and OpenAPI files; members decide); manual test case design 50/50; regression and answer evaluation 20% AI; release 25/75; management, customer communication, design reviews, manual test rounds, usability and field tests 100% human. The agents' part is tracked as token usage per pull request.
4. **Phase of member hours:** For coding activities, member hours are split 40% specification and acceptance criteria (A), 25% review of the generated code and its tests (T) and 35% hands-on coding, integration and fixes (C). Learning spikes (WBS-6.1, 11.1) count fully as coding; the release (WBS-13.4) as testing. Analysis models, ADRs, design reviews, UI/UX design and the Requirements, Analysis and Design reports count as A; test activities, evaluation, the field test and the Software Test report as T; WBS-15.1, 15.6 and 16.x stay outside the split (M).
5. **Result:** Total effort is 26.25 man-weeks, of which 368 member hours (9.19 man-weeks). Capacity is 426 h, so the plan uses 86% of it.

**The 80% AI share and the 40/25/35 split are provisional.** The team had not measured them before v1.1. From 2026-11-09 each pull request records member hours by category and agent tokens (WBS-16.4). At the end of Sprint 4 (2026-12-06) the measured values replace the assumptions; the check planned for Sprint 3 was moved because too few pull requests had been merged by 2026-11-22. If the AI share is below 70%, the Should activities are dropped in the order of Section 5.2 and the remaining activities are re-estimated.

**Effort versus duration:** From 2026-11-09 a member has 8 hours per week. Continuous work (meetings, tracking, design reviews, manual test rounds, reports) takes its share of each week first; the remaining hours go to one activity at a time in priority order (Must features, then tests, then Should features). An activity's duration is therefore its member hours divided by the hours its owner has free in those weeks; the AI agent's work runs alongside the member and does not add calendar time. Section 5 is computed this way.

---

## 4. Resources

### 4.1 Team Structure and Member Roles

| Member ID | Student ID | Role(s) | Main responsibilities | Backup |
|---|---|---|---|---|
| M-01 Yusuf Ensar Baştuğ | 150220108 | Backend, Mobile & DevOps Developer / Project Manager | Core backend (auth, courses, communities, study groups, badges, notifications), architecture and ADRs, backend integration tests, CI pipeline, location simulation, release; sprint planning, design review organization and plan tracking. Planned member effort: 1.98 man-weeks (≈79 h) | M-05 Cenk |
| M-02 Cemalcan Sağlam | 150220721 | Mobile & Frontend Developer / Product Owner | Mobile screens, embedded web view and auth handoff, web study group screens; analysis models, manual test case design, usability test, non-functional tests; customer (TA) communication and backlog prioritization. Planned member effort: 1.75 man-weeks (≈70 h) | M-04 Furkan |
| M-03 Hamza Can | 150220005 | Backend & AI Integration Developer / Scrum Master | AI services (document assistant, question cache, petition drafting, moderation), admin APIs, web listing/event screens, cache design and evaluation, ADRs, release support; meeting facilitation and board hygiene. Planned member effort: 1.83 man-weeks (≈73 h) | M-01 Yusuf |
| M-04 Furkan Efe Öztürk | 150230095 | Frontend Developer (Web) & UI/UX Designer / Documentation Lead | UI/UX design, web skeleton and most web screens, shared questions screen, admin panel UI, analysis models, E2E and usability tests, answer evaluation; coordination of all reports. Planned member effort: 1.95 man-weeks (≈78 h) | M-02 Cemalcan |
| M-05 Cenk Halis | 150230711 | Backend, Mobile & DevOps Developer / QA Lead | Expo app foundation, mock API server, course demand and petition APIs, Docker and Railway deployment, cache design, ADRs; test strategy, manual test design and test rounds, review coordination, effort and token tracking. Planned member effort: 1.69 man-weeks (≈68 h) | M-01 Yusuf |
| AI-01 Claude (AI agent) | — | AI agent | Code and test generation, diagram and documentation drafting, code review support; works only through an assigned member, output reviewed in pull requests | — |
| AI-02 Gemini (AI agent) | — | AI agent | Research and brainstorming, documentation and wireframe drafting, code and test generation support; works only through an assigned member, output reviewed in pull requests | — |

### 4.2 Member-to-Activity Assignment

Allocation is the average share of a full-time week (40 h) spent on the activity while it runs: member hours on the activity ÷ (40 h × its duration in weeks). Members work at most 0.2 FTE (8 h/week) in total from 2026-11-09 and 0.175 FTE (7 h/week) before. For AI agents the allocation is a human-equivalent FTE: the work the agent contributes per week alongside the members. Each activity also has a named backup who takes over if the owner is unavailable. Dates of each activity are in Section 5.2.

| WBS activity ID | Assigned member | Responsibility | Allocation to activity (FTE) |
|---|---|---|---|
| WBS-1.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 8 h | 0.10 |
| WBS-1.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.40 (human-equivalent) |
| WBS-1.2 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.12 |
| WBS-1.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-1.3 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.12 |
| WBS-1.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-1.4 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.09 |
| WBS-1.4 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-1.5 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.09 |
| WBS-1.5 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-2.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 4 h | 0.14 |
| WBS-2.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-2.2 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.09 |
| WBS-2.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-2.3 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.12 |
| WBS-2.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-3.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Hamza); 2 h | 0.03 |
| WBS-3.1 | M-05 Cenk | Co-owner: shares the work; 2 h | 0.03 |
| WBS-3.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.28 (human-equivalent) |
| WBS-3.2 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.07 |
| WBS-3.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.28 (human-equivalent) |
| WBS-3.3 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.09 |
| WBS-3.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-4.1 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.12 |
| WBS-4.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-4.2 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.12 |
| WBS-4.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-4.3 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.09 |
| WBS-4.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-4.4 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.12 |
| WBS-4.4 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-5.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.12 |
| WBS-5.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-5.2 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.09 |
| WBS-5.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-6.1 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-6.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-6.2 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-6.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-6.3 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-6.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-6.4 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.12 |
| WBS-6.4 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-6.5 | M-03 Hamza | Owner: does the work with AI drafts (backup: Yusuf); 4 h | 0.06 |
| WBS-6.5 | M-04 Furkan | Co-owner: shares the work; 4 h | 0.06 |
| WBS-6.5 | AI-01 Claude | Drafts text, diagrams or test cases (20% of the work) | 0.03 (human-equivalent) |
| WBS-6.6 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.10 |
| WBS-6.6 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.40 (human-equivalent) |
| WBS-6.7 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 4 h | 0.12 |
| WBS-6.7 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-7.1 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-7.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-7.2 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.12 |
| WBS-7.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-7.3 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.06 |
| WBS-7.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.23 (human-equivalent) |
| WBS-8.1 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.12 |
| WBS-8.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-8.2 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-8.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-8.3 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.12 |
| WBS-8.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-8.4 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 4 h | 0.09 |
| WBS-8.4 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-9.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 4 h | 0.06 |
| WBS-9.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.23 (human-equivalent) |
| WBS-9.2 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.07 |
| WBS-9.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.28 (human-equivalent) |
| WBS-9.3 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.09 |
| WBS-9.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-9.4 | M-01 Yusuf | Owner: does the work (backup: Cenk); 5 h | 0.07 |
| WBS-9.4 | M-04 Furkan | Co-owner: shares the work; 5 h | 0.07 |
| WBS-10.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.09 |
| WBS-10.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-10.2 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.12 |
| WBS-10.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-10.3 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 2 h | 0.12 |
| WBS-10.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-11.1 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.06 |
| WBS-11.1 | M-02 Cemalcan | Co-owner: shares the work; 4 h | 0.06 |
| WBS-11.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.51 (human-equivalent) |
| WBS-11.2 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Cenk); 1 h | 0.04 |
| WBS-11.2 | M-04 Furkan | Co-owner: shares the work; 1 h | 0.04 |
| WBS-11.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-11.3 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 4 h | 0.10 |
| WBS-11.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.40 (human-equivalent) |
| WBS-11.4 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 10 h | 0.11 |
| WBS-11.4 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.11 (human-equivalent) |
| WBS-12.1 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.09 |
| WBS-12.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-12.2 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cemalcan); 2 h | 0.12 |
| WBS-12.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-12.3 | M-03 Hamza | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.12 |
| WBS-12.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-13.1 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.12 |
| WBS-13.1 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-13.2 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 4 h | 0.14 |
| WBS-13.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-13.3 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 4 h | 0.14 |
| WBS-13.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.56 (human-equivalent) |
| WBS-13.4 | M-01 Yusuf | Owner: does the work with AI drafts (backup: Cenk); 3.75 h | 0.16 |
| WBS-13.4 | M-03 Hamza | Co-owner: shares the work; 3.75 h | 0.16 |
| WBS-13.4 | AI-01 Claude | Drafts text, diagrams or test cases (25% of the work) | 0.11 (human-equivalent) |
| WBS-13.5 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 2 h | 0.09 |
| WBS-13.5 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-14.1 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 5 h | 0.12 |
| WBS-14.1 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.12 (human-equivalent) |
| WBS-14.2 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 4 h | 0.12 |
| WBS-14.2 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.47 (human-equivalent) |
| WBS-14.3 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Yusuf); 1.33 h | 0.02 |
| WBS-14.3 | M-02 Cemalcan | Co-owner: shares the work; 1.33 h | 0.02 |
| WBS-14.3 | M-05 Cenk | Co-owner: shares the work; 1.33 h | 0.02 |
| WBS-14.3 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.28 (human-equivalent) |
| WBS-14.4 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 2 h | 0.09 |
| WBS-14.4 | AI-01 Claude | Drafts code and tests (80% of the work) | 0.35 (human-equivalent) |
| WBS-14.5 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 5 h | 0.06 |
| WBS-14.5 | M-02 Cemalcan | Co-owner: shares the work; 5 h | 0.06 |
| WBS-14.5 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.12 (human-equivalent) |
| WBS-14.6 | M-01 Yusuf | Participant; 4 h | 0.03 |
| WBS-14.6 | M-02 Cemalcan | Participant; 4 h | 0.03 |
| WBS-14.6 | M-03 Hamza | Participant; 4 h | 0.03 |
| WBS-14.6 | M-04 Furkan | Participant; 4 h | 0.03 |
| WBS-14.6 | M-05 Cenk | Participant; 4 h | 0.03 |
| WBS-14.7 | M-04 Furkan | Owner: does the work (backup: Cenk); 5 h | 0.06 |
| WBS-14.7 | M-02 Cemalcan | Co-owner: shares the work; 5 h | 0.06 |
| WBS-14.8 | M-01 Yusuf | Owner: does the work with AI drafts (backup: Cenk); 2.67 h | 0.09 |
| WBS-14.8 | M-02 Cemalcan | Co-owner: shares the work; 2.67 h | 0.09 |
| WBS-14.8 | M-04 Furkan | Co-owner: shares the work; 2.67 h | 0.09 |
| WBS-14.8 | AI-01 Claude | Drafts text, diagrams or test cases (20% of the work) | 0.07 (human-equivalent) |
| WBS-15.1 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cenk); 5 h | 0.07 |
| WBS-15.1 | M-04 Furkan | Co-owner: shares the work; 5 h | 0.07 |
| WBS-15.1 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.13 (human-equivalent) |
| WBS-15.2 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Cenk); 5 h | 0.06 |
| WBS-15.2 | M-04 Furkan | Co-owner: shares the work; 5 h | 0.06 |
| WBS-15.2 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.12 (human-equivalent) |
| WBS-15.3 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Furkan); 5 h | 0.04 |
| WBS-15.3 | M-03 Hamza | Co-owner: shares the work; 5 h | 0.04 |
| WBS-15.3 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.08 (human-equivalent) |
| WBS-15.4 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cenk); 3.33 h | 0.04 |
| WBS-15.4 | M-03 Hamza | Co-owner: shares the work; 3.33 h | 0.04 |
| WBS-15.4 | M-02 Cemalcan | Co-owner: shares the work; 3.33 h | 0.04 |
| WBS-15.4 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.12 (human-equivalent) |
| WBS-15.5 | M-05 Cenk | Owner: specifies, reviews and integrates (backup: Yusuf); 5 h | 0.08 |
| WBS-15.5 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.08 (human-equivalent) |
| WBS-15.6 | M-04 Furkan | Owner: specifies, reviews and integrates (backup: Cenk); 2.5 h | 0.15 |
| WBS-15.6 | M-02 Cemalcan | Co-owner: shares the work; 2.5 h | 0.15 |
| WBS-15.6 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.29 (human-equivalent) |
| WBS-16.1 | M-01 Yusuf | Owner: does the work (backup: Cenk); 5 h | 0.01 |
| WBS-16.1 | M-03 Hamza | Co-owner: shares the work; 5 h | 0.01 |
| WBS-16.2 | M-02 Cemalcan | Owner: does the work (backup: Furkan); 10 h | 0.02 |
| WBS-16.3 | M-05 Cenk | Owner: does the work (backup: Yusuf); 10 h | 0.02 |
| WBS-16.4 | M-05 Cenk | Owner: does the work (backup: Hamza); 5 h | 0.02 |
| WBS-16.4 | M-01 Yusuf | Co-owner: shares the work; 5 h | 0.02 |
| WBS-17.1 | M-02 Cemalcan | Owner: specifies, reviews and integrates (backup: Cenk); 5 h | 0.10 |
| WBS-17.1 | M-04 Furkan | Co-owner: shares the work; 5 h | 0.10 |
| WBS-17.1 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.19 (human-equivalent) |
| WBS-17.2 | M-01 Yusuf | Owner: specifies, reviews and integrates (backup: Cemalcan); 6.67 h | 0.04 |
| WBS-17.2 | M-03 Hamza | Co-owner: shares the work; 6.67 h | 0.04 |
| WBS-17.2 | M-05 Cenk | Co-owner: shares the work; 6.67 h | 0.04 |
| WBS-17.2 | AI-01 Claude | Drafts text, diagrams or test cases (50% of the work) | 0.12 (human-equivalent) |
| WBS-17.3 | M-03 Hamza | Owner: does the work with AI drafts (backup: Yusuf); 3.5 h | 0.08 |
| WBS-17.3 | M-05 Cenk | Co-owner: shares the work; 3.5 h | 0.08 |
| WBS-17.3 | AI-01 Claude | Drafts text, diagrams or test cases (30% of the work) | 0.07 (human-equivalent) |
| WBS-17.4 | M-01 Yusuf | Participant; 2 h | 0.01 |
| WBS-17.4 | M-02 Cemalcan | Participant; 2 h | 0.01 |
| WBS-17.4 | M-03 Hamza | Participant; 2 h | 0.01 |
| WBS-17.4 | M-04 Furkan | Participant; 2 h | 0.01 |
| WBS-17.4 | M-05 Cenk | Participant; 2 h | 0.01 |

**Availability or allocation constraints:** Members share exam dates at sprint planning; the plan leaves 58 h of capacity unplanned (14% of 426 h), spread across weeks, plus a 5-day buffer before the code freeze. If a member is unavailable, the backup takes over that member's activities and drops their own Should work first.

---

## 5. Schedule

### 5.1 PERT Chart — Activity Sequence

The PERT chart covers the work from 2026-11-09; activities finished before that date are grouped in the "Done work" node. Each node shows the WBS ID, a short name, duration in days, dates and owners. Grey arrows are dependencies, colored dashed arrows are member hand-offs (the same member moving to their next activity), red marks the critical chain and dashed nodes are Should work.

<div class="landscape">

![PERT chart](pert.png)

</div>

**PERT notes (activity durations and dependencies):** Durations are in calendar days and follow from each activity's member hours and the owner's free hours in those weeks (Section 3, effort versus duration). Dependencies: analysis models feed the Requirements Analysis report and the ADRs feed the Software Design report; the mock API server (WBS-13.5) lets all screens start before their APIs; the cache design, cache, shared questions and evaluation run in sequence (WBS-17.3 → 6.6 → 6.7 → 6.5); mobile community pages (WBS-3.3) follow the embedded web view (WBS-11.2); test case design precedes the manual test rounds; backend and E2E tests precede regression testing; regression testing, the usability test, the answer evaluation and the non-functional tests all precede the release. Backend, web and mobile activities of different features run in parallel; member hand-offs show where one member's next activity has to wait for their previous one.

### 5.2 Critical Path and Total Project Duration

**Critical path (in activity order):**
`WBS-17.3 → WBS-12.3 → WBS-12.1 → WBS-4.2 → WBS-6.6 → WBS-6.7 → WBS-6.5 → WBS-14.7 → WBS-13.4`

| Critical-path activity ID | Duration (weeks) | Reason it is critical |
|---|---|---|
| WBS-17.3 | 1.14 | Starts the document assistant chain on 2026-11-09 (Hamza, Cenk); the cache cannot be built before its design |
| WBS-12.3 | 0.43 | Member hand-off: Hamza's next Must activity after his share of WBS-17.3 (2026-11-13 – 11-15) |
| WBS-12.1 | 0.57 | Member hand-off: Hamza's next Must activity (2026-11-15 – 11-18) |
| WBS-4.2 | 0.43 | Member hand-off: Hamza's next Must activity (2026-11-18 – 11-20); the cache starts the day it ends |
| WBS-6.6 | 1.00 | Depends on WBS-17.3; Hamza works on it 2026-11-20 – 11-26 |
| WBS-6.7 | 0.86 | Depends on the cache API (WBS-6.6); Furkan starts it the next day (2026-11-27 – 12-02) |
| WBS-6.5 | 1.71 | Depends on WBS-6.7; starts the next day (2026-12-03 – 12-14), shared by Hamza and Furkan |
| WBS-14.7 | 2.00 | Member hand-off: Furkan finishes the usability test (2026-12-06 – 12-19) after his share of WBS-6.5 and the E2E tests; it is the last Must activity |
| WBS-13.4 | 0.57 | Release after all Must work and testing; 2026-12-21 – 12-24, before the 2026-12-25 code freeze |

**Total project schedule:** **11 weeks**, from **2026-10-12** to **2026-12-28**.

**Critical-path explanation:** The path was traced backwards on the PERT network of Section 5.1, starting from the release, through both dependency arrows and member hand-offs (dashed arrows): at each step the activity that held the next one's start, either as its predecessor or as the same member's previous activity, was followed. There is no unexplained gap on the path: every start follows either a predecessor's end or the member's previous activity. The chain ends on 2026-12-19, five days before the code freeze; the project end (2026-12-28) is fixed by the course calendar, so these 5 days are the schedule's float. A delay of Hamza or Furkan moves the whole chain, which is why both have named backups (below). Report deadlines (WBS-15.x) are fixed milestones and are not part of the path.

**Buffer.** The plan keeps two buffers before the code freeze:

- **Time buffer:** 2026-12-20 to 2026-12-24 (5 days) between the end of Must work and testing and the code freeze; the release preparation (WBS-13.4) runs in it.
- **Feature buffer (fallback plan):** 28 member hours of Should work (WBS-4.3, 7.2, 8.3, 9.1, 9.3, 9.4, 10.1, 10.2, 10.3) scheduled after the Must work of their owners. These features remain in scope as agreed in the charter. Only if the AI share falls short or a member loses a week, and with the Product Owner's and the TA's approval, they are dropped in the order WBS-9.4, 7.2, 8.3, 4.3, then the rest of T-09 and T-10.
- **Should work after regression testing:** Should work must be finished and regression-tested by 2026-12-18 to go into v1.0.0. In this schedule all Should code work ends by 2026-12-18, inside the regression window (WBS-14.8); WBS-8.3 and WBS-7.2 were moved to Hamza in v1.2 for this. The field test WBS-9.4 runs until the code freeze (2026-12-25) and only adjusts check-in radii (configuration data), so it needs no new regression run.

**Key-person cover.** The critical path depends on Hamza and Furkan. Hamza's activities pass to Yusuf (with Cenk, who co-designed the cache); Furkan's to Cemalcan, who already shares WBS-14.3 and 14.7. The backup drops their own Should work to make room.

| WBS | Activity | Owner(s) | Start | End | Duration (days) | Priority |
|---|---|---|---|---|---|---|
| WBS-1.1 | User, role & auth API (register/login, JWT, @itu.edu.tr check) | Yusuf | 2026-10-12 | 2026-10-25 | 14 | Must |
| WBS-6.1 | Slide search prototype (pypdf, sentence-transformers, Chroma) | Hamza | 2026-10-12 | 2026-10-16 | 5 | Must |
| WBS-11.1 | Expo learning spike & app skeleton | Cenk, Cemalcan | 2026-10-12 | 2026-10-22 | 11 | Must |
| WBS-11.4 | UI/UX wireframes & design system (web & mobile) | Furkan | 2026-10-12 | 2026-10-27 | 16 | Must |
| WBS-14.1 | Test strategy & test plan (automated + manual) | Cenk | 2026-10-12 | 2026-10-18 | 7 | Must |
| WBS-15.1 | Project Plan report | Yusuf, Furkan | 2026-10-12 | 2026-10-24 | 13 | Must |
| WBS-16.1 | Sprint planning, board & meeting management | Yusuf, Hamza | 2026-10-12 | 2026-12-27 | 77 | Must |
| WBS-16.2 | Customer communication & requirement intake | Cemalcan | 2026-10-12 | 2026-12-27 | 77 | Must |
| WBS-16.3 | Review coordination & AI usage tracking | Cenk | 2026-10-12 | 2026-12-27 | 77 | Must |
| WBS-8.1 | Campus locations dataset & seed data | Hamza | 2026-10-17 | 2026-10-19 | 3 | Should |
| WBS-6.2 | Course document library: slide upload & indexing | Hamza | 2026-10-20 | 2026-10-24 | 5 | Must |
| WBS-13.1 | Docker development environment | Cenk | 2026-10-23 | 2026-10-25 | 3 | Must |
| WBS-6.3 | Question answering API with slide/page references | Hamza | 2026-10-25 | 2026-10-29 | 5 | Must |
| WBS-15.2 | Requirements Specification report (user stories) | Cemalcan, Furkan | 2026-10-25 | 2026-11-07 | 14 | Must |
| WBS-1.5 | Mobile authentication screens & secure token storage | Cemalcan | 2026-10-26 | 2026-10-29 | 4 | Must |
| WBS-13.2 | CI pipeline for backend, web & mobile | Yusuf | 2026-10-26 | 2026-10-30 | 5 | Must |
| WBS-11.3 | Web app skeleton (Vite, routing, MUI theme, API client) | Furkan | 2026-10-28 | 2026-11-03 | 7 | Must |
| WBS-7.1 | Listing API (categories, capacity, join/leave) | Hamza | 2026-10-30 | 2026-11-03 | 5 | Should |
| WBS-8.4 | Mobile event & campus map screens | Cemalcan | 2026-10-30 | 2026-11-06 | 8 | Should |
| WBS-1.2 | Email verification with Brevo | Yusuf | 2026-10-31 | 2026-11-02 | 3 | Must |
| WBS-13.3 | Railway deployment, secrets & migrations | Cenk | 2026-10-31 | 2026-11-04 | 5 | Must |
| WBS-2.1 | Course & term data model, CSV import API | Yusuf | 2026-11-03 | 2026-11-07 | 5 | Must |
| WBS-1.4 | Web authentication screens | Furkan | 2026-11-04 | 2026-11-07 | 4 | Must |
| WBS-8.2 | Event API (club publishing, happening-now filter) | Hamza | 2026-11-04 | 2026-11-08 | 5 | Should |
| WBS-7.3 | Mobile listing screens | Cemalcan | 2026-11-07 | 2026-11-12 | 6 | Should |
| WBS-9.2 | Mobile badge game screens | Cenk | 2026-11-07 | 2026-11-11 | 5 | Should |
| WBS-1.3 | Role-based authorization | Yusuf | 2026-11-08 | 2026-11-10 | 3 | Must |
| WBS-3.2 | Web community pages with auto-refreshing comments | Furkan | 2026-11-08 | 2026-11-12 | 5 | Must |
| WBS-15.3 | Requirements Analysis report | Cemalcan, Hamza | 2026-11-08 | 2026-11-28 | 21 | Must |
| WBS-3.1 | Community, announcement, thread & comment API (polling) | Yusuf, Cenk | 2026-11-09 | 2026-11-18 | 10 | Must |
| WBS-13.5 | Mock API server & seed data | Cenk | 2026-11-09 | 2026-11-12 | 4 | Must |
| WBS-16.4 | Effort, token & plan tracking | Cenk, Yusuf | 2026-11-09 | 2026-12-27 | 49 | Must |
| WBS-17.1 | Analysis models | Cemalcan, Furkan | 2026-11-09 | 2026-11-17 | 9 | Must |
| WBS-17.3 | Document chat & question cache design | Hamza, Cenk | 2026-11-09 | 2026-11-16 | 8 | Must · critical chain |
| WBS-5.1 | Study group, membership, invitation & join request API | Yusuf | 2026-11-12 | 2026-11-14 | 3 | Must |
| WBS-12.3 | Admin APIs (users, roles, CSV, threshold, clubs, locations) | Hamza | 2026-11-13 | 2026-11-15 | 3 | Must |
| WBS-2.3 | Web course catalog & demand screens | Furkan | 2026-11-14 | 2026-11-16 | 3 | Must |
| WBS-17.2 | Architecture design & decision records (ADRs) | Yusuf, Hamza, Cenk | 2026-11-14 | 2026-12-11 | 28 | Must |
| WBS-12.1 | Content reporting & AI moderation | Hamza | 2026-11-15 | 2026-11-18 | 4 | Must |
| WBS-17.4 | Design reviews | All members | 2026-11-15 | 2026-12-12 | 28 | Must |
| WBS-4.4 | Web petition & course proposal screens | Furkan | 2026-11-16 | 2026-11-18 | 3 | Must |
| WBS-5.2 | Web study group screens | Cemalcan | 2026-11-17 | 2026-11-20 | 4 | Must |
| WBS-2.2 | Want-to-take list, demand & instructor preference API | Cenk | 2026-11-18 | 2026-11-21 | 4 | Must |
| WBS-4.2 | AI-assisted petition drafting (Claude Haiku 5.5) | Hamza | 2026-11-18 | 2026-11-20 | 3 | Must |
| WBS-6.4 | Web document chat screen | Furkan | 2026-11-18 | 2026-11-20 | 3 | Must |
| WBS-6.6 | Question cache (local lookup before API call) | Hamza | 2026-11-20 | 2026-11-26 | 7 | Must · critical chain |
| WBS-11.2 | Embedded web view, web embed mode & auth handoff | Cemalcan, Furkan | 2026-11-20 | 2026-11-23 | 4 | Must |
| WBS-12.2 | Admin panel web screens | Furkan | 2026-11-20 | 2026-11-22 | 3 | Must |
| WBS-4.1 | Petition, signature & unoffered-course proposal API | Cenk | 2026-11-21 | 2026-11-23 | 3 | Must |
| WBS-10.1 | Notification & profile API | Yusuf | 2026-11-21 | 2026-11-24 | 4 | Should |
| WBS-14.5 | Manual test case design | Cenk, Cemalcan | 2026-11-21 | 2026-12-04 | 14 | Must |
| WBS-10.2 | Web notification center & profile | Furkan | 2026-11-23 | 2026-11-25 | 3 | Should |
| WBS-14.6 | Manual functional & exploratory testing | All members | 2026-11-23 | 2026-12-16 | 24 | Must |
| WBS-3.3 | Mobile access to community pages via embedded web | Cemalcan | 2026-11-24 | 2026-11-27 | 4 | Must |
| WBS-10.3 | Mobile notification & profile screens | Yusuf | 2026-11-24 | 2026-11-26 | 3 | Should |
| WBS-9.1 | Badge & check-in API (geofence, activity badges) | Yusuf | 2026-11-26 | 2026-12-07 | 12 | Should |
| WBS-6.7 | Shared questions per document | Furkan | 2026-11-27 | 2026-12-02 | 6 | Must · critical chain |
| WBS-14.2 | Backend integration & API tests | Yusuf | 2026-11-27 | 2026-12-02 | 6 | Must |
| WBS-15.4 | Software Design report | Furkan, Hamza, Cemalcan | 2026-11-29 | 2026-12-12 | 14 | Must |
| WBS-6.5 | Answer quality & cache evaluation | Hamza, Furkan | 2026-12-03 | 2026-12-14 | 12 | Must · critical chain |
| WBS-14.3 | Web E2E (Playwright) & mobile UI tests | Furkan, Cemalcan, Cenk | 2026-12-04 | 2026-12-13 | 10 | Must |
| WBS-14.7 | Usability test with 3–5 students | Furkan, Cemalcan | 2026-12-06 | 2026-12-19 | 14 | Must |
| WBS-9.3 | Location simulation mode for testing & demo | Yusuf | 2026-12-07 | 2026-12-10 | 4 | Should |
| WBS-4.3 | Petition PDF export | Yusuf | 2026-12-10 | 2026-12-13 | 4 | Should |
| WBS-9.4 | Campus field test of check-in radii | Yusuf, Furkan | 2026-12-13 | 2026-12-25 | 13 | Should |
| WBS-8.3 | Web event calendar & campus map | Hamza | 2026-12-14 | 2026-12-16 | 3 | Should |
| WBS-14.8 | Bug triage & regression testing | Yusuf, Cemalcan, Furkan | 2026-12-14 | 2026-12-18 | 5 | Must |
| WBS-15.5 | Software Test report & AI usage report | Cenk | 2026-12-14 | 2026-12-24 | 11 | Must |
| WBS-7.2 | Web listing screens | Hamza | 2026-12-16 | 2026-12-18 | 3 | Should |
| WBS-14.4 | Non-functional tests (performance, security) & coverage report | Cemalcan | 2026-12-16 | 2026-12-19 | 4 | Must |
| WBS-13.4 | Code freeze & v1.0.0 release | Yusuf, Hamza | 2026-12-21 | 2026-12-24 | 4 | Must · critical chain |
| WBS-15.6 | Demo, final presentation & user guide | Furkan, Cemalcan | 2026-12-25 | 2026-12-27 | 3 | Must |

**Milestones:** Project Plan 2026-10-25 · Requirements Specification 2026-11-08 · Requirements Analysis 2026-11-29 · Software Design 2026-12-13 · regression testing 2026-12-14 – 12-18 · Must work and tests done 2026-12-19 · Software Test report 2026-12-24 · code freeze and v1.0.0 2026-12-25 · demo 2026-12-26 · final presentation in the week of 2026-12-28.

### 5.3 Gantt Chart — Project Timeline

Full activity names, owners and member hours. Grey bars are finished, hatched bars are Should work, red outlines mark the critical chain, the yellow band is the buffer before the code freeze.

**Part 1 — T-17 and T-01 to T-07**

![Gantt chart part 1](gantt1.png)

<div class="pb"></div>

**Part 2 — T-08 to T-16**

![Gantt chart part 2](gantt2.png)

**Schedule consistency check:** The WBS (Section 2), estimates (Section 3), member assignment (Section 4.2), the date table of Section 5.2 and both charts are generated from one activity table, so sizes, member hours, owners, durations and dates agree. Checks performed: every activity's member hours equal size × 40 h × member share; allocations follow from member hours and duration; no member is scheduled above 8 h in any week from 2026-11-09; every successor starts after its predecessors end; each report activity ends by its course deadline; Must work and testing end by 2026-12-19, before the 2026-12-25 code freeze.

---

## 6. Risks

### 6.1 Risk Impact / Probability Chart

Probability and impact are scored from 1 (lowest) to 5 (highest). The register is listed in ascending order of probability, then impact.

| Risk ID | Risk description | Probability (1–5) | Impact (1–5) | Risk score (P × I) | Affected WBS activity ID(s) |
|---|---|---|---|---|---|
| R-01 | A team member becomes unavailable for a long period | 1 | 5 | 5 | Activities of that member |
| R-02 | Git / release process mistakes (direct push to main, release targeting the wrong branch, deleted release) | 2 | 2 | 4 | WBS-13.4, WBS-15.1–15.5, WBS-16.3 |
| R-03 | Railway deployment problems or plan limits/costs block the cloud deployment | 2 | 3 | 6 | WBS-13.3, WBS-13.4, WBS-9.4 |
| R-04 | Changes, outages or usage limits of third-party services (Claude API, Brevo, AI agent subscriptions) | 2 | 3 | 6 | WBS-1.2, WBS-4.2, WBS-6.3, WBS-12.1 |
| R-09 | Frontend–backend integration mismatches caused by parallel development | 2 | 3 | 6 | WBS-13.5, WBS-11.2, WBS-14.2, WBS-14.3 |
| R-17 | AI API costs exceed the budget | 2 | 3 | 6 | WBS-6.3, WBS-6.6, WBS-4.2, WBS-12.1, WBS-13.3 |
| R-05 | Privacy or copyright issues with course documents or location data | 2 | 4 | 8 | WBS-6.2, WBS-6.3, WBS-9.1 |
| R-06 | GPS inaccuracy near or inside buildings makes check-ins unreliable | 3 | 2 | 6 | WBS-9.1, WBS-9.2, WBS-9.4 |
| R-07 | The document assistant gives wrong or unsupported answers | 3 | 3 | 9 | WBS-6.2, WBS-6.3, WBS-6.5, WBS-6.6 |
| R-08 | Scope creep from new customer requests during the term | 3 | 3 | 9 | WBS-16.2, WBS-15.2 |
| R-10 | Workload of other courses (midterms, assignments) pushes weekly hours below plan | 3 | 3 | 9 | All activities running in those weeks, e.g. WBS-17.2, WBS-15.3, WBS-14.6 |
| R-11 | Defects or security issues in AI-generated code pass unnoticed | 3 | 4 | 12 | All implementation activities, WBS-14.4, WBS-14.6, WBS-16.3 |
| R-12 | AI agents save less effort than the assumed 80% on coding activities | 3 | 4 | 12 | All coding activities, WBS-16.4 |
| R-13 | Mobile work turns out larger than estimated | 3 | 4 | 12 | WBS-11.1, WBS-1.5, WBS-7.3, WBS-8.4, WBS-9.2, WBS-10.3 |
| R-15 | A wrong or outdated cached answer reaches many students, because one stored answer serves every later asker | 3 | 4 | 12 | WBS-6.6, WBS-6.7, WBS-6.5 |
| R-16 | A member on the critical chain (Hamza, Furkan) loses a week | 3 | 4 | 12 | WBS-6.6, WBS-6.7, WBS-14.3, WBS-14.7, WBS-6.5 |
| R-14 | Learning curve of new technologies (FastAPI, React/TypeScript, React Native/Expo, slide search) slows development | 4 | 4 | 16 | WBS-1.1, WBS-6.1, WBS-11.1, WBS-11.3 |

| Impact ↓ / Probability → | 1 (Very low) | 2 (Low) | 3 (Medium) | 4 (High) | 5 (Very high) |
|---|---|---|---|---|---|
| **1 — Very low** | — | — | — | — | — |
| **2 — Low** | — | R-02 | R-06 | — | — |
| **3 — Medium** | — | R-03, R-04, R-09, R-17 | R-07, R-08, R-10 | — | — |
| **4 — High** | — | R-05 | R-11, R-12, R-13, R-15, R-16 | R-14 | — |
| **5 — Very high** | R-01 | — | — | — | — |

### 6.2 Risk Mitigation / Aversion Plan

| Risk ID | Related WBS activity ID(s) | Mitigation / avoidance strategy | Responsible member | Contingency if risk occurs |
|---|---|---|---|---|
| R-14 | WBS-1.1, WBS-6.1, WBS-11.1, WBS-11.3 | Learning spikes and skeletons in Sprint 1; new-technology activities sized one level higher; AI agents used for explanations and examples | M-01 Yusuf | Pair programming with the member who learned faster; simplify the affected feature |
| R-11 | Implementation activities, WBS-14.4, WBS-14.6, WBS-16.3 | Every AI output goes through a PR reviewed by a member who did not write the prompt; tests written first; manual test rounds by members who did not build the feature; regression testing before the freeze; security checks in WBS-14.4 | M-05 Cenk | Revert the change, add a regression test and record the error type in the AI usage report |
| R-12 | All coding activities, WBS-16.4 | Member hours and agent tokens logged per PR from 2026-11-09; measured AI share compared with the plan at the end of Sprint 4 (2026-12-06) and every later sprint | M-01 Yusuf | Below 70%: drop Should work in the order of Section 5.2 and re-estimate the remaining activities |
| R-13 | WBS-11.1, WBS-1.5, WBS-7.3, WBS-8.4, WBS-9.2, WBS-10.3 | Expo learning spike first; course features via the embedded web view; mobile Should screens scheduled last | M-05 Cenk | Keep more features in the embedded web view; drop remaining Should mobile screens |
| R-15 | WBS-6.6, WBS-6.7, WBS-6.5 | Answers carry references; "report wrong answer" on every shared question; stored answers marked stale when a document changes; similarity threshold tuned on the evaluation set | M-03 Hamza | Delete the answer so it is regenerated; reuse exact matches only |
| R-16 | WBS-6.6, WBS-6.7, WBS-14.3, WBS-14.7, WBS-6.5 | Named backup for every activity (Section 4.2); backups take part in the design reviews of the activities they cover | M-01 Yusuf | Backup takes over and drops their own Should work; the 5-day buffer absorbs the rest |
| R-07 | WBS-6.2–6.6 | Early prototype in Sprint 1; answers only from matching passages with references; "no answer" when nothing relevant is found; manual evaluation of answers and cache (WBS-6.5); design reviewed in WBS-17.4 | M-03 Hamza | Show the matching passages instead of a generated answer; tune how documents are split and searched |
| R-08 | WBS-16.2, WBS-15.2 | Charter scope as the baseline; every request becomes a customer-requests issue prioritized by the PO against capacity | M-02 Cemalcan | Accept only high-value requests and move equivalent work to optional scope; document refusals with a reason |
| R-10 | All activities in exam weeks | Members share exam dates at sprint planning; lighter work planned for those weeks; 58 h of unplanned capacity and a 5-day buffer before the freeze | M-03 Hamza | Use the buffer; move Should activities to the end or drop them; backups take over urgent items |
| R-05 | WBS-6.2, WBS-6.3, WBS-9.1 | Documents visible only to the course community; uploader confirms sharing rights; location checked only at check-in and never stored | M-02 Cemalcan | Remove the affected content immediately; disable the feature until resolved |
| R-03 | WBS-13.3, WBS-13.4, WBS-9.4 | Deploy early; identical Docker images locally and on Railway; spending limit set | M-05 Cenk | Run the demo from a local Docker deployment; switch to a free alternative (e.g. Render + Aiven MySQL) |
| R-04 | WBS-1.2, WBS-4.2, WBS-6.3, WBS-12.1 | External services wrapped behind one interface and mocked in tests; usage monitored; two different AI agents available | M-03 Hamza | Switch the LLM provider or email service behind the same interface; use the other AI agent for development |
| R-06 | WBS-9.1, WBS-9.2, WBS-9.4 | Generous check-in radius for large buildings; field test at several locations; location simulation mode | M-01 Yusuf | Increase radii or use building entrance points; use simulation mode for the demo |
| R-09 | WBS-13.5, WBS-11.2, WBS-14.2, WBS-14.3 | OpenAPI contract and mock server before screens; shared TypeScript API types; contract and integration tests in CI | M-04 Furkan | Reserve the end of each sprint for integration fixes; pair the frontend and backend owners |
| R-17 | WBS-6.3, WBS-6.6, WBS-4.2, WBS-12.1, WBS-13.3 | Monthly spending limit and budget alerts on the API key; token usage of every call logged; question cache avoids repeated calls | M-05 Cenk | Pause AI petition drafting and moderation calls; run the answer evaluation on a smaller sample |
| R-01 | Activities of the member | At least two members know every area (shared activities, named backups, cross-reviews); decisions documented in ADRs and PRs | M-01 Yusuf | Backup takes over at the next sprint planning; drop Should work; move lowest-priority features to optional scope |
| R-02 | WBS-13.4, WBS-15.1–15.5, WBS-16.3 | Written GitHub workflow guide, PR template, direct-push guard; release checklist (target = report branch, file verified in the release) | M-05 Cenk | Fix with a new commit in the same PR; never delete a release; inform the TA if a release target was wrong |

---

## 7. Plan Tracking

The plan is a living document; it is updated at every sprint review from what the team logs.

- **GitHub Projects board:** every WBS activity is tracked in an issue that lists its WBS ID(s), estimate (member hours), owner, backup, priority (Must/Should), sprint and status; one issue may cover several WBS activities of one feature. The board is the live version of Sections 4.2 and 5.
- **Hours by category:** each member logs hours on the issue as specification, review/testing or coding, which checks the split of Section 3.
- **Agent tokens:** token usage of project-related AI agent sessions is recorded weekly per member with `ccusage` and kept in `docs/ai-usage/`; the AI usage report (WBS-15.5) summarises hours and tokens per activity.
- **AI share check:** at the end of Sprint 4 (2026-12-06) and each later sprint, logged member hours on AI-assisted activities are compared with the estimates; the AI share and the remaining estimates are updated if they differ by more than 10 percentage points.
- **AI service cost:** the Anthropic API key used by the application has a monthly spending limit and alerts at 50% and 80% of it; the backend logs input and output tokens of every call.
- **Responsible:** M-05 Cenk and M-01 Yusuf (WBS-16.4).
