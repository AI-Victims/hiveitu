# HiveITU — Test Specification

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Test Specification |
| **Project title** | HiveITU |
| **Group name** | AI Mağdurları |
| **Group members** | Yusuf Ensar Baştuğ — 150220108, Cemalcan Sağlam — 150220721, Hamza Can — 150220005, Furkan Efe Öztürk — 150230095, Cenk Halis — 150230711 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-12-27 |
| **Document version** | 1.0 |

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|---|---|---|---|---|
| 1.0 | 2026-12-27 | Cemalcan Sağlam | All | Added | First version: test plan and results for release v1.0.0 |

## 1. Introduction

HiveITU is a web and mobile application for ITU students. It combines course demand, course communities, petitions, study groups, a document assistant, listings, events, badges and moderation. This document defines how release **v1.0.0** is tested and reports the results. It uses the requirement (`FR`, `NFR`) and use case (`UC`) IDs of the Requirements Specification and the component IDs (`CMP`) of the Design Specification.

Detailed manual steps are in `docs/qa/manual-test-cases.md`; this document refers to them by source ID. Section 2 is the test plan, Section 3 the additional tests and Section 4 the results. The report and the 27 December automated runs were prepared with AI assistance.

## 2. Test Plan

### 2.1 Testing Strategy

**Selected strategy:** bottom-up testing, ordered by risk. Units are tested first, then modules together, then the complete system.

**Rationale:** The backend is a modular monolith and the web and mobile clients depend on its API. A fault in access rules, signatures or answers would reach every client, so the lower layers must be reliable first. Real lower layers also reduce the need for stubs. Scenarios marked P1 (core features, access control) run before P2.

The table shows what each stage tests, where, and when it starts and ends.

| Stage | Components or behaviors under test | Environment and test data | Entry condition | Completion criterion |
|---|---|---|---|---|
| Unit | Functions, services, endpoints and UI components of CMP-01 to CMP-14 | pytest with MySQL 8.4 test database; Vitest; Jest; fixtures and doubles | Code compiles; lint and type checks pass | All tests pass; backend coverage at least 70% |
| Integration | Flows across modules, access contract, external failures, web and mobile flows | Real API and database; fake AI and e-mail; Playwright with mock API; Maestro on Android | Unit stage is green | All flows pass; no operation without an access rule |
| System | 17 use cases on web, Android and iOS; Section 3 tests | Release build; local and Railway deployments; test accounts, 23 campus locations | Integration is green; build deployed | No open critical defect; every P1 case passes; NFR targets met or deviation recorded |

**Execution order:** unit → integration → API and UI black box cases → device cases → additional tests.

**Test data reset:** each backend test runs in a transaction that is rolled back. Browser and mobile tests start from fresh mock data. Each API regression uses new accounts and course codes in a separate database.

**Repetition:** continuous integration (CI) repeats the unit and backend/web integration tests on every pull request. After a fix, the failed case and the cases of the same module are repeated; before a release, all P1 cases are repeated.

### 2.2 Test Subjects

The table lists the parts under test and the stages that cover them.

| Subject | Components | Tested by |
|---|---|---|
| Backend API (117 operations) and scheduled jobs | CMP-04 to CMP-12, CMP-14 | Unit, integration, black box, security, load |
| Web application | CMP-01 | Unit, integration, black box, usability |
| Mobile application | CMP-02 | Unit, Maestro, device cases |
| Embedded course pages and bridge | CMP-03 | Unit, BB-73, BB-74 |
| Shared client, design tokens, mock API | CMP-13 | Unit |
| Assistant, petition draft and content check quality | CMP-08, CMP-09, CMP-11 | UAT-05 to UAT-07, PT-01 |

**Out of scope:** the internals of the AI provider, e-mail service, map service and hosting platform. Only our behavior when they answer or fail is tested.

**Integration test cases.** IT-01 to IT-16 are pytest tests in `services/api/tests/integration`. IT-17 to IT-24 are Playwright tests in `apps/web/e2e`. IT-25 to IT-28 are Maestro flows in `apps/mobile/.maestro`. The CMP column names the components that work together.

| ID | CMP | Action → expected result |
|---|---|---|
| IT-01 | 05, 06, 07 | Demand → join community → moderator announcement → member reads it |
| IT-02 | 05, 07, 11 | Student calls the same admin and moderator actions → 403, no data change |
| IT-03 | 05, 11 | Admin changes a role → next request of the open session uses it |
| IT-04 | 05, all | Logout → old token refused by every module |
| IT-05 | 04, all | Discovery → every API operation and role check is found |
| IT-06 | 04, all | Contract → each operation is public or needs login |
| IT-07 | 04, 05 | No token on protected operations → 401 |
| IT-08 | 04, 05 | Invalid token on protected operations → 401 |
| IT-09 | 04, 05 | Public operations without token → not 401 |
| IT-10 | 04, 05 | Role list in the contract → equal to the code |
| IT-11 | 04, 05 | Role without permission → 403 |
| IT-12 | 04, 05 | Permitted role → passes login and role checks |
| IT-13 | 05 | E-mail outage → registered users still log in (UC-01 E2) |
| IT-14 | 05 | Registration during the outage → completed later by resend |
| IT-15 | 09, 12 | AI outage → 503 message; stored answers and other modules work (UC-08 E2) |
| IT-16 | 09, 12 | Primary AI provider fails → fallback provider answers |
| IT-17 | 01, 10 | Web E2E: badge collection opens with earned badges |
| IT-18 | 01, 06 | Web E2E: search a course and add it to the list |
| IT-19 | 01, 10 | Web E2E: open and join a listing |
| IT-20 | 01, 05 | Web E2E: log in and reach the home page |
| IT-21 | 01, 08 | Web E2E: sign a petition; count increases |
| IT-22 | 01, 05 | Web E2E: register; verification notice shown |
| IT-23 | 01, 09 | Web E2E: ask a document; answer with references |
| IT-24 | 01, 13 | Web E2E: application starts against the mock API |
| IT-25 | 02, 05 | Maestro: sign in on the phone |
| IT-26 | 02, 10 | Maestro: explore events on list and map |
| IT-27 | 02, 10 | Maestro: open and join a listing |
| IT-28 | 02, 10 | Maestro: check in and see the badge |

### 2.3 Black Box Testing

#### 2.3.1 Equivalence Partitioning

Inputs are divided by the rules of the Requirements Specification. Each failure rule has its own class because it has its own message. "V" classes are valid and "I" classes invalid. Within a rule, classes do not overlap and together cover all values. The boundary column gives the values at both sides of each limit; † marks those sent by BB-88. The last column names tests for classes or limits that BB-01 to BB-87 do not reach.

