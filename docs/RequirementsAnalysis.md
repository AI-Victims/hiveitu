# Software Engineering — Requirements Analysis

## Cover Page

| Field | Details |
| --- | --- |
| Course | BLG 411E Software Engineering |
| Report name | Requirements Analysis |
| Project title | HiveITU |
| Group name / number | AI Mağdurları |
| Group members | Yusuf Ensar Baştuğ - 150220108, Cemalcan Sağlam - 150220721, Hamza Can - 150220005, Furkan Efe Öztürk - 150230095, Cenk Halis - 150230711 |
| Instructor | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| Submission date | 2026-11-29 |
| Document version | 1.0 |

**Based on:** Requirements Specification v1.1 (release `requirements-spec-v1.1`) and Project Plan v1.2 (release `project-plan-v1.2`), preserving `T-##`, `D-##` and `WBS-#.#` IDs.

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
| --- | --- | --- | --- | --- | --- |
| 1.0 | 2026-11-29 | AI Mağdurları | All (Cover, 1–5) | Added | Initial release: Requirements Specification v1.1 condensed (Sections 1–3); Sections 4–5 added. |

## 1. Introduction

HiveITU is a web and mobile application for ITU students. Students mark wanted courses and see demand, discuss courses in communities, sign petitions, form study groups, and ask course documents questions that an AI assistant answers only from those documents. Listings, an event calendar and map, check-in badges, notifications and profiles complete it; moderators, administrators and club representatives maintain it.

Section 2 lists the requirements; Section 3 covers actors, personas, scenarios, user stories and use cases; Section 4 presents the UI model; Section 5 the data model, data exchanges and DFDs. Sections 1–3 condense Requirements Specification v1.1 to fit the word limit, keeping its requirement IDs and meanings. Architecture and testing belong to the Software Design and Software Test reports; optional-scope features are excluded.

## 2. System Requirements

### 2.1 Functional Requirements

**Must** (required for v1.0.0) and **Should** (dropped first if schedule slips) follow Project Plan Sections 1.1 and 5.2.

| ID | Task(s) | Deliv. | Functional requirement | Priority | Verification / acceptance condition |
| --- | --- | --- | --- | --- | --- |
| FR-01 | T-01 | D-01–03 | HiveITU shall allow registration only with an `@itu.edu.tr` email address, with one account per address. | Must | Non-ITU domains rejected; a registered address cannot register again. |
| FR-02 | T-01 | D-01–03 | HiveITU shall email a verification link to each new account, refuse login until verified, and send a new link while the account is unverified. | Must | Login fails before verification, works after; expired link refused; new link available. |
| FR-03 | T-01 | D-01–03 | HiveITU shall let verified users log in and out on web and mobile. | Must | Valid login succeeds; invalid shows error. |
| FR-04 | T-01 | D-01–03 | HiveITU shall assign ≥1 of four roles (student, community moderator, club representative, administrator) and permit actions only by role. | Must | Permitted roles succeed; others blocked. |
| FR-05 | T-01, 11 | D-03 | The mobile app shall keep the user logged in until session expiry (NFR-02) or logout. | Must | App reopen preserves session. |
| FR-06 | T-02 | D-01, 02 | HiveITU shall display the current term's catalog (code, name, sections, instructors) and allow search by code or name. | Must | Catalog matches CSV; search filters. |
| FR-07 | T-02 | D-01, 02 | HiveITU shall let students add/remove courses on a "want to take" list with an optional preferred instructor. | Must | List and instructor choice persist. |
| FR-08 | T-02 | D-01, 02 | HiveITU shall display each course's demand count and per-instructor preference counts. | Must | Counts update on next view. |
| FR-09 | T-03 | D-01–03 | HiveITU shall provide a joinable/leavable community per catalog course and per FR-17 unoffered course. | Must | Members see threads/docs/groups; leaving hides them. |
| FR-10 | T-03 | D-01, 02 | HiveITU shall let community moderators, and admins anywhere, publish announcements. | Must | Pinned at top; others blocked. |
| FR-11 | T-03 | D-01–03 | HiveITU shall let community members create discussion threads and comments. | Must | Visible to all members. |
| FR-12 | T-03 | D-01, 02 | HiveITU shall display new comments on open threads within 10 s without page reload. | Must | Comment appears across browsers ≤10 s. |
| FR-13 | T-04 | D-01, 02 | HiveITU shall let students publish quota-increase/new-section petitions (catalog) or unoffered-course petitions (name/code + reason). | Must | Shown in list and linked community. |
| FR-14 | T-04 | D-01, 02 | HiveITU shall let students sign a petition once, withdraw their signature, and view the signature count. | Must | Duplicate blocked; count shifts ±1. |
| FR-15 | T-04 | D-01, D-02, D-04 | HiveITU shall, on request, generate an editable draft petition text before publishing. | Must | Draft editable; edits published. |
| FR-16 | T-04 | D-01, 02 | HiveITU shall let every petition signer view and download it as an official petition PDF with the course, signature count, their own signing date, name and email, and blanks for handwritten details and signature. | Should | PDF shows course, live count and only the signer's own details; non-signers blocked. |
| FR-17 | T-04 | D-01, 02 | HiveITU shall create a community with signers as members when an unoffered-course petition hits the admin threshold. | Must | Threshold creates community with signers. |
| FR-18 | T-05 | D-01, 02 | HiveITU shall let community members create public or private study groups. | Must | Listed under community groups. |
| FR-19 | T-05 | D-01, 02 | HiveITU shall allow direct join to public groups and owner acceptance/rejection of private group join requests on the group page. | Must | Public immediate; private upon approval. |
| FR-20 | T-05 | D-01, 02 | HiveITU shall let owners invite/remove community members; invited students shall accept/decline pending invitations on their study groups page. | Must | Accept adds member; removal revokes access. |
| FR-21 | T-05 | D-01, 02 | HiveITU shall provide a member-only thread in each public or private study group. | Must | Non-members blocked from group thread. |
| FR-22 | T-06 | D-01, D-02, D-04 | HiveITU shall let community moderators and admins add, replace, and remove course PDFs (≤20 MB) after confirming sharing rights; a document is removed with its Q&As. | Must | Unconfirmed, non-PDF or >20 MB rejected; removal hides document and Q&As. |
| FR-23 | T-06 | D-01, D-02, D-04 | HiveITU shall let members ask questions on an opened document, answering solely from it with slide/page references or stating "not covered". | Must | Cites slides/pages; uncovered returns "not covered". |
| FR-24 | T-06 | D-01, D-04 | HiveITU shall return the stored answer without a new AI call for same/similar questions on the same document version unless removed by a moderator. | Must | Repeat returns stored answer (no new AI request); removed regenerates. |
| FR-25 | T-06 | D-01, D-02, D-04 | HiveITU shall list per-document Q&As to members, most-asked first; a question answered from a stored answer counts again. | Must | Visible to members; re-ask raises rank. |
| FR-26 | T-06 | D-01, D-02, D-04 | HiveITU shall stop reusing stored answers on document replacement and mark old answers as based on an earlier version. | Must | Replace triggers regeneration; old marked stale. |
| FR-27 | T-06 | D-01, 02 | HiveITU shall restrict course documents and the assistant to community members. | Must | Non-members refused access. |
| FR-28 | T-07 | D-01–03 | HiveITU shall let students create, edit, and cancel listings (sports/games/other, place, future time, capacity). | Should | Filterable by category; cancelled flagged. |
| FR-29 | T-07 | D-01–03 | HiveITU shall let students join/leave listings and refuse joining full listings. | Should | Full blocked; leave frees slot. |
| FR-30 | T-08 | D-01–03 | HiveITU shall let club representatives (own club) and admins publish, edit, and cancel events at predefined campus locations (start/end time). | Should | Shown on calendar/map; edits reflected. |
| FR-31 | T-08 | D-01–03 | HiveITU shall display events in a calendar view and as pins on a campus map. | Should | Event on date and map pin. |
| FR-32 | T-08 | D-01–03 | HiveITU shall provide a "happening now" filter showing only in-progress events. | Should | Only active events displayed. |
| FR-33 | T-09 | D-01, 03 | The mobile app shall let students check in at a campus location when inside its check-in radius. | Should | Inside radius succeeds; outside blocked. |
| FR-34 | T-09 | D-01, 03 | HiveITU shall award a location badge on first check-in per location and activity badges at fixed check-in counts, and display the collection. | Should | Qualifying check-in awards badge. |
| FR-35 | T-09 | D-03 | The mobile app shall provide a demo mode (team demo accounts only) letting the presenter choose the check-in location. | Should | Demo account picks location; others blocked. |
| FR-36 | T-10 | D-01–03 | HiveITU shall create an in-app notification for: (a) reply; (b) group invite/request/decision; (c) group removal; (d) petition-created community; (e) mod removal; (f) listing join/leave/edit/cancel; (g) badge earned. | Should | Each event notifies target user once. |
| FR-37 | T-10 | D-01–03 | HiveITU shall show a notification center marking unread items and letting users mark them read. | Should | Reading decrements unread count. |
| FR-38 | T-10 | D-01–03 | HiveITU shall show each user's profile (badges, communities, active listings) to all users. | Should | Profile lists current badges, communities, listings. |
| FR-39 | T-11 | D-02, 03 | The mobile app shall open course features (catalog, communities, petitions, study groups, doc assistant) inside the app without a second login. | Must | Course views open authenticated. |
| FR-40 | T-12 | D-01, 02 | HiveITU shall let users report listings, threads, comments, or assistant answers with a reason, routing to moderators/admins (listings: admins only). | Must | Report enters scoped moderation queue. |
| FR-41 | T-12 | D-01, D-02, D-04 | HiveITU shall auto-check new listings, threads, and comments, flagging likely inappropriate items while keeping them visible; if unavailable, items publish unchecked. | Must | Flagged queued; outage still publishes. |
| FR-42 | T-12 | D-01, 02 | HiveITU shall let moderators, and admins anywhere, remove ("removed by a moderator") or dismiss queued items. | Must | Removed hidden; dismissed cleared. |
| FR-43 | T-12 | D-01, 02 | HiveITU shall let admins (web only) view users, change roles, and suspend accounts (blocking login and ending open sessions). | Must | Role applies next request; suspended sessions end. |
| FR-44 | T-12 | D-01, 02 | HiveITU shall let admins upload a term course CSV, reject a file without the expected columns, and report failed rows with reasons without loading them. | Must | Wrong columns reject the file; valid rows load; failed rows listed. |
| FR-45 | T-12 | D-01, 02 | HiveITU shall let admins create, edit, and remove campus locations (name, category, coordinates, radius), blocking removal if upcoming events exist. | Should | Usable for events/check-ins; removal with upcoming events refused. |
| FR-46 | T-04, 12 | D-01, 02 | HiveITU shall let admins set the signature threshold for unoffered-course petitions. | Must | Hitting threshold creates community (FR-17). |
| FR-47 | T-08, 12 | D-01, 02 | HiveITU shall let admins create clubs and assign the club representative role for a club. | Should | Rep publishes own club events only. |
| FR-48 | T-10 | D-01–03 | HiveITU shall let users hide their location badges from other users. | Should | Hidden badges omitted for others. |