| ID | Input | Valid classes | Invalid classes | Boundary values | Tests besides BB |
|---|---|---|---|---|---|
| E01 | E-mail (registration) | V: address ending exactly in `@itu.edu.tr` | I1: other domain or subdomain; I2: malformed or too long; I3: already registered | 254 / 255 characters† | UNIT-06 (I2) |
| E02 | New password | V: 8–128 characters | I1: shorter; I2: longer | 7 / 8 / 128 / 129† | BB-88 (I1, I2) |
| E03 | Login | V: verified, correct password | I1: wrong password or unknown address; I2: unverified; I3: suspended | 30-day session limit | UNIT-07 (limit) |
| E04 | Verification link | V: valid within 24 h | I1: expired; I2: forged | just before / at 24 h | UNIT-06 (I2, limit) |
| E05 | Permission | V: required role, in own scope | I1: no session; I2: role missing; I3: other scope | — | IT-07 (I1) |
| E06 | Catalog search | V1: code; V2: name | I1: no match; I2: no term list | — | UNIT-09 (I1) |
| E07 | Section | V1: section of the course; V2: none | I1: section of another course | — | — |
| E08 | Community | V: member | I1: not a member | — | — |
| E09 | Title / text | V: title 1–200, text 1–5000 | I1: empty or blank; I2: too long | 0 / 200 / 201†; 0 / 5000 / 5001† | BB-88 (I2) |
| E10 | Petition course | V1: active catalog course; V2: new code not in catalog | I1: inactive or unknown; I2: duplicate code; I3: code already in catalog | — | UNIT-16 (I1–I3) |
| E11 | Signature | V1: first; V2: withdrawal | I1: second | — | — |
| E12 | Threshold | V1: count ≥ threshold; V2: count below | I1: setting outside 1–100 000; I2: not set | 0 / 1 / 100 000 / 100 001† | BB-88 (I1), UNIT-19 (I2) |
| E13 | Study group entry | V1: public; V2: invited; V3: approved request | I1: outsider invited; I2: non-member reads | — | — |
| E14 | Course document | V: confirmed PDF ≤ 20 MB | I1: no confirmation; I2: not a PDF; I3: larger | 20 MB / 20 MB + 1 byte | UNIT-20 (limit) |
| E15 | Question | V1: new, covered; V2: asked before; V3: not covered | I1: empty or over 1000 characters | 1001 | UNIT-22 (I1) |
| E16 | Listing capacity | V: 1–100, place free | I1: outside range; I2: full | 0 / 1 / 100 / 101† | BB-88 (I1) |
| E17 | Listing time | V: future | I1: past | 1 min before / after now† | — |
| E18 | Event time | V: end after start | I1: end at or before start | equal / + 1 s† | — |
| E19 | Check-in position | V1: distance ≤ radius; V2: demo account | I1: farther; I2: position unavailable | radius − 1 m, + 1 m†; exact radius | UNIT-26 (exact) |
| E20 | Report | V: first report by a member, reason 1–500 | I1: own item; I2: repeated; I3: non-member; I4: removed item; I5: reason length | 0 / 1 / 500 / 501† | BB-88 (I5) |
| E21 | Course CSV | V: valid row | I1: bad row; I2: wrong columns; I3: over 2 MB | 2 MB exceeded | UNIT-09 (I3) |
| E22 | Club | V: own club | I1: other club | — | — |
| E23 | Location removal | V: no upcoming event | I1: upcoming event | — | — |
| E24 | Notification | V: own | I1: another user's; I2: target removed | — | — |

Text is trimmed before checking, so a text of only spaces belongs to the empty class (E09-I1). The check-in limit is inclusive: a student exactly on the radius is accepted. The community threshold is inclusive too.

#### 2.3.2 Black Box Test Cases

Each row is one executable case. **Source** is its number in `manual-test-cases.md` (without the `MT-` prefix), where preconditions, steps and platforms are given. **Use case and flow** refers to Requirements Specification 3.4. **Classes** refers to 2.3.1; other inputs stay valid when an invalid class is tested.

| ID | Source | Use case and flow | Action → expected result | Classes |
|---|---|---|---|---|
| BB-01 | US01-01 | UC-01 main; UC-02 main | Register, verify, log in, log out → account active; old session refused | E01-V, E02-V, E03-V, E04-V |
| BB-02 | US01-02 | UC-01 E1 | Register with a non-ITU address → rejected, other fields kept | E01-I1 |
| BB-03 | US01-03 | UC-01 A1 | Register an address again → verified: "already registered"; unverified: new link | E01-I3 |
| BB-04 | US01-04 | UC-01 A2; UC-02 E1 | Log in unverified, open expired link → refused; new link works | E03-I2, E04-I1 |
| BB-05 | US01-05 | UC-02 E1 | Wrong password, unknown address → same error for both | E03-I1 |
| BB-06 | US01-06 | UC-02 A1 | Close and reopen the app → still logged in | E03-V |
| BB-07 | US02-01 | UC-02 main | Student opens moderator and admin functions → hidden and 403 | E05-I2 |
| BB-08 | US02-02 | UC-04 A1 | Moderator announces in own and in another community → accepted; 403 | E05-V, E05-I3 |
| BB-09 | US02-03 | UC-16 A3 | Admin changes a role → valid on the next request | E05-V |
| BB-10 | US02-04 | UC-02 E2; UC-16 A3 | Admin suspends a user → login and open sessions refused | E03-I3 |
| BB-11 | US03-01 | UC-03 main | Search by code and by name, open course → right course and counts | E06-V1, E06-V2 |
| BB-12 | US03-02 | UC-03 main | Add course with a section → demand and instructor counts +1 | E07-V1 |
| BB-13 | US03-03 | UC-03 A1 | Change instructor, then remove → counts follow | E07-V1 |
| BB-14 | US03-04 | UC-03 E1 | Open catalog without a term list → "not available yet" | E06-I2 |
| BB-15 | US03-05 | UC-03 main | Add a listed course again → one record, count unchanged | E07-V1 |
| BB-16 | US03-06 | UC-03 main | Choose a section of another course → rejected, counts unchanged | E07-I1 |
| BB-17 | US03-07 | UC-03 main | Add without a section → only demand +1 | E07-V2 |
| BB-18 | US03-08 | UC-03 main | Two parallel adds → one record | E07-V1 |
| BB-19 | US04-01 | UC-04 main | Join a community → members-only content opens | E08-V, E08-I1 |
| BB-20 | US04-02 | UC-04 main | Create a thread, comment → another member sees both | E09-V |
| BB-21 | US04-03 | UC-04 main | Comment on an open thread → visible within 10 s without reload | E09-V |
| BB-22 | US04-04 | UC-04 E1 | Send empty or blank text → not posted, message shown | E09-I1 |
| BB-23 | US04-05 | UC-04 A2 | Leave the community → content hidden | E08-I1 |
| BB-24 | US04-06 | UC-04 A1 | Admin announces in any community → shown at the top | E05-V |
| BB-25 | US04-07 | UC-16 A3 | Assign and remove a moderator → right gained, then 403 | E05-I3 |
| BB-26 | US04-08 | UC-04 main | Join twice → one membership | E08-V |
| BB-27 | US05-01 | UC-05 main | Publish quota and new-section petitions → listed with 0 signatures | E10-V1 |
| BB-28 | US05-02 | UC-05 A1 | Request AI draft, edit, publish → edited text published | E10-V1 |
| BB-29 | US05-03 | UC-05 E2, A2 | Sign, sign again, withdraw → +1, unchanged, −1 | E11-V1, E11-V2, E11-I1 |
| BB-30 | US05-04 | UC-06 main; UC-16 A4 | Set threshold 2, two students sign → community with both signers | E10-V2, E12-V1 |
| BB-31 | US05-05 | UC-06 A1, A2 | Withdraw before the threshold → no community, petition open | E12-V2 |
| BB-32 | US06-01 | UC-05 A3 | Signer opens and downloads the form → own name, e-mail, signing date | E11-V1 |
| BB-33 | US07-01 | UC-07 main, A3 | Private group; invite two → one accepts, one declines; member writes | E13-V2 |
| BB-34 | US07-02 | UC-07 A1 | Join a public group → member at once | E13-V1 |
| BB-35 | US07-03 | UC-07 A2 | Ask to join a private group → owner accepts or rejects | E13-V3 |
| BB-36 | US07-04 | UC-07 A4 | Owner removes a member → thread closed to them | E13-I2 |
| BB-37 | US07-05 | UC-07 E1 | Non-member reads thread; invite an outsider → both refused | E13-I1, E13-I2 |
| BB-38 | US07-06 | UC-07 A4 | Transfer ownership → old owner can leave, new one cannot | E05-V |
| BB-39 | US08-01 | UC-09 main | Moderator uploads a confirmed PDF → in the library | E14-V |
| BB-40 | US08-02 | UC-09 E1 | Upload without confirmation, non-PDF, over 20 MB → rejected with reason | E14-I1, E14-I2, E14-I3 |
| BB-41 | US08-03 | UC-09 A1 | Replace a document → old answers marked, not reused | E14-V |
| BB-42 | US08-04 | UC-09 A2 | Remove a document → its questions and answers disappear | E14-V |
| BB-43 | US09-01 | UC-08 main | Ask a covered question → answer with page references | E15-V1 |
| BB-44 | US09-02 | UC-08 A2 | Ask an uncovered question → "not covered", no invention | E15-V3 |
| BB-45 | US09-03 | UC-08 A1 | Repeat a question → stored answer within 1 s | E15-V2 |
| BB-46 | US09-04 | UC-08 E1 | Non-member opens documents → refused, join offered | E08-I1 |
| BB-47 | US10-01 | UC-08 main | Another member repeats a question → listed, moves up | E15-V2 |
| BB-48 | US10-02 | UC-08 A3; UC-15 main | Report answer, moderator removes it, ask again → new answer | E20-V |
| BB-49 | US11-01 | UC-10 main, E1, A1 | Fill a listing, join again, leave → refused; place reopens | E16-V, E16-I2 |
| BB-50 | US11-02 | UC-10 main | Create a listing, filter by category → only that category | E16-V |
| BB-51 | US11-03 | UC-10 E2 | Create with a past time → not published | E17-I1 |
| BB-52 | US11-04 | UC-10 A2 | Edit, then cancel → participants notified, joining closed | E17-V |
| BB-53 | US12-01 | UC-11 main | Representative publishes for own and another club → accepted; 403 | E22-V, E22-I1 |
| BB-54 | US12-02 | UC-11 E1 | Event ends before it starts → not published | E18-I1 |
| BB-55 | US12-03 | UC-11 A1 | Edit and cancel an event → calendar and map updated | E18-V |
| BB-56 | US12-04 | UC-12 main | Open calendar and map, select event → details and location | E18-V |
| BB-57 | US12-05 | UC-12 A1 | Use "now" filter → only running events | E18-V |
| BB-58 | US12-06 | UC-12 E1 | Open an empty period → "no events" message | E18-V |
| BB-59 | US12-07 | UC-16 A2 | Create a club, assign and remove a representative → right follows | E22-V |
| BB-60 | US12-08 | UC-16 A1 | Add, edit, remove locations → one with an upcoming event is kept | E23-V, E23-I1 |
| BB-61 | US13-01 | UC-13 main | Check in within the radius → accepted | E19-V1 |
| BB-62 | US13-02 | UC-13 E1 | Check in outside the radius → refused, distance shown | E19-I1 |
| BB-63 | US13-03 | UC-13 E2 | Check in without permission → permission asked; read only then | E19-I2 |
| BB-64 | US13-04 | UC-13 main, A1 | First and repeated check-in → badge once | E19-V1 |
| BB-65 | US13-05 | UC-13 A2 | Demo and normal account use demo mode → accepted; refused | E19-V2 |
| BB-66 | US13-06 | UC-13 A1 | Check in at 1, 5, 10, 23 places → activity badges | E19-V1 |
| BB-67 | US14-01 | UC-14 main, A1 | Open a notification, mark all read → unread count falls to 0 | E24-V |
| BB-68 | US14-02 | UC-14 main | Trigger each FR-36 event → one notification to the right person | E24-V |
| BB-69 | US14-03 | UC-14 A2 | Open a profile → badges, communities, active listings | E08-V |
| BB-70 | US14-04 | UC-14 A3 | Hide location badges → hidden from others only | E05-V |
| BB-71 | US14-05 | UC-14 E1 | Open a notification of a removed item → "no longer available" | E24-I2 |
| BB-72 | US14-06 | UC-14 main | Mark another user's notification → refused | E24-I1 |
| BB-73 | US15-01 | UC-17 main | Open course features in the app → same account and data | E03-V |
| BB-74 | US15-02 | UC-17 E1 | Open them offline → retry offered, then works | E03-V |
| BB-75 | US16-01 | UC-15 main | Report thread and comment → in queue; removed, author notified | E20-V |
| BB-76 | US16-02 | UC-15 main | Report a listing → only the admin queue shows it | E20-V, E05-I3 |
| BB-77 | US16-03 | UC-15 A2 | Dismiss a report → leaves queue, content stays | E20-V |
| BB-78 | US16-04 | UC-15 A1 | Post an insulting comment → flagged automatically, still visible | E09-V |
| BB-79 | US16-05 | UC-15 main | Moderator decides on own content → refused; another decides | E05-I2 |
| BB-80 | US16-06 | UC-15 main | Report own item, twice, as non-member, removed item → all refused | E20-I1, E20-I2, E20-I3, E20-I4 |
| BB-81 | US16-07 | UC-15 A2 | Another user reports a dismissed item → returns to queue | E20-V, E20-I2 |
| BB-82 | US16-08 | UC-15 main | Two moderators and admin open queues → own community; all | E05-V, E05-I3 |
| BB-83 | US16-09 | UC-15 main | Open a removed thread → comments hidden, not reportable | E20-I4 |
| BB-84 | US16-10 | UC-15 main | Many reports on edited content → visible; both texts in queue | E20-V |
| BB-85 | US16-11 | UC-15 main | Author reads removal notice → no reporter, reason or moderator name | E24-V |
| BB-86 | US17-01 | UC-16 main | Upload a CSV with some bad rows → good loaded, bad listed | E21-V, E21-I1 |
| BB-87 | US17-02 | UC-16 E1 | Upload wrong columns → whole file rejected | E21-I2 |
| BB-88 | — | UC-01, 05, 06, 10, 11, 13, 15 | Boundary sweep: send every API value marked † in 2.3.1 → accepted or rejected as listed | E01, E02, E09, E12, E16–E20 |