**Functional requirement notes:**
- Every account starts as `student`; admins assign moderator, club rep (`FR-47`) and admin roles and work on the web only.
- Course data comes only from admin uploads (`FR-44`); no ITU system integration, ratings or reviews.
- Members-only content (`FR-09`) covers threads, documents, and study groups; community name and announcements are public.
- Must features never depend on notifications (`FR-36` adds alerts only); invites, join requests, and removals show in-context (`FR-19, 20, 42`). Event cancellation sends no alert (no participant lists).
- Question similarity (`FR-24`) is defined in Software Design and includes "not covered" replies.

### 2.2 Non-functional Requirements

| ID | Attribute | Non-functional requirement | Applies to | Verification / measurement |
| --- | --- | --- | --- | --- |
| NFR-01 | Security | Every access rule shall be enforced server-side per request, not only hidden in UI. | FR-04, 21, 27 | Direct server requests per role |
| NFR-02 | Security | Passwords shall never be stored or displayed in readable form; sessions shall expire after 1 day (web) and 30 days (mobile). | FR-01–05, 43 | Data inspection; expired rejected |
| NFR-03 | Performance | List and detail pages shall load data within 500 ms for 95% of requests at 50 concurrent users. | FR-06, 11, 25, 31 | Deployed load test |
| NFR-04 | Performance | For 95% of evaluation-set questions, the assistant shall return stored answers ≤1 s and new answers ≤10 s. | FR-23, 24 | Evaluation timing |
| NFR-05 | Accuracy | At least 80% of evaluation-set questions shall be answered correctly with accurate slide/page references. | FR-23 | Team answer review |
| NFR-06 | Accuracy | The auto-check shall flag ≥80% of inappropriate items and ≤10% of acceptable items in a labeled test set. | FR-41 | Labeled test run |
| NFR-07 | Usability | Signing a petition, joining a listing, and checking in shall each take ≤3 steps from the feature's main page. | FR-14, 29, 33 | Step count; usability test |
| NFR-08 | Usability | Every web page shall work at 360 px width without horizontal scroll; web and mobile shall share colors, fonts, icons. | User-facing FRs | 360 px/desktop visual review |
| NFR-09 | Reliability | On AI or email failure, HiveITU shall show a clear message, keep serving stored answers, and keep other features working. | FR-02, 15, 23, 24, 41 | Service outage tests |
| NFR-10 | Privacy | Device location shall be read only at check-in and never stored; check-ins shall persist only visited campus location. | FR-33, 34 | Review of stored data |
| NFR-11 | Compatibility | The web app shall run on current Chrome, Firefox, and Safari (desktop/mobile); the mobile app shall run on Android and iOS. | Web & mobile | Cross-platform checks |
| NFR-12 | Cost | AI spending shall stay ≤20 USD/month; the team shall be alerted at 80% limit, and every AI request's usage shall be logged. | FR-15, 23, 24, 41 | Spend report & logs |
| NFR-13 | Accuracy | At most 5% of stored answers returned for similar (non-identical) questions shall fail to answer the new question. | FR-24 | Reused answer review |

**Non-functional requirement notes / assumptions:**
- A "step" (`NFR-07`) is one screen-changing action (tap, click, or form submit); "concurrent users" (`NFR-03`) are simulated simultaneous senders.
- Evaluation set (`NFR-04, 05, 13`): ≥50 questions on two courses' documents (≥10 uncovered, some reworded); labeled set (`NFR-06`): ≥100 items (≥30 inappropriate). Two members must agree on correctness; for uncovered questions "not covered" is correct.