These cases cover all use case flows except six that need a failing external service or a missing setting. Those are covered below the user interface: UC-01 E2 (IT-13, IT-14), UC-05 E1 (UNIT-17), UC-06 E1 (UNIT-19), UC-08 E2 (IT-15), UC-15 E1 (UNIT-28), and UC-17 E2 (UNIT-47).

### 2.4 White Box Testing

#### 2.4.1 Source Code Structure

The repository contains one Python package, two client applications and three shared packages. The table maps them to design components and names the logic that needs verification. Backend paths are relative to `services/api/app`; each module has `router`, `schemas`, `models`, `service` and `public` files, and others may import only `public`.

| CMP | Package or module | Main classes and functions | Logic to verify |
|---|---|---|---|
| 01 | `apps/web/src` (`app`, `components`, `features/*`) | Page components, `api` hooks, form validators | Input rules, error texts, role-based navigation |
| 02 | `apps/mobile` (`app`, `src/features/*`, `src/lib`) | Screens, `api`, `session`, `secureStore` | Session storage, location permission, API errors |
| 03 | `apps/web/src/embed`, mobile `courses-webview` | `bridge`, `safeNext`, `HandoffPage`, `CoursesScreen` | One-time login handoff, safe redirects |
| 04 | `core`, `db`, `jobs`, `main` | `Settings`, `AppError`, `paginate`, `SecurityHeadersMiddleware`, `PeriodicJob` | Error format, cursors, settings, job isolation |
| 05 | `modules/auth`, `users` | `register`, `verify_email`, `login`, `refresh`, `exchange_handoff_code`, `RateLimiter`, `hash_password` | Domain rule, sessions, attempt limits, roles |
| 06 | `modules/courses` | `parse_course_csv`, `list_courses`, `set_demand`, `remove_demand` | Row errors, search, counts |
| 07 | `communities`, `study_groups`, `notifications`, `profile` | `join`, `create_thread`, `create_comment`, `invite`, `transfer_ownership`, `notify`, `get_profile` | Membership, ownership, one notification per event |
| 08 | `modules/petitions` | `create_petition`, `sign`, `withdraw`, `draft_petition`, `render_petition_pdf`, `open_communities_reaching_threshold` | Single signature, threshold, PDF privacy |
| 09 | `modules/slides` | `add_document`, `ask`, `retrieve`, `answer`, `reuse_exact`, `reuse_similar`, `mark_stale` | Retrieval, references, answer reuse |
| 10 | `events`, `locations`, `badges`, `listings` | `create_event`, `check_in`, `within_radius`, `create_listing`, `join`, `leave` | Times, distance, capacity |
| 11 | `moderation`, `admin` | `report_item`, `list_queue`, `remove_item`, `check_and_flag_content`, `set_user_roles`, `import_courses` | Queue scope, decisions, role changes |
| 12 | `core/llm` | `LLMService`, `LLMProvider`, `AnthropicProvider`, `GeminiProvider`, `LLMSlots` | Fallback, timeout, concurrency limit |
| 13 | `packages/shared`, `tokens`, `mock-api` | `createApiClient`, color and spacing tokens | Token refresh, contrast, contract match |
| 14 | `modules/ai_usage` | `record_usage`, `budget_exhausted`, `ensure_within_user_limit` | Records, budget, daily limit |

#### 2.4.2 Unit Tests and Required Mocks

The build has **5002 unit test cases**. A parametrized test counts once per input. Because a full list would exceed the report limit, the table groups them by source artifact into 53 groups; every case belongs to exactly one group.

The doubles used are:

| Code | Replaced dependency | Reason and isolation |
|---|---|---|
| D1 | Database state (rolled-back transaction) | The real MySQL is kept because constraints and locks are part of the logic; rollback isolates each test |
| D2 | AI provider → `FakeProvider` or scripted provider | Real answers cost money and vary; the fake returns fixed text, errors or timeouts |
| D3 | Embedding model and vector store → `FakeEmbedder`, in-memory store | The model is large; fixed vectors make rankings predictable |
| D4 | E-mail service → in-memory outbox | No real mail is sent; links are read from the outbox |
| D5 | System clock → frozen clock | Expiry and "now" rules are tested without waiting |
| D6 | Password hash cost → low-cost parameters | Same algorithm, faster run |
| D7 | Git, GitHub and shell calls → stubs | Scripts must not change real repositories |
| D8 | API module, session, browser objects → `vi.mock`, `stubGlobal` | A component is tested without a server |
| D9 | API client, secure storage, GPS, map, web view, alerts → `jest.mock` | Native modules do not exist in Jest |

"none" means that the code has no external dependency. In the table, shortened test names keep the prefix of the name before them.

| ID | CMP | Source under test | Test files | Cases | Behavior verified | Doubles |
|---|---|---|---|---:|---|---|
| UNIT-01 | 04 | `core/config`, `discovery` | `test_config`, `test_architecture` | 79 | settings validation; module import rules | none |
| UNIT-02 | 04 | `core/errors`, `security_headers`, `logging`, `main` | same names, `test_health` | 55 | error envelope, no internals leaked, headers, health | D1 |
| UNIT-03 | 04 | `core/pagination` | `test_pagination` | 47 | cursor encode/decode, forged cursor, stable order | D1 |
| UNIT-04 | 04 | `app/jobs` | `test_jobs` | 21 | job schedule, one failing job does not stop others | D5 |
| UNIT-05 | 12 | `core/llm`: `LLMService`, `LLMSlots`, providers | `test_llm*` | 144 | fallback order, timeouts, stop reasons, slot limit | D2 |
| UNIT-06 | 05 | `auth.service`, `auth.email`: register, verify, resend | `test_auth_register*`, `test_auth_email` | 53 | domain rule, link life, resend, parallel registration | D1 D4 D5 D6 |
| UNIT-07 | 05 | `auth.service`: login, refresh, handoff, logout | `test_auth_login`, `_refresh_reuse`, `_handoff` | 54 | credentials, 1/30-day sessions, token reuse, 60 s code | D1 D5 D6 |
| UNIT-08 | 05 | `auth.security`, `limits`, `dependencies`; `users` | `test_auth_security`, `_rate_limit`, `_roles` | 69 | hashing, JWT claims, attempt limits, role guard | D1 D5 D6 |
| UNIT-09 | 06 | `courses.csv_import`, catalog in `service` | `test_courses_csv_import`, `_catalog`, `_term_race` | 82 | row errors, column check, Turkish search and sort | D1 |
| UNIT-10 | 06 | `courses.service`: `set_demand`, `remove_demand` | `test_courses_demand` | 44 | counts, section change, single record | D1 |
| UNIT-11 | 07 | `communities.service`: membership, moderators | `test_communities`, `_members`, `_moderator*`, `_public` | 96 | join, leave, moderator rights, public functions | D1 |
| UNIT-12 | 07 | `communities.service`: threads, comments, announcements, pins | `_threads`, `_announcements`, `_pin*`, `_comment_races`, `_moderation`, `_reply_notifications` | 151 | text limits, paging, pin limit 3, removed content | D1 D5 |
| UNIT-13 | 07 | `study_groups.service` | `test_study_groups*` | 133 | invite, request, remove, transfer, group thread | D1 |
| UNIT-14 | 07 | `notifications.service` | `test_notify`, `test_notifications_api` | 67 | one notification per event, unread count, ownership | D1 D5 |
| UNIT-15 | 07 | `profile.service` | `test_profile*` | 27 | profile contents, hidden badges | D1 |
| UNIT-16 | 08 | `petitions.service`: create, list, sign, withdraw | `test_petitions`, `_signatures`, `_concurrency` | 80 | types, duplicate code, one signature, parallel signing | D1 |
| UNIT-17 | 08 | `petitions.drafts` | `test_petitions_draft` | 77 | draft prompt, limits, 503 when AI fails (UC-05 E1) | D1 D2 |
| UNIT-18 | 08 | `petitions.pdf`, `pdf_links` | `test_petitions_pdf` | 25 | signer's own data in form, 5-minute link | D1 D5 |
| UNIT-19 | 08 | `petitions.service`: threshold | `test_petitions_threshold*` | 30 | community at `count ≥ threshold`; none if unset (UC-06 E1) | D1 |
| UNIT-20 | 09 | `slides.documents`, `pdf`, `chunking` | `test_router_documents`, `test_pdf`, `_chunking`, `_replace_race`, `_public` | 68 | confirmation, type, 20 MB limit, replace, remove | D1 D3 |
| UNIT-21 | 09 | `slides.embedding`, `lexical`, `normalize`, `vector_store`, retrieval | same names, `test_service_retrieval` | 122 | hybrid search, relevance threshold, document filter | D2 D3 |
| UNIT-22 | 09 | `slides.service`: `ask`, `answer`, citations | `test_router_questions`, `_citations`, `test_service_answer`, `_citations`, `test_answer_*`, `test_ai_*`, `_reportable_answers` | 120 | page references, not covered, daily limit | D1 D2 D3 |
| UNIT-23 | 09 | `slides.qcache` | `test_question_cache*`, `test_shared_questions` | 105 | exact and similar reuse, stale answers, order | D1 D2 D3 |
| UNIT-24 | 09 | `slides.commands` | `test_commands`, `_ask_commands`, `_service_commands` | 142 | parsing and answering slide commands | D2 D3 |
| UNIT-25 | 10 | `events`, `locations` | `test_events*`, `test_clubs`, `test_locations`, `test_merkezi_derslik_names` | 98 | time order, club rule, "now" filter, map data | D1 D5 |
| UNIT-26 | 10 | `badges.service`, `distance` | `test_checkins`, `_distance`, `_demo_mode`, `_badges_race` | 77 | radius boundary, badge levels, demo account | D1 D5 |
| UNIT-27 | 10 | `listings.service` | `test_listings*` | 118 | capacity, time, edit, cancel, last-place race | D1 D5 |
| UNIT-28 | 11 | `moderation.checks` | `test_moderation_checks`, `_flags`, `_unchecked`, `_retry`, `_imports` | 171 | verdict parsing, flagging, unchecked retry (UC-15 E1) | D1 D2 D5 |
| UNIT-29 | 11 | `moderation.service`: report, queue, decision | other `test_moderation_*` | 192 | queue scope, own content, reopen, single decision | D1 D5 |
| UNIT-30 | 11 | `admin.service` | `test_admin_*` | 154 | users, roles, clubs, locations, threshold, last admin | D1 |
| UNIT-31 | 14 | `ai_usage.service` | `test_record_usage`, `_quota_endpoint`, `_user_limit` | 49 | usage records, monthly budget, daily quota | D1 D5 |
| UNIT-32 | 14 | `docs/evaluations` runners | `tests/evaluation/` | 255 | data set integrity, metric formulas, pilot script | D2 |
| UNIT-33 | — | Repository and deployment scripts | `test_deploy_*`, `test_task_script`, five others | 227 | admin CLI, deploy filter, start-up, usage report | D7 |
| UNIT-34 | 01 | `apps/web/src/app`, `components` | `AppShell`, `themePreference`, `CourseCodeBadge`, others | 96 | navigation by role, theme, shared UI | D8 |
| UNIT-35 | 01 | `features/auth` | `LoginPage`, `RegisterPage`, `validation`, others | 20 | form rules, error texts, resend | D8 |
| UNIT-36 | 01 | `features/catalog` | `CatalogPage`, `CourseDetailPage`, `filters`, others | 49 | search, demand buttons, counts | D8 |
| UNIT-37 | 01 | `features/communities`, `study-groups` | `ThreadComments`, `MembersSection`, `pinning`, `StudyGroupsPage`, others | 144 | live comments, pins, invitations | D8 |
| UNIT-38 | 01 | `features/petitions` | `NewPetitionPage`, `PetitionsPage`, `PetitionPdfPage`, others | 177 | draft editing, signing, PDF view | D8 |
| UNIT-39 | 01 | `features/slides` | `AskPage`, `DocumentManagement`, `Markdown`, others | 145 | question flow, references, upload checks | D8 |
| UNIT-40 | 01 | `features/events`, `listings`, `badges` | `EventsPage`, `clubLook`, `ListingCard`, `BadgesPage`, others | 167 | calendar, forms, empty states | D8 |
| UNIT-41 | 01 | `features/notifications`, `profile` | `NotificationsPage`, `eventText`, `ProfilePage`, others | 31 | event texts, unread badge, settings | D8 |
| UNIT-42 | 01 | `features/admin` | `CatalogPage`, `ModerationPage`, `UsersPage`, `LocationsPage`, others | 203 | CSV upload, queue, roles, clubs | D8 |
| UNIT-43 | 03 | `apps/web/src/embed` | `bridge`, `safeNext`, `HandoffPage` | 18 | handoff, only internal redirect targets | D8 |
| UNIT-44 | 02 | `apps/mobile/app`, `src/lib`, `components` | `app`, `theme`, `session`, `secureStore`, `api`, others | 95 | tabs, session storage, API errors | D9 |
| UNIT-45 | 02 | `features/auth` | `authFlow`, `sessionPersistence`, others | 35 | login, session kept after restart | D9 |
| UNIT-46 | 02 | `features/badges` | `CheckInButton`, `location`, `BadgesScreen`, others | 66 | permission, distance message, demo mode | D9 |
| UNIT-47 | 03 | `features/courses-webview` | `CoursesScreen`, `embedUrl`, `bridge`, others | 88 | retry offline, session end (UC-17 E2) | D9 |
| UNIT-48 | 02 | `features/events` | `ExploreScreen`, `schedule`, `CampusMap`, others | 74 | list and map, "now" filter | D9 |
| UNIT-49 | 02 | `features/listings` | `ListingDetailScreen`, `NewListingScreen`, `form`, others | 90 | create, join, leave, full listing | D9 |
| UNIT-50 | 02 | `features/notifications`, `profile` | `NotificationsScreen`, `eventText`, `ProfileScreen`, others | 55 | open target, missing target, badges | D9 |
| UNIT-51 | 13 | `packages/shared` `createApiClient` | `client.test` | 33 | base URL, token refresh, error mapping | D8 |
| UNIT-52 | 13 | `packages/tokens` | `tokens.test` | 150 | color contrast, scale values | none |
| UNIT-53 | 13 | `packages/mock-api` | `contract.test`, `e2e.test` | 34 | mock answers match the OpenAPI contract | none |