## 3. Use Cases

### 3.1 User Types

| ID | Actor | Description & responsibilities | Typical actions | Related FRs |
| --- | --- | --- | --- | --- |
| UT-01 | Student | Registered ITU user (default role for all accounts) | Mark courses, join communities and groups, sign petitions, ask documents, use social features | FR-03, FR-05–09, FR-11–21, FR-23–29, FR-31–34, FR-36–40, FR-48 |
| UT-02 | Community moderator | ITU user moderating ≥1 course community | Publish announcements, manage docs, review reports | FR-10, FR-22, FR-40, FR-42 |
| UT-03 | Club representative | ITU user representing a club | Publish own club's events | FR-30 |
| UT-04 | Administrator | Staff/admin user (web-only; no student features) | Manage users, roles, clubs, courses, locations, threshold; moderate & announce everywhere | FR-04, FR-10, FR-22, FR-30, FR-40–47 |
| UT-05 | Visitor | Unregistered user | Register | FR-01, FR-02 |
| UT-06 | AI service (external) | Language model used by HiveITU | Answer doc queries, draft petitions, check content | FR-15, FR-23, FR-41 |
| UT-07 | Email service (external) | Transactional email provider | Deliver verification links | FR-02 |
| UT-08 | Device location (external) | Phone GPS/location service | Report location at check-in | FR-33 |

**Role distinctions:** Moderators act in their communities, club reps for their club; admins act everywhere, on the web only, without student features. External actors (UT-06–UT-08) never start use cases.

### 3.2 User Scenarios

#### Personas

| Persona ID | Persona name | User type ID | Goals and context | Relevant needs or constraints |
| --- | --- | --- | --- | --- |
| P-01 | Elif | UT-01 | 2nd-year Computer Engineering student shut out of a full course | Needs demand figures and signatures quickly |
| P-02 | Mert | UT-01 | 3rd-year student; wants an unoffered course, studies in groups | Studies late before exams; needs cited answers |
| P-03 | Zeynep | UT-02 | Moderator of a course community | Little time; needs one moderation queue |
| P-04 | Can | UT-03 | Club representative | Needs events on the calendar and map |
| P-05 | Burak | UT-01 | 1st-year student exploring the campus | Uses only the mobile app |
| P-06 | Deniz | UT-04 | Administrator preparing each term | Web only; needs clear upload errors |

#### Scenario Narratives

**SC-01 — Checking demand and starting a petition**  
**Persona:** P-01 — Elif  
**Related requirements:** FR-01–FR-03, FR-06–FR-08, FR-13–FR-16

Elif could not get into a full course. She registers, marks it as wanted and sees that 87 students want it. She publishes an AI-drafted quota petition, collects signatures and exports it as a PDF.

**SC-02 — Proposing an unoffered course**  
**Persona:** P-02 — Mert  
**Related requirements:** FR-13, FR-14, FR-17

Mert proposes a course the department no longer teaches, giving its name and a reason. When enough students sign, HiveITU opens a community for it with the signers as members.

**SC-03 — Asking a course document before a midterm**  
**Persona:** P-02 — Mert  
**Related requirements:** FR-23–FR-25, FR-27, FR-40

Before a midterm, Mert reads the questions asked on the week's slides and asks his own; the answer cites two slides. A classmate's similar question gets his stored answer at once. Mert reports an older wrong answer.

**SC-04 — Forming a study group**  
**Persona:** P-02 — Mert  
**Related requirements:** FR-09, FR-11, FR-12, FR-18–FR-21

Mert follows a homework thread whose new comments appear while he reads. He creates a private study group, invites two classmates and accepts a join request; they plan sessions in the group thread.

**SC-05 — Moderating a community**  
**Persona:** P-03 — Zeynep  
**Related requirements:** FR-10, FR-22, FR-24, FR-40–FR-42

Zeynep adds new lecture slides and announces a deadline. In her queue she removes a flagged comment and a reported answer, so the next question gets a new answer.

**SC-06 — Publishing a club event**  
**Persona:** P-04 — Can  
**Related requirements:** FR-30–FR-32

Can publishes his club's Thursday talk at a campus building. Students see it on the calendar and map, and on Thursday the "happening now" filter shows it.

**SC-07 — Exploring the campus by phone**  
**Persona:** P-05 — Burak  
**Related requirements:** FR-05, FR-28, FR-29, FR-33, FR-34, FR-36–FR-39

Burak stays logged in on his phone, checks in at the library for a badge, joins a football listing and opens his course community in the app; an alert tells him the listing time changed.

**SC-08 — Preparing a new term**  
**Persona:** P-06 — Deniz  
**Related requirements:** FR-43–FR-47

Deniz uploads the term's course list, fixes three rejected rows, adds a building with its check-in radius, creates a club and assigns moderator and club representative roles.

#### User Stories Linked to the Project Plan

Shared web/mobile behaviors map to one user story; technical activities appear last.

| User story ID | Scenario ID | Project Plan WBS activity ID | User story | Related requirement ID(s) |
| --- | --- | --- | --- | --- |
| US-01 | SC-01 | WBS-1.1, 1.2, 1.4, 1.5 | As a visitor, I want to register with `@itu.edu.tr`, verify, and log in on web or mobile, so that I can use HiveITU. | FR-01–03, FR-05 |
| US-02 | SC-08 | WBS-1.3 | As an admin, I want actions limited by role, so that students cannot run moderator or admin actions. | FR-04, FR-43 |
| US-03 | SC-01 | WBS-2.1, 2.2, 2.3 | As a student, I want to mark wanted courses and view demand, so that I know popular courses. | FR-06–08 |
| US-04 | SC-04 | WBS-3.1, 3.2, 3.3 | As a member, I want to follow announcements and live-updating comments, so that I keep up with courses. | FR-09–12, FR-39 |
| US-05 | SC-01, SC-02 | WBS-4.1, 4.2, 4.4 | As a student, I want to create and sign petitions with an AI draft, so that demand reaches the department. | FR-13–15, FR-17, FR-46 |
| US-06 | SC-01 | WBS-4.3 | As a petition signer, I want an official petition PDF with my known details, so that I complete it by hand, sign and submit it. | FR-16 |
| US-07 | SC-04 | WBS-5.1, 5.2 | As a student, I want public/private study groups with invites and requests, so that I study with chosen peers. | FR-18–21 |
| US-08 | SC-05 | WBS-6.2 | As a moderator, I want to add and replace course PDFs, so that students can query them. | FR-22, FR-26 |
| US-09 | SC-03 | WBS-6.3, 6.4, 6.6 | As a student, I want cited PDF answers (at once if asked before), so that I prepare quickly for exams. | FR-23, FR-24, FR-27 |
| US-10 | SC-03 | WBS-6.7 | As a student, I want to view and report peers' Q&As, so that wrong answers are fixed. | FR-25, FR-40 |
| US-11 | SC-07 | WBS-7.1, 7.2, 7.3 | As a student, I want to create and join activity listings, so that I find sports/games peers. | FR-28, FR-29 |
| US-12 | SC-06 | WBS-8.1–8.4 | As a club rep, I want to publish events at campus locations, so that students find them on calendar/map. | FR-30–32, FR-45, FR-47 |
| US-13 | SC-07 | WBS-9.1, 9.2, 9.3 | As a student, I want to check in at campus locations, so that I earn badges exploring campus. | FR-33–35 |
| US-14 | SC-07 | WBS-10.1–10.3 | As a student, I want notifications and a profile, so that I do not miss relevant updates. | FR-36–38, FR-48 |
| US-15 | SC-07 | WBS-11.2 | As a mobile user, I want course features inside the app without re-login, so that I use one app. | FR-39 |
| US-16 | SC-05 | WBS-12.1 | As a moderator, I want reported and flagged content queued, so that I keep communities clean. | FR-40–42 |
| US-17 | SC-08 | WBS-12.2, 12.3 | As an admin, I want web tools for users, roles, clubs, CSVs, locations, and threshold, so that terms run smoothly. | FR-43–47 |
| — | — | WBS-6.1, 6.5, 9.4, 11.1, 11.3, 11.4, 13.1–13.5, 14.1–14.8, 15.1–15.6, 16.1–16.4, 17.1–17.4 | Technical activities (prototypes, design, infrastructure, testing, reports, management): no user-facing behavior. | — |