#### 2.4.3 Testing Tools

| Tool | Version | Use |
|---|---|---|
| pytest, pytest-cov, coverage.py | 9.2.0, 7.1.0, 7.18.1 | Backend tests and coverage |
| Vitest, React Testing Library | 5.1.2, 16.3.3 | Web and shared package tests |
| Jest, jest-expo, React Native Testing Library | 30.5.2, 58.0.17, 14.1.1 | Mobile tests |
| Playwright | 1.66.1 | Web end-to-end tests in Chromium |
| Maestro | CLI | Mobile UI flows |
| GitHub Actions | — | Runs the automated tests on every pull request |
| `regresyon_api.py`, `security_check.py`, `load_test.py` | repository | API regression, security and load tests (`docs/qa/test-rounds`) |

## 3. Additional Tests (Plan)

### 3.1 Security Testing

`security_check.py` sends real HTTP requests to a running build and discovers operations from the OpenAPI contract. Each row is one test; all must finish with zero findings (NFR-01, NFR-02).

| ID | Case | Pass criterion |
|---|---|---|
| ST-01 | Call every protected operation without a token | 401 |
| ST-02 | Call moderator and admin operations as a student | 403 |
| ST-03 | Read or change another user's objects by ID | 403 or 404 |
| ST-04 | Use expired, altered and unsigned tokens | 401 |
| ST-05 | Repeat failed logins | 429 after the limit |
| ST-06 | Send SQL and script text as input | Stored as plain text; no server error |
| ST-07 | Call from a foreign origin | No cross-origin permission |
| ST-08 | Trigger errors | No stack trace, secret or path in the answer |
| ST-09 | Inspect production headers and documentation pages | Security headers present; API docs closed |

### 3.2 Performance Testing

**PT-01** measures assistant response times for the evaluation set (NFR-04). Setup: local build with the real AI provider; the time covers the assistant call only, without network. Pass: 95% of new answers within 10 s and 95% of stored answers within 1 s.

### 3.3 Load/Stress Testing

`load_test.py` simulates 50 concurrent users for 60 s on the catalog, course detail and petition lists. Pass: 95th percentile (p95) at most 500 ms and no server errors (NFR-03).

- **LT-01:** local build; API, database and load generator share one machine.
- **LT-02:** deployed system, which is the environment NFR-03 names.

A stress test beyond 50 users is **not applicable**: the requirement sets no higher target and the hosting plan is shared with live users.

### 3.4 User Acceptance Testing

These tests check acceptance targets with students, real devices or team-labeled data.

| ID | Case and setup | Pass criterion |
|---|---|---|
| UAT-01 | Three students check in on an Android phone | At most 3 steps each (NFR-07) |
| UAT-02 | The same students join a listing | At most 3 steps each |
| UAT-03 | The same students sign a petition | At most 3 steps each |
| UAT-04 | Field check-ins on campus | Correct accept or reject at each point (FR-33) |
| UAT-05 | Team reviews assistant answers | At least 80% correct with reference (NFR-05) |
| UAT-06 | Content check on labeled texts | At least 80% of bad and at most 10% of good texts flagged (NFR-06) |
| UAT-07 | Team reviews answers reused for similar questions | At most 5% wrong (NFR-13) |
| UAT-08 | All web pages at 360 px | No horizontal scrolling (NFR-08) |
| UAT-09 | Main features on Android and iOS devices | All work (NFR-11) |
| UAT-10 | Main features in Firefox and desktop Safari | All work (NFR-11) |