### 3.3 Use Case Diagrams

Diagrams show user goals only; step flows appear in Section 3.4.

#### 3.3.1 Whole-System Use Case Diagram

![Whole-System Use Case Diagram](uc-whole.png)

**Notes:** Moderators and club reps inherit student use cases; admins use admin cases only. External actors are system-invoked. Covers T-01–T-12 (Section 3.4.1).

#### 3.3.2 Accounts and Access

![Use Case Diagram — Accounts and Access](uc-02.png)

**Functionality covered:** T-01, T-11 / FR-01–05, FR-39 / UC-01, 02, 17. Mobile course views reuse UC-02 login (FR-39).

#### 3.3.3 Courses and Petitions

![Use Case Diagram — Courses and Petitions](uc-03.png)

**Functionality covered:** T-02, T-04 / FR-06–08, 13–17, 46 / UC-03, 05, 06. AI drafting (UC-05 A1) and PDF export (A3) extend UC-05.

#### 3.3.4 Communities and Study Groups

![Use Case Diagram — Communities and Study Groups](uc-04.png)

**Functionality covered:** T-03, T-05 / FR-09–12, 18–21 / UC-04, 07. Announcements (UC-04 A1) extend UC-04 for mods/admins.

#### 3.3.5 AI Course Document Assistant

![Use Case Diagram — AI Course Document Assistant](uc-05.png)

**Functionality covered:** T-06 / FR-22–27 / UC-08, 09. Wrong-answer reporting (UC-08 A3) routes to UC-15.

#### 3.3.6 Listings, Events and Badges

![Use Case Diagram — Listings, Events and Badges](uc-06.png)

**Functionality covered:** T-07–T-09 / FR-28–35, 47 / UC-10–13 (all Should).

#### 3.3.7 Notifications, Moderation and Administration

![Use Case Diagram — Notifications, Moderation and Administration](uc-07.png)

**Functionality covered:** T-10, T-12 / FR-36–38, 40–48 / UC-14–16. Posting auto-checks (UC-04, 10) feed UC-15. Admin is web-only.

### 3.4 Use Cases

#### 3.4.1 Use Case Coverage Matrix

| Task ID | Functional Requirement(s) | Use Case(s) | Scenario(s) |
| --- | --- | --- | --- |
| T-01 | FR-01–FR-05 | UC-01, UC-02 | SC-01, SC-07 |
| T-02 | FR-06–FR-08 | UC-03 | SC-01 |
| T-03 | FR-09–FR-12 | UC-04 | SC-04, SC-05 |
| T-04 | FR-13–FR-17, FR-46 | UC-05, UC-06 | SC-01, SC-02 |
| T-05 | FR-18–FR-21 | UC-07 | SC-04 |
| T-06 | FR-22–FR-27 | UC-08, UC-09 | SC-03, SC-05 |
| T-07 | FR-28, FR-29 | UC-10 | SC-07 |
| T-08 | FR-30–FR-32, FR-47 | UC-11, UC-12 | SC-06 |
| T-09 | FR-33–FR-35 | UC-13 | SC-07 |
| T-10 | FR-36–FR-38, FR-48 | UC-14 | SC-07 |
| T-11 | FR-05, FR-39 | UC-02, UC-17 | SC-07 |
| T-12 | FR-40–FR-47 | UC-15, UC-16 | SC-05, SC-08 |
| T-13 to T-17 | — | — (technical tasks; see user story table) | — |

#### 3.4.2 UC-01 — Register and Verify Account
*Notation: `S#` = main step; `-> S#` = resumes/returns; `Ends.` = terminates.*

- **Goal:** Verified ITU account. | **Actors:** UT-05, UT-07 | **Task:** T-01 | **FRs:** FR-01, FR-02
- **Pre:** `@itu.edu.tr` mailbox. | **Post:** Verified student account exists.
- **Main:** 1. Submit name, `@itu.edu.tr` email, password. 2. Create unverified account, email link. 3. Open link. 4. Verify, show login.
- **Alt:** **A1 (S2) Registered:** Offer login or resend if unverified; Ends or `-> S2`. **A2 (S3) Expired:** Resend; `-> S3`.
- **Exc:** **E1 (S1) Non-ITU:** Reject, keep fields; `-> S1`. **E2 (S2) Email down:** Save unverified for resend; Ends.

#### 3.4.3 UC-02 — Log In
- **Goal:** Role-permitted login. | **Actors:** UT-01–04 (UT-04 web-only) | **Tasks:** T-01, T-11 | **FRs:** FR-03–05, FR-43
- **Pre:** Account exists. | **Post:** Role-scoped session active.
- **Main:** 1. Enter credentials. 2. Verify, open role-filtered home.
- **Alt:** **A1 (pre-S1) Mobile active:** Open home directly; Ends.
- **Exc:** **E1 (S2) Invalid/unverified:** Error (resend if unverified); `-> S1`. **E2 (S2) Suspended:** Refused; Ends.

#### 3.4.4 UC-03 — Mark Wanted Courses and View Demand
- **Goal:** Mark wanted courses, view demand. | **Actor:** UT-01 | **Task:** T-02 | **FRs:** FR-06–08
- **Pre:** Logged in. | **Post:** List and counts updated.
- **Main:** 1. Search catalog, open course. 2. Show demand and instructor counts. 3. Mark "want to take" (optional instructor). 4. Save, update counts.
- **Alt:** **A1 (S3) Remove/change:** Remove course or swap instructor; `-> S4`.
- **Exc:** **E1 (S1) No term list:** Show unavailable; Ends.

#### 3.4.5 UC-04 — Take Part in a Course Community
- **Goal:** Discuss course, read announcements. | **Actors:** UT-01, UT-02, UT-04 | **Task:** T-03 | **FRs:** FR-09–12, FR-36, FR-41
- **Pre:** Logged in. | **Post:** Post visible to members.
- **Main:** 1. Open community (auto-join if needed). 2. Show announcements, threads, docs, groups. 3. Post thread/comment. 4. Auto-check (FR-41), publish, notify replied author (FR-36 a), show new comments (FR-12).
- **Alt:** **A1 (S3) Announcement:** Mod/admin posts pinned announcement; Ends. **A2 (S2) Leave:** Leave; hide content; Ends.
- **Exc:** **E1 (S3) Empty:** Not posted; ask for text; `-> S3`.