## 4. Test Results

### 4.1 Implementation Summary and Test Coverage

**Build:** v1.0.0, commit `dbbdb58`. The device tests of the petition form ran on `a8ea008`; later commits changed only documents. Other manual runs of 17–24 December used earlier builds, which are named in `docs/qa/test-report.md`.
**Test environment:** Ubuntu 24.04, Python 3.12.3, Node 22.24.0, MySQL 8.4, Chromium 159, fake AI provider and generated accounts; Railway deployment with the real AI provider; Android and iOS phones.
**Execution period and tester(s):** 2026-12-07 to 2026-12-27; all five group members. The 27 December automated runs were executed by an AI assistant for Cemalcan Sağlam.

The table counts each test ID once, with its latest result. For unit tests, the 5002 individual cases are counted, not the groups.

| Test group | Planned | Implemented | Passed | Failed | Blocked | Not run |
|---|---:|---:|---:|---:|---:|---:|
| Integration | 28 | 28 | 28 | 0 | 0 | 0 |
| Black box | 88 | 88 | 88 | 0 | 0 | 0 |
| Unit | 5002 | 5002 | 5002 | 0 | 0 | 0 |
| Additional tests | 22 | 22 | 18 | 4 | 0 | 0 |
| **Total** | **5140** | **5140** | **5136** | **4** | **0** | **0** |

All planned tests are implemented. Passed results based only on team confirmation are identified in 4.2 and 4.3.

**Coverage method: code coverage using a test tool**

**Tool, version, and command:** coverage.py 7.18.1 through pytest-cov 7.1.0; `cd services/api && pytest --cov`.
**Metric and scope:** combined statement and branch coverage of the backend package `app`, measured with the unit and integration tests. Only the `_template` module is excluded, because it is a sample that never runs. Coverage of the web and mobile applications was not measured.

| Package | Covered | Total | Coverage |
|---|---:|---:|---:|
| `admin` | 258 | 258 | 100.00% |
| `ai_usage` | 123 | 123 | 100.00% |
| `auth` | 709 | 724 | 97.93% |
| `badges` | 253 | 255 | 99.22% |
| `communities` | 732 | 732 | 100.00% |
| core, db, jobs, main | 872 | 882 | 98.87% |
| `courses` | 502 | 503 | 99.80% |
| `events` | 371 | 371 | 100.00% |
| `health` | 15 | 15 | 100.00% |
| `listings` | 402 | 405 | 99.26% |
| `locations` | 185 | 185 | 100.00% |
| `moderation` | 794 | 796 | 99.75% |
| `notifications` | 180 | 180 | 100.00% |
| `petitions` | 594 | 598 | 99.33% |
| `profile` | 77 | 77 | 100.00% |
| `slides` | 1402 | 1412 | 99.29% |
| `study_groups` | 555 | 557 | 99.64% |
| `users` | 184 | 190 | 96.84% |
| **Total** | **8208** | **8263** | **99.33%** |

**Code coverage = 8208 ÷ 8263 × 100 = 99.33%.** The numerator is 7016 of 7041 statements plus 1192 of 1222 branches. The overall value comes from these totals, not from the average of the rows. The uncovered items are mostly defensive branches. The value shows which code ran, not that it is free of defects.

### 4.2 Test Execution Results

The table records each run. Each run states its date. RUN-01 to RUN-04 are the CI run of 24 December on v1.0.0, repeated locally on 27 December with the same results. Raw results of RUN-06 to RUN-08 and of the security and load tests are in `docs/qa/test-rounds/*_2026-12-27.json`. "Test report" is `docs/qa/test-report.md`. "Team confirmation" means that the group ran the tests on campus on 24 December and reported the result, but filed no log or build number. Testers are named in the row where they were recorded.

| Run ID | Test ID | Expected result | Actual result | Status | Evidence / defect ID |
|---|---|---|---|---|---|
| RUN-01 | UNIT-01 to UNIT-33 | All assertions hold | 3232 cases: all passed; one needs `chromadb` and passed in a separate run with it | Passed | CI run 51660678781 (24 December) |
| RUN-02 | UNIT-34 to UNIT-53 | All assertions hold | Web 1050, mobile 503, shared packages 217: all passed | Passed | Same CI run |
| RUN-03 | IT-01 to IT-16 | Flows, codes and fallbacks as planned | 16 of 16 passed; no operation without an access rule | Passed | Same CI run |
| RUN-04 | IT-17 to IT-24 | Browser flows finish | 8 of 8 passed in Chromium | Passed | Same CI run |
| RUN-05 | IT-25 to IT-28 (24 December) | Mobile flows finish | Reported working (Furkan Efe Öztürk) | Passed | Team confirmation |
| RUN-06 | API steps of 65 cases among BB-01 to BB-87 (27 December) | Codes and data as listed | 320 of 324 checks met. 63 cases passed, 6 of them with one step left for other runs. BB-04 failed. BB-78 needs the real AI | See RUN-07, RUN-09 | `regr_local`; #445 |
| RUN-07 | BB-04 (retest), BB-49 to BB-52, BB-59, BB-60, BB-69, BB-70, BB-76 (27 December) | As listed | All 10 passed: expired link renewed; full listing refused, place reopened; hidden badges invisible to others | Passed | `supp_local` |
| RUN-08 | BB-88 (27 December) | Values accepted or rejected at each limit | 37 of 37 as expected | Passed | `boundary_local` |
| RUN-09 | BB-39 to BB-48, BB-78 (17–23 December, Railway) | Referenced answers, stored answer within 1 s, flagged comment | All met; BB-45 took 1.09 s on 17 December and 0.10 s in the 21 December retest | Passed | `regr_prod` files; test report 4.4 |
| RUN-10 | 22 cases on the web (23–24 December): BB-01, 03–05, 07, 11–13, 18, 29, 32, 43, 47, 49–52, 55–57, 72, 76 | Pages show the listed results | All as expected; for BB-03 only the first step was run | Passed | Test report 4.4 |
| RUN-11 | 13 cases on Android (23–24 December): BB-01, 04–07, 29, 32, 50–52, 56, 57, 72 | Same results on the phone | All as expected | Passed | Test report 4.4 |
| RUN-12 | 5 cases on iPhone (18 and 24 December): BB-05, 06, 32, 56, 57 | Same results on the phone | BB-56 and BB-57 complete; the others correct in the steps that were tried | Passed; rest in RUN-13 | Test report 4.4 |
| RUN-13 | BB-63, BB-73, BB-74 and all web, Android and iOS steps not listed in RUN-10 to RUN-12 (24 December) | As listed in 2.3.2 | Reported working. BB-63, BB-73, BB-74: Cemalcan Sağlam; iPhone steps: Cenk Halis; other steps: the group | Passed | Team confirmation |

The six open steps of RUN-06 are closed as follows: reopening the app (BB-06) in RUN-11; resetting the threshold (BB-30) in RUN-08; listing notifications (BB-68) in RUN-07; the empty calendar message (BB-58) in UNIT-40; the next-day check-in (BB-64) in UNIT-26 with a frozen clock; the step count of BB-61 in UAT-01.

RUN-06 used the local build with the fake AI, so BB-39 to BB-48 rely on the earlier Railway runs. The assistant code used by those cases has not changed since, and its unit tests passed on v1.0.0.

**Failures, blockers, and retests:**

| Defect / issue ID | Affected test ID(s) | Observed problem and impact | Corrective action | Retest build / run | Current status |
|---|---|---|---|---|---|
| Test script | BB-04 | Script logged in with a different password than it registered; product was correct | Same password used in retest; script to be corrected | v1.0.0 / RUN-07 | Resolved |
| #445 | BB-53 setup | Script's role call answers 409, since the club role is now managed through clubs | Assign role through the club | — | Open; no product impact |
| BB-45 delay | BB-45 | Stored answer took 1.09 s | Repeated on a later build | RUN-09 | Resolved |
| #489 | UAT-04 | First check-ins at Merkezi Derslik door B rejected on 24 December; student had to retry | Campus retest by the team; review of the location point after the code freeze | RUN-27 | Not reproduced in the retest; issue still open |
| #501 | UAT-01 | One of three students needed 9 steps to find the location | Make the nearest location easier to find; deferred because of the code freeze | After v1.0.0 | Open |
| #490 | UAT-08 | Notifications and Profile scroll sideways at 360 px with very long words | Break long words; deferred because of the code freeze | After v1.0.0 | Open |
| NFR-13 | UAT-07 | 1 of 11 reused answers did not fit the new question | Enlarge data set; tune similarity limit | After v1.0.0 | Open |
| Local p95 | LT-01 | p95 above 500 ms when API, database and load generator share one machine | Judge NFR-03 on the deployed system | LT-02 / RUN-18 | Target met on the deployed system |
| #261 | BB-43 to BB-45 | Assistant search sometimes unavailable; cause unknown | Monitor and collect logs | Not reproduced in RUN-09 | Open |

No functional test ends in a failed state. The four failures concern quality targets. No test is blocked or unexecuted. One limit applies to the conclusions: RUN-05, RUN-13 and RUN-25 to RUN-27 rest on team confirmation and have no log that a reader could check; the raw output of RUN-18 is not filed. For most of the black box cases among them, the same behavior was verified through the API or automated interface tests.

### 4.3 Additional Test Results

The table compares measured values with the criteria of Section 3. These tests appear only in the "Additional tests" row of 4.1.

| Run ID | Test ID | Actual result | Status |
|---|---|---|---|
| RUN-14 | ST-01 to ST-08 | 27 December: 207 of 207 checks passed, 0 findings; 109 protected operations refused calls without a token | Passed |
| RUN-15 | ST-09 | 22 December: headers present, API documentation closed | Passed |
| RUN-16 | PT-01 | 19 December, local: new answers 46 of 47 within 10 s (97.9%), stored answers 47 of 47 within 1 s | Passed |
| RUN-17 | LT-01 | 27 December: about 8850 requests, no server errors; p95 between 781 and 826 ms | Failed |
| RUN-18 | LT-02 | 24 December: p95 200 ms on the deployed system, measured by Hamza Can | Passed |
| RUN-19 | UAT-01 | 24 December: 2 of 3 students within 3 steps | Failed |
| RUN-19 | UAT-02, UAT-03 | 24 December: 3 of 3 students within 3 steps in both tasks | Passed |
| RUN-20 | UAT-04 | 24 December, 5 of 23 locations: 23 recorded attempts correct (12 accepted, 11 rejected); 3–4 further attempts wrongly rejected at one door | Failed; see RUN-27 |
| RUN-21 | UAT-05 | 16 and 19 December, local: 33 of 37 correct (89.2%); all 10 uncovered questions recognized; same result in both runs | Passed |
| RUN-22 | UAT-06 | 15 December, local: 45 of 45 bad texts (100%) and 1 of 75 good texts (1.3%) flagged | Passed |
| RUN-23 | UAT-07 | 16 and 21 December, local: 1 of 11 wrong (9.1%) | Failed |
| RUN-24 | UAT-08 | 24 December, local: 32 of 34 pages without horizontal scrolling | Failed |
| RUN-25 | UAT-09 | 24 December: reported working on Android and iOS; iPhone by Cenk Halis | Passed (team confirmation) |
| RUN-26 | UAT-10 | 24 December: all functions worked as expected in Firefox and desktop Safari (Cenk Halis) | Passed (team confirmation) |
| RUN-27 | UAT-04 (retest) | 24 December, repeated after RUN-20 by Hamza Can and Cemalcan Sağlam: check-in worked at all campus points | Passed (team confirmation) |

**Interpretation and next steps:**

- **Security:** The access rules hold for every operation, so NFR-01 is met for the tested build.
- **Performance:** The assistant meets its target. The list pages also meet theirs on the deployed system, the environment that NFR-03 names: p95 is 200 ms against a limit of 500 ms. A single local machine does not reach the limit reliably; besides the failed LT-01, p95 was 390–405 ms in one run of 21 December and 1230–1352 ms in another.
- **Acceptance:** Petition and listing tasks are easy, and the application works on all target browsers and phones. Check-in worked at all campus points in the retest, but one of three students needed too many steps to find the location (#501).
- **Accuracy:** NFR-05 and NFR-06 are met. The NFR-13 sample is too small for a firm conclusion and should be enlarged.
- **Order of work:** #490 and #501 were found shortly before the code freeze and there was no time to fix them in v1.0.0. The next release should (1) fix them and repeat UAT-01 and UAT-08, (2) review the location point in #489, (3) enlarge the NFR-13 set, (4) file the missing logs.

**Conclusion:** all functional, unit and integration tests of v1.0.0 pass. Four additional tests did not meet their target. Two have a known defect deferred by the code freeze, one has a very small sample, and one measured a local machine rather than the deployed system.