#### 3.4.6 UC-05 — Create and Sign a Petition
- **Goal:** Collect quota/section signatures. | **Actors:** UT-01, UT-06 | **Task:** T-04 | **FRs:** FR-13–16
- **Pre:** Logged in. | **Post:** Petition published with live count.
- **Main:** 1. Start catalog petition, pick type. 2. Write, publish. 3. Show in list/community with count. 4. Sign. 5. Record signature, increment count.
- **Alt:** **A1 (S2) AI draft:** Editable draft; `-> S2`. **A2 (S4) Withdraw:** Decrement count; Ends. **A3 (S5) Export:** Export PDF; Ends.
- **Exc:** **E1 (A1 S2) Draft down:** Report error; `-> S2`. **E2 (S4) Duplicate:** Offer withdraw (A2) or Ends.

#### 3.4.7 UC-06 — Propose an Unoffered Course
- **Goal:** Get a community for an unoffered course. | **Actor:** UT-01 | **Task:** T-04 | **FRs:** FR-13, FR-14, FR-17, FR-36, FR-46
- **Pre:** Logged in. | **Post:** Threshold-met community created with signers.
- **Main:** 1. Submit unoffered petition (name/code + reason; AI draft per UC-05 A1). 2. List with count. 3. Peers sign (UC-05 S4–5). 4. At threshold (FR-46), create community with signers enrolled, notify (FR-36 d).
- **Alt:** **A1 (S3) Withdraw:** Decrement; `-> S3`. **A2 (S3) Below threshold:** Stays open; Ends.
- **Exc:** **E1 (S4) Unset threshold:** Wait for admin threshold; Ends.

#### 3.4.8 UC-07 — Manage a Study Group
- **Goal:** Form study group, collaborate inside. | **Actor:** UT-01 | **Task:** T-05 | **FRs:** FR-18–21, FR-36
- **Pre:** Community member. | **Post:** Members-only group thread active.
- **Main:** 1. Create public/private group. 2. Invite members. 3. Show invite on groups page, notify (FR-36 b). 4. Invitee accepts. 5. Add to group/thread.
- **Alt:** **A1 (S2) Join public:** Join directly; `-> S5`. **A2 (S2) Private request:** Owner decides; notify (FR-36 b); accepted `-> S5`, else Ends. **A3 (S4) Decline:** Ends. **A4 (S5) Remove:** Revoke access, notify (FR-36 c); Ends.
- **Exc:** **E1 (S2) Non-member invite:** Refused; `-> S2`.

#### 3.4.9 UC-08 — Ask a Course Document
- **Goal:** Cited PDF answers & shared Q&As. | **Actors:** UT-01, UT-06 | **Task:** T-06 | **FRs:** FR-23–25, FR-27, FR-40
- **Pre:** Member; ≥1 doc. | **Post:** Cited/"not covered" reply saved and listed.
- **Main:** 1. Open doc. 2. List prior Q&As (most-asked first). 3. Ask question. 4. Answer from doc with slide/page citations; list Q&A.
- **Alt:** **A1 (S4) Asked before:** Same/similar on same version (not removed) returns stored answer, increments count; Ends. **A2 (S4) Uncovered:** Return and store "not covered" (FR-24); Ends. **A3 (S2/S4) Report wrong:** Route reason to mods (UC-15); Ends.
- **Exc:** **E1 (S1) Non-member:** Refused with join prompt; Ends. **E2 (S4) AI down:** Show unavailable (stored answers in A1 still work); Ends.

#### 3.4.10 UC-09 — Add Course Documents
- **Goal:** Publish PDFs for querying. | **Actors:** UT-02, UT-04 | **Task:** T-06 | **FRs:** FR-22, FR-26
- **Pre:** Mod or admin. | **Post:** PDF available to members.
- **Main:** 1. Upload PDF + title, confirm sharing rights. 2. Publish.
- **Alt:** **A1 (S1) Replace:** Upload new version; stop reusing stored answers, mark old answers stale (FR-26); Ends. **A2 (S1) Remove:** Delete doc/Q&As; Ends.
- **Exc:** **E1 (S1) Invalid / >20 MB:** Reject with reason; `-> S1`.

#### 3.4.11 UC-10 — Create and Join a Listing
- **Goal:** Organize sports/games listings. | **Actor:** UT-01 | **Task:** T-07 | **FRs:** FR-28, FR-29, FR-36, FR-41
- **Pre:** Logged in. | **Post:** Participants and slots updated.
- **Main:** 1. Submit category, place, future time, capacity. 2. Auto-check (FR-41), publish. 3. Peer joins. 4. Update slots, notify creator (FR-36 f).
- **Alt:** **A1 (S4) Leave:** Free slot, notify creator (FR-36 f); Ends. **A2 (S2) Edit/cancel:** Notify participants (FR-36 f); Ends.
- **Exc:** **E1 (S4) Full:** Refused; Ends. **E2 (S2) Past time:** Rejected; `-> S1`.

#### 3.4.12 UC-11 — Publish an Event
- **Goal:** Publish campus event. | **Actors:** UT-03, UT-04 | **Task:** T-08 | **FRs:** FR-30
- **Pre:** Club rep or admin. | **Post:** Event on calendar and map.
- **Main:** 1. Enter title, description, start/end, campus location. 2. Publish.
- **Alt:** **A1 (S1) Edit/cancel:** Update own event; Ends.
- **Exc:** **E1 (S2) End before start:** Rejected; `-> S1`.

#### 3.4.13 UC-12 — Browse Events
- **Goal:** Discover events and locations. | **Actor:** UT-01 | **Task:** T-08 | **FRs:** FR-31, FR-32
- **Pre:** Logged in. | **Post:** Events viewed.
- **Main:** 1. Open events. 2. Show week calendar and map pins. 3. Select event. 4. Show details/location.
- **Alt:** **A1 (S2) Happening now:** Filter active events; `-> S3`.
- **Exc:** **E1 (S2) None:** Show empty message; Ends.

#### 3.4.14 UC-13 — Check In and Earn Badges
- **Goal:** Mobile check-ins & badges. | **Actors:** UT-01, UT-08 | **Task:** T-09 | **FRs:** FR-33–36
- **Pre:** Mobile app. | **Post:** Location & badges saved; GPS discarded.
- **Main:** 1. Select location, check in. 2. Verify radius. 3. Award badges, notify (FR-36 g).
- **Alt:** **A1 (S3) Owned:** Counts for activity badges only; Ends. **A2 (S2) Demo:** Use chosen location (FR-35); `-> S3`.
- **Exc:** **E1 (S2) Outside radius:** Refused with distance; Ends. **E2 (S2) Location off:** Request permission; Ends.

#### 3.4.15 UC-14 — View Notifications and Profile
- **Goal:** Track alerts and profiles. | **Actor:** UT-01 | **Task:** T-10 | **FRs:** FR-36–38, FR-48
- **Pre:** Logged in. | **Post:** Alerts marked read.
- **Main:** 1. Open notifications. 2. List newest-first with unread markers (FR-36). 3. Open alert. 4. Mark read, open target.
- **Alt:** **A1 (S2) Mark all:** Marks all read; Ends. **A2 (S1–4) Profile:** View badges, communities, listings; Ends. **A3 (A2, own) Privacy:** Hide location badges; Ends.
- **Exc:** **E1 (S4) Item gone:** Inform user; Ends.

#### 3.4.16 UC-15 — Report and Moderate Content
- **Goal:** Remove inappropriate content or wrong answers. | **Actors:** UT-01, UT-02, UT-04, UT-06 | **Tasks:** T-12, T-06 | **FRs:** FR-24, FR-36, FR-40–42
- **Pre:** Mod or admin (listings: admin-only). | **Post:** Item removed or dismissed.
- **Main:** 1. Report listing, thread, comment, or Q&A with reason. 2. Route to mod queue. 3. Remove item. 4. Show "removed by a moderator", notify author (FR-36 e), block Q&A reuse (FR-24).
- **Alt:** **A1 (S1–2) Auto-flag:** AI flags new item (stays visible); `-> S3`. **A2 (S3) Dismiss:** Clear queue; Ends.
- **Exc:** **E1 (A1) AI down:** Publish unchecked; reports work; Ends.

#### 3.4.17 UC-16 — Administer Users, Courses and Locations
- **Goal:** Maintain term data, users and settings. | **Actor:** UT-04 | **Tasks:** T-12, T-02, T-04, T-08 | **FRs:** FR-04, FR-43–47
- **Pre:** Web admin. | **Post:** Admin updates saved.
- **Main:** 1. Upload course CSV. 2. Load valid rows, list rejected rows with reasons; Ends.
- **Alt:** **A1 (S1–2) Locations:** Create/edit/remove with radius (blocked if upcoming events); Ends. **A2 (S1–2) Clubs:** Create club, assign rep; Ends. **A3 (S1–2) Users:** View users, change roles (next request), or suspend (ends sessions); Ends. **A4 (S1–2) Threshold:** Set unoffered threshold; Ends.
- **Exc:** **E1 (S2) Bad format:** Reject showing expected columns; `-> S1`.

#### 3.4.18 UC-17 — Use Course Features in the Mobile App
- **Goal:** Course features in the app without second login. | **Actor:** UT-01 | **Task:** T-11 | **FRs:** FR-05, FR-39
- **Pre:** Mobile logged in (UC-02). | **Post:** Uses course features with same web data.
- **Main:** 1. Select course feature. 2. Open in-app authenticated; continue via UC-03–UC-09.
- **Alt:** None.
- **Exc:** **E1 (S2) Offline:** Offer retry; `-> S1`. **E2 (S2) Expired:** Prompt login (UC-02); Ends.

## 4. User Interface Model

Nine screens cover the main workflows; similar screens are shown once. Web and mobile share colors, fonts and icons, and web screens work at 360 px width (`NFR-08`).

### 4.1 Screen-to-Requirement Traceability

| Screen ID | Screen name | User story ID(s) | Project Plan component(s) | Related requirement or use case ID(s) |
| --- | --- | --- | --- | --- |
| `UI-01` | Auth & Verification | `US-01`, `US-02` | `WBS-1.1–1.5` | `FR-01–05, 43`; `UC-01, 02` |
| `UI-02` | Catalog & Demand | `US-03` | `WBS-2.1–2.3` | `FR-06–08`; `UC-03` |
| `UI-03` | Community & Groups | `US-04`, `US-07` | `WBS-3.1–3.3, 5.1–5.2` | `FR-09–12, 18–21, 40`; `UC-04, 07` |
| `UI-04` | Petitions & Proposals | `US-05`, `US-06` | `WBS-4.1–4.4` | `FR-13–17, 46`; `UC-05, 06` |
| `UI-05` | AI Doc Assistant & Q&A | `US-08`, `US-09`, `US-10` | `WBS-6.2–6.7` | `FR-22–27, 40`; `UC-08, 09` |
| `UI-06` | Mobile Course Access | `US-15` | `WBS-11.1–11.2` | `FR-05, 39`; `UC-17` |
| `UI-07` | Listings, Events & Map | `US-11`, `US-12` | `WBS-7.1–7.3, 8.1–8.4` | `FR-28–32`; `UC-10–12` |
| `UI-08` | Check-In, Profile & Alerts | `US-13`, `US-14` | `WBS-9.1–9.3, 10.1–10.3` | `FR-33–38, 48`; `UC-13, 14` |
| `UI-09` | Moderation & Admin | `US-02`, `US-16`, `US-17` | `WBS-12.1–12.3` | `FR-40–47`; `UC-15, 16` |

### 4.2 Representative Screen Specifications

#### 4.2.1 UI-01 — Auth & Verification

![UI-01 — Auth and Verification](ui_01_auth.png)

- **Purpose:** Visitors register with `@itu.edu.tr` (`FR-01–02`); all users log in on web (1 d session) or mobile (30 d) (`FR-03–05`, `NFR-02`).
- **Elements & actions:** Registration/login forms, resend-link, session-rule card. Rejects non-ITU emails; blocks unverified/suspended accounts (`FR-43`); email outage (`NFR-09`) keeps unverified account for resend.
- **Flow:** To `UI-02` (web), `UI-06` (mobile) or `UI-09` (admin).

#### 4.2.2 UI-02 — Catalog & Demand

![UI-02 — Catalog and Demand](ui_02_catalog_demand.png)

- **Purpose:** Students search term courses and mark "Want to take" without ratings/reviews (`FR-06–08`).
- **Elements & actions:** Code/name search, CRNs, demand/instructor counts, toggle + instructor select. Updates <500 ms (`NFR-03`); empty notice before the course list is uploaded.
- **Flow:** Links `UI-03`/`UI-04`; also opens in `UI-06`.

#### 4.2.3 UI-03 — Community & Groups

![UI-03 — Community and Groups](ui_03_community_groups.png)

- **Purpose:** Members, moderators and admins use course announcements, threads, and study groups (`FR-09–12, 18–21`).
- **Elements & actions:** Mod announcements (`FR-10`), new comments within 10 s (`FR-12`), group join/request/invite, member-only thread (`FR-21`). Non-members see announcements only; shows `"removed by a moderator"` (`FR-42`); reports go to the queue in `UI-09`.
- **Flow:** Opens `UI-05` or `UI-04`.

#### 4.2.4 UI-04 — Petitions & Proposals

![UI-04 — Petitions and Proposals](ui_04_petitions.png)

- **Purpose:** Students create, AI-draft, sign/withdraw (≤3 steps), and export petitions (`FR-13–17, 46`).
- **Elements & actions:** Sign/Withdraw (`NFR-07`), `"Draft with AI"` editor (`FR-15`), signer `"View PDF"`/`"Download PDF"` (`FR-16` Should). Blocks duplicate signs; AI outage falls back to manual text (`NFR-09`); threshold opens `UI-03`.
- **Flow:** From the top bar, `UI-03` or `UI-06`.

#### 4.2.5 UI-05 — AI Doc Assistant & Q&A

![UI-05 — AI Doc Assistant and Q&A](ui_05_ai_doc_assistant.png)

- **Purpose:** Members read course PDFs and ask cited questions; moderators and admins manage documents (`FR-22–27`).
- **Elements & actions:** Mod upload (≤20 MB PDF, sharing confirmed), citations, `"Not covered"`, earlier-version tag (`FR-26`), `"Report wrong answer"` (`FR-40`). Non-members blocked; stored answers ≤1 s (`NFR-04`) and still shown during an AI outage (`NFR-09`).
- **Flow:** From `UI-03`; reports go to `UI-09`.

#### 4.2.6 UI-06 — Mobile Course Access

![UI-06 — Mobile Course Access](ui_06_mobile_embed_shell.png)

- **Purpose:** Students open the course screens inside the mobile app without a second login (`FR-05, 39`).
- **Elements & actions:** Sub-tabs and bottom navigation. Opens `UI-02–05` already logged in; offline retry banner; expired 30-day session opens `UI-01`.
- **Flow:** Bottom tabs switch to the app's own `UI-07–08` screens.

#### 4.2.7 UI-07 — Listings, Events & Map

![UI-07 — Listings, Events and Map](ui_07_listings_events_map.png)

- **Purpose:** Students use activity listings (`FR-28–29`) and browse campus events that club reps and admins publish (`FR-30–32`, Should).
- **Elements & actions:** `"Happening Now"` filter, building pins (no attendee list), Club Rep publish, Join/Leave (≤3 steps, `NFR-07`). Blocks full joins; rejects past times; marks cancelled.
- **Flow:** From mobile tabs or the web top bar.

#### 4.2.8 UI-08 — Check-In, Profile & Alerts

![UI-08 — Check-In, Profile and Alerts](ui_08_badges_checkin_profile.png)

- **Purpose:** Students check in within a location's radius (`FR-33–35`), view profiles (`FR-38, 48`) and alerts (`FR-36–37`, Should).
- **Elements & actions:** 1-tap Check-In (≤3 steps, `NFR-07`), `"Hide location badges"` (`FR-48`), alerts + `"Mark All Read"`. Out-of-radius shows distance; device location not stored (`NFR-10`). The demo location choice (`FR-35`) appears only for team demo accounts, not on the student screen.
- **Flow:** Alerts open `UI-06`/`UI-07`.

#### 4.2.9 UI-09 — Moderation & Admin

![UI-09 — Moderation and Admin](ui_09_moderation_admin.png)

- **Purpose:** Moderators and admins handle the queue (`FR-40–42`); admins administer users and data (`FR-43–47`).
- **Elements & actions:** Report/AI-flag queue (`Remove`/`Dismiss`), CSV upload + error table (`FR-44`), threshold (`FR-46`), role/suspend table (`FR-43`), Should club/location create/edit/remove (`FR-45, 47`). Removed answers are not reused (`FR-24`).
- **Flow:** Web only; admins have no student features.

## 5. Flow Diagrams

### 5.1 General Data Model

HiveITU keeps a persistent record of each entity below. Course documents are also split into page-tagged chunks, so relevant pages (`FR-23`) and similar earlier questions (`FR-24`) can be found.

![General Data Model (ER Diagram)](er_diagram.png)

The table lists keys and significant attributes; the diagram shows all attributes (`?` = nullable). `User *` in the diagram is the same `User` entity, drawn again in each section to keep author, creator, owner and member links short.

| Entity / store | Purpose | Keys and significant attributes |
| --- | --- | --- |
| `User` | Registered `@itu.edu.tr` users (`FR-01, 48`) | `user_id` (PK), `email` (UK), `password` (never readable), `is_verified`, `is_suspended`, `hide_location_badges` |
| `EmailVerification` | Expiring verification links (`FR-02`) | `verification_id` (PK), `user_id` (FK), `expires_at` |
| `UserRole` | Roles scoped to a community or club (`FR-04, 47`) | `user_role_id` (PK), `user_id` (FK), `role_type`, `community_id` (FK?), `club_id` (FK?) |
| `UserSession` | Session expiry and revocation (`NFR-02, FR-43`) | `session_id` (PK), `user_id` (FK), `expires_at`, `revoked_at` |
| `Term`, `Course`, `CourseSection` | Uploaded catalog (`FR-06, 44`) | `term_id` (PK); `course_id` (PK), `term_id` (FK), `code`; `section_id` (PK), `course_id` (FK), `instructor` |
| `CourseDemand` | Want-to-take choices (`FR-07, 08`) | (`user_id`, `course_id`) PK/FK, `preferred_section_id` (FK?) |
| `Community`, `CommunityMember` | Course and petition communities (`FR-09, 17`) | `community_id` (PK), `course_id` (FK?), `source_petition_id` (FK?); (`community_id`, `user_id`) PK/FK |
| `Announcement`, `Thread`, `Comment` | Posts (`FR-10–12, 21`) | `announcement_id` (PK), `community_id` (FK), `author_id` (FK); `thread_id` (PK), `community_id` (FK?) XOR `group_id` (FK?), `author_id` (FK), `is_removed`; `comment_id` (PK), `thread_id` (FK), `author_id` (FK), `is_removed` |
| `StudyGroup`, `StudyGroupMember`, `StudyGroupRequest` | Groups, invitations, join requests (`FR-18–21`) | `group_id` (PK), `community_id` (FK), `owner_id` (FK), `visibility`; (`group_id`, `user_id`) PK/FK; `request_id` (PK), `group_id` (FK), `user_id` (FK), `request_type`, `status` |
| `Petition`, `PetitionSignature`, `SystemConfig` | Petitions and threshold (`FR-13–17, 46`) | `petition_id` (PK), `creator_id` (FK), `course_id` (FK?), `petition_type`, `status`; (`petition_id`, `user_id`) PK/FK; `config_key` (PK), `config_value` |
| `CourseDocument`, `DocumentQA`, `AIUsageLog` | Documents, shared Q&As, AI usage (`FR-22–26, NFR-12`) | `document_id` (PK), `community_id` (FK), `version_num`, `sharing_confirmed`; `qa_id` (PK), `document_id` (FK), `document_version`, `answer_text`, `page_refs`, `ask_count`, `is_stale`, `is_removed`; `log_id` (PK), `user_id` (FK?), `feature`, usage amount, `estimated_cost_usd` |
| `Listing`, `ListingParticipant` | Activity listings (`FR-28, 29`) | `listing_id` (PK), `creator_id` (FK), `capacity`, `status`; (`listing_id`, `user_id`) PK/FK |
| `Club`, `CampusLocation`, `Event` | Clubs, locations, events (`FR-30–32, 45, 47`) | `club_id` (PK); `location_id` (PK), coordinates, `checkin_radius_m`; `event_id` (PK), `club_id` (FK?), `location_id` (FK), start and end time |
| `CheckIn`, `Badge`, `UserBadge` | Check-ins and badges (`FR-33–35, NFR-10`) | `checkin_id` (PK), `user_id` (FK), `location_id` (FK), `is_demo`; `badge_id` (PK), `location_id` (FK?); (`user_id`, `badge_id`) PK/FK |
| `Notification`, `ModerationItem` | Alerts and moderation queue (`FR-36, 40–42`) | `notification_id` (PK), `user_id` (FK), `event_type` (a–g), `is_read`; `mod_item_id` (PK), `target_id`, `community_id` (FK?), `reporter_id` (FK?), `reason`, `status` |
| `DocumentChunk` | Page-tagged document text (`FR-23`) | `chunk_id` (PK), `document_id` (FK), `document_version`, `page_number` |

**Relationships & Business Rules:**
- **Cardinalities:** `User` `1:0..*` `UserRole`, `UserSession`, `EmailVerification`, `Notification`, `AIUsageLog`; `User` `1:0..*` as author, creator, owner or member of `Announcement`, `Thread`, `Comment`, `Petition`, `PetitionSignature`, `StudyGroup`, `StudyGroupMember`, `StudyGroupRequest`, `CommunityMember`, `CourseDemand`, `CourseDocument`, `Listing`, `ListingParticipant`, `Event`, `CheckIn`, `UserBadge`; `Term` `1:0..*` `Course` `1:1..*` `CourseSection` and `1:0..*` `CourseDemand`; `Course` `0..1` `Community`; `Community` `1:0..*` `CommunityMember`, `Announcement`, `StudyGroup`, `CourseDocument`, `Thread`; `StudyGroup` `1:1..*` `StudyGroupMember`, `1:0..*` `StudyGroupRequest`, `0..*` `Thread` (XOR `community_id`/`group_id`); `Thread` `1:0..*` `Comment`; `Petition` `1:0..*` `PetitionSignature` and `0..1:0..1` `Community` (`source_petition_id`); `CourseDocument` `1:0..*` `DocumentQA` and `1:1..*` `DocumentChunk`; `Listing` `1:0..*` `ListingParticipant`; `Club` `0..1:0..*` `Event`; `CampusLocation` `1:0..*` `Event`, `CheckIn`, `0..1:0..1` `Badge`; `Badge` `1:0..*` `UserBadge`.
- **Privacy & Security (`NFR-02, 10, FR-43`):** `CheckIn` keeps only `location_id`, time and `is_demo`, never the device position. Passwords are never kept in readable form; suspension sets `UserSession.revoked_at`.
- **Integrity Rules (`FR-17, 24–26, 45, 46, NFR-12`):** PDF replacement increments `version_num` and marks prior `DocumentQA.is_stale = true`; mod removal sets `is_removed = true` (no reuse). Reaching `SystemConfig` threshold creates `Community` + `CommunityMember`s; upcoming `Event`s block location deletion.

### 5.2 Important Data Considerations

| Interface or data exchange | Format or mechanism | Reason for choice | Validation or compatibility constraints |
| --- | --- | --- | --- |
| Web/mobile ↔ server | JSON over HTTPS | One format for web, mobile and the mock server | Server checks each request's role (`NFR-01`); p95 <500 ms at 50 users (`NFR-03`) |
| Comment refresh (`FR-12`) | Asynchronous (Ajax) requests for newer comments every 5–10 s | Simpler than a push connection | Members only; ≤10 s delay |
| Course PDF upload (`FR-22, 26`) | PDF file upload; text split into page-tagged passages | Answers cite slides/pages (`FR-23`) | ≤20 MB, sharing confirmed; replacement marks Q&As as earlier version |
| Course list import (`FR-44`) | UTF-8 CSV file | No connection to ITU's student information system | Wrong columns reject the file; invalid rows reported |
| Login and mobile session (`FR-05, 39`) | Expiring session; the phone keeps the user signed in | No second login in the app | Unreadable passwords; 1 d web / 30 d mobile (`NFR-02`) |
| AI service `UT-06` (`FR-15, 23, 41`) | JSON over HTTPS | Answers, petition drafts, content checks | Stored answers checked first (`FR-24`); usage logged, ≤20 USD/month, alert at 80% (`NFR-12`); fallback (`NFR-09`) |
| Email service `UT-07` (`FR-02`) | JSON over HTTPS | Sends verification links | Links expire; outage keeps account unverified (`NFR-09`) |
| Petition PDF & check-in (`FR-16, 33`) | PDF file; location `(lat, lon)` as JSON | Submittable petitions; current position only | PDF shows course, count and signer details; location checked, then discarded (`NFR-10`) |

**Effect on components:** Shared JSON lets screens be built against the mock server before the server is ready; page-tagged passages give answers their slide/page references; checking stored answers first keeps repeated questions fast (`NFR-04`) and within budget (`NFR-12`).

### 5.3 Data Flow Diagrams

#### 5.3.1 Level 0

![Level 0 Data Flow Diagram](dfd_level0.png)

`0. HiveITU Platform` exchanges registration data with `UT-05`; all student activity (courses, communities, petitions, document Q&As, listings, events, check-ins, reports, alerts) with `UT-01`; announcements, documents and moderation with `UT-02`; club events with `UT-03`; and user, course, course document, location, club, threshold and moderation data with `UT-04`. It calls `UT-07` Email service and `UT-06` AI service, and reads the current position from `UT-08` without storing it (`NFR-10`).

#### 5.3.2 Level 1

![Level 1 Data Flow Diagram](dfd_level1.png)

Level 1 decomposes `0. HiveITU Platform` into eight processes and seven data stores: `D1` Users, Roles & Sessions; `D2` Courses & Demand; `D3` Communities & Study Groups; `D4` Petitions & SystemConfig (threshold); `D5` Documents, Q&As & AI usage logs; `D6` Listings, Events, Locations & Badges; `D7` Notifications & Moderation. A `*` marks a copy of an external entity or store, drawn again for readability and labelled with the part its flows use. Processes and their stores: `P1` Accounts & Sessions (`D1`); `P2` Catalog & Demand (`D2`); `P3` Communities & Groups (`D3`); `P4` Collective Petitions (`D4`, reads `D2`); `P5` AI Doc Assistant (`D5`, checks membership in `D3`); `P6` Listings & Events and `P7` Check-Ins & Badges (`D6`); `P8` Notifications, Profiles & Moderation (`D7`, uses `D1`, `D3`, `D5`, `D6`). `P4`, `P5` and `P8` log AI usage in `D5`. `UT-01` creates, joins and leaves listings and views listings, events and the map through `P6`; `UT-02` and `UT-04` upload course PDFs to `P5`. Inter-process flows: `P4→P3`, `P5→P8`, `P3/P4/P6/P7→P8`.

#### 5.3.3 Level 2

![Level 2 DFD — P5 AI Document Assistant](dfd_level2_p5_ai_assistant.png)
*Level 2 — `P5 Serve AI Document Assistant` (`P5.1`–`P5.4`)*

![Level 2 DFD — P4 Collective Petitions](dfd_level2_p4_petitions.png)
*Level 2 — `P4 Run Collective Petitions` (`P4.1`–`P4.5`)*

![Level 2 DFD — P8 Notifications, Profiles and Moderation](dfd_level2_p8_mod_notif.png)
*Level 2 — `P8 Notifications, Profiles & Moderation` (`P8.1`–`P8.4`)*

- **`P5`:** `P5.1` validates `UT-02`/`UT-04` PDFs (≤20 MB, consent), indexes chunks in `D5`, and marks prior `DocumentQA` stale; `P5.2` checks `D3` membership and stored answers in `D5`; `P5.3` queries `UT-06`, logs `D5` AI usage, and returns cited/"not covered" replies; `P5.4` serves ranked Q&As and sends wrong-answer reports to `P8`.
- **`P4`:** `P4.1` checks `D2` courses, calls `UT-06` for drafts, logs `D5` AI usage, and writes `D4`; `P4.2` updates signatures in `D4`; `P4.3` seeds `P3` and alerts `P8`; `P4.4` exports PDFs (`FR-16`); `P4.5` takes the `UT-04` threshold and writes `SystemConfig` in `D4`.
- **`P8`:** `P8.1` auto-checks `P3`/`P6` content via `UT-06` (fail-open, logs `D5`); `P8.2` routes flags and `UT-01`/`P5` reports to `D7`; `P8.3` serves `UT-02`/`UT-04`, marks `D3`/`D6` removed, invalidates `D5` Q&As, updates `D7`, and triggers `P8.4`; `P8.4` dispatches alerts (`a–g`) and serves `D1`/`D3`/`D6`/`D7` profiles/alerts to `UT-01`.

**Balancing:** Every Level 0 flow maps to `P1`–`P8`, and the external entities, stores and processes connected to `P4`, `P5` and `P8` at Level 1 are the same as those of their Level 2 subprocesses.
