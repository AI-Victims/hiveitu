# Software Engineering — Requirements Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Requirements Specification |
| **Project title** | HiveITU |
| **Group name / number** | AI Mağdurları |
| **Group members** | Yusuf Ensar Baştuğ — 150220108, Cemalcan Sağlam — 150220721, Hamza Can — 150220005, Furkan Efe Öztürk — 150230095, Cenk Halis — 150230711 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-11-26 |
| **Document version** | 1.1 |

**Based on:** Project Plan v1.2 (GitHub release `project-plan-v1.2`). Task (`T-##`), deliverable (`D-##`) and WBS (`WBS-#.#`) IDs follow that release.

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-11-08 | First release |
| 1.1 | 2026-11-26 | Revised after review: shortened, and implementation details removed; accuracy targets added (NFR-05, NFR-06, NFR-13); notification events listed once (FR-36); behaviors that appeared only in use cases or scenarios added as requirements (FR-46–FR-48 new); user roles and the assistant's answer source settled; measurable targets for sessions, cost and file size; alternative flows state where they end; use case diagrams show user goals only |

---

## 1. Introduction

HiveITU is a web and mobile application for ITU students. Students mark the courses they want to take and see the demand, discuss courses in communities, collect signatures for quota increases, new sections or unoffered courses, form study groups, and ask questions about course documents that an AI assistant answers only from those documents. Social listings, an event calendar with a campus map, a campus badge game, notifications and profiles complete the platform. Moderators and administrators maintain it, and club representatives publish their clubs' events.

This document states what HiveITU must do and how well. Section 2 lists the functional and non-functional requirements. Section 3 describes the users, short scenarios, user stories for the Project Plan's WBS activities, use case diagrams and detailed use cases. How the system is built is described in the Software Design report, and how it is tested in the Software Test report. Optional-scope features of the Project Plan are not specified here.

---

## 2. System Requirements

### 2.1 Functional Requirements

**Must** and **Should** follow the Project Plan (Sections 1.1 and 5.2): Must features are required for v1.0.0; Should features are dropped first if the schedule slips.

| Requirement ID | Related task ID(s) | Related deliverable ID(s) | Functional requirement (natural language) | Priority | Verification / acceptance condition |
|---|---|---|---|---|---|
| FR-01 | T-01 | D-01, D-02, D-03 | The system shall allow registration only with an `@itu.edu.tr` email address, with one account per address. | Must | Other domains are rejected with a message; an address that is already registered cannot register again. |
| FR-02 | T-01 | D-01, D-02, D-03 | The system shall send a verification link to each new account and refuse login until the link is used; a new link can be sent while the account is unverified. | Must | Login fails before verification and succeeds after it; an expired link is refused; an unverified account can request a new link. |
| FR-03 | T-01 | D-01, D-02, D-03 | The system shall let a verified user log in and log out on web and mobile. | Must | Valid credentials open the home page; invalid ones show an error. |
| FR-04 | T-01 | D-01, D-02, D-03 | The system shall give each user one or more of four roles (student, community moderator, club representative, administrator) and allow each action only to the roles permitted for it. | Must | Each protected action succeeds for permitted roles and is refused for others. |
| FR-05 | T-01, T-11 | D-03 | The mobile app shall keep the user logged in until the session expires (NFR-02) or the user logs out. | Must | After reopening the app, the user is still logged in. |
| FR-06 | T-02 | D-01, D-02 | The system shall show the current term's course catalog (code, name, sections, instructors) and allow search by code or name. | Must | The catalog matches the uploaded course list; search returns matching courses. |
| FR-07 | T-02 | D-01, D-02 | The system shall let a student add a course to and remove it from a "want to take" list, optionally choosing a preferred instructor. | Must | The list and the instructor choice are saved. |
| FR-08 | T-02 | D-01, D-02 | The system shall show each course's demand count and per-instructor preference counts. | Must | After a student changes a choice, the next view of the course shows the new counts. |
| FR-09 | T-03 | D-01, D-02, D-03 | The system shall provide a community for each course in the catalog, and for unoffered courses as in FR-17, that users can join and leave. | Must | Only members see the community's threads, documents and study groups; after leaving, these are hidden. |
| FR-10 | T-03 | D-01, D-02 | The system shall let community moderators, and administrators in any community, publish announcements. | Must | Announcements appear at the top; other users cannot publish them. |
| FR-11 | T-03 | D-01, D-02, D-03 | The system shall let community members create discussion threads and comment on them. | Must | Threads and comments are visible to all members. |
| FR-12 | T-03 | D-01, D-02 | The system shall show new comments on an open thread within 10 seconds, without reloading the page. | Must | A comment written in one browser appears in another within 10 s. |
| FR-13 | T-04 | D-01, D-02 | The system shall let a student create and publish a petition of type quota increase or new section for a catalog course, or of type unoffered course, for which the student enters the course name or code and a reason. | Must | The petition appears in the petition list, and in the course community if the course has one. |
| FR-14 | T-04 | D-01, D-02 | The system shall let a student sign a petition once and withdraw the signature, and show the current signature count. | Must | A second signature is refused; the count changes by one on each sign or withdraw. |
| FR-15 | T-04 | D-01, D-02, D-04 | The system shall, on request, generate a draft petition text that the creator can edit before publishing. | Must | The draft is editable; the published text is the edited one. |
| FR-16 | T-04 | D-01, D-02 | The system shall let every student who has signed a petition view and download it as a PDF in the form of an official petition, filled in with the course, the student's own signing date, name and email, and the signature count, leaving details the system does not hold and the signature blank for handwriting. | Should | The PDF shows the course, the current count and only the requesting signer's details; students who have not signed cannot get it. |
| FR-17 | T-04 | D-01, D-02 | The system shall create a community for an unoffered-course petition when its signatures reach the threshold set by an administrator, with the signers as members. | Must | Reaching the threshold creates the community with the signers as members. |
| FR-18 | T-05 | D-01, D-02 | The system shall let a community member create a public or private study group in that community. | Must | The group appears in the community's group list. |
| FR-19 | T-05 | D-01, D-02 | The system shall let a community member join a public group directly, and request to join a private group, which the owner accepts or rejects from the group page. | Must | Public joining is immediate; private membership starts only after acceptance. |
| FR-20 | T-05 | D-01, D-02 | The system shall let the group owner invite community members and remove members; invited students see their pending invitations on their study groups page and accept or decline them. | Must | An accepted invitation adds the member; a removed member loses access. |
| FR-21 | T-05 | D-01, D-02 | The system shall provide a thread in each study group, public or private, that only its members can read and write. | Must | Non-members cannot see the thread of any group. |
| FR-22 | T-06 | D-01, D-02, D-04 | The system shall let a community's moderators and administrators add, replace and remove course documents (PDF, at most 20 MB); a document is added only after they confirm that it may be shared with the community, and is removed together with its questions and answers. | Must | Without the confirmation, or for another format or a larger file, the document is not added; a removed document and its questions and answers are no longer listed. |
| FR-23 | T-06 | D-01, D-02, D-04 | The system shall let a community member open a course document and ask questions about it, and answer only from that document with slide/page references, or state that the question is not covered. | Must | Answers carry correct references; uncovered questions get the "not covered" message. |
| FR-24 | T-06 | D-01, D-04 | The system shall return the stored answer, without generating a new one, when the same or a similar question was already answered for the same version of the document and that answer was not removed by a moderator. | Must | Repeating a stored question returns the stored answer and records no new AI request; after the answer is removed, a new one is generated. |
| FR-25 | T-06 | D-01, D-02, D-04 | The system shall list the questions asked on each document, with their answers, to the community's members, most asked first; a question answered from a stored answer counts again. | Must | A question asked by one member appears in the list for another; asking it again moves it up. |
| FR-26 | T-06 | D-01, D-02, D-04 | The system shall stop reusing a document's stored answers when the document is replaced, and mark them in the list as based on an earlier version. | Must | After replacement a new answer is generated and old answers are marked. |
| FR-27 | T-06 | D-01, D-02 | The system shall show course documents and the assistant only to members of the course community. | Must | A non-member is refused access. |
| FR-28 | T-07 | D-01, D-02, D-03 | The system shall let a student create a listing with a category (sports, games or other), place, future time and capacity, and let the creator edit or cancel it. | Should | The listing appears and can be filtered by category; a cancelled listing is shown as cancelled. |
| FR-29 | T-07 | D-01, D-02, D-03 | The system shall let students join and leave a listing and refuse joining when it is full. | Should | Joining a full listing is refused; leaving frees a place. |
| FR-30 | T-08 | D-01, D-02, D-03 | The system shall let club representatives (for their own club) and administrators publish, edit and cancel events at a predefined campus location with start and end time. | Should | The event appears in the calendar and on the map; changes and cancellations are shown there. |
| FR-31 | T-08 | D-01, D-02, D-03 | The system shall show events in a calendar view and as pins on a campus map. | Should | Each event appears on its date and at its location. |
| FR-32 | T-08 | D-01, D-02, D-03 | The system shall offer a "happening now" filter that shows only events in progress. | Should | Only events in progress are shown. |
| FR-33 | T-09 | D-01, D-03 | The mobile app shall let a student check in at a campus location when the device is within the location's check-in radius. | Should | Check-in succeeds inside the radius and is refused outside it. |
| FR-34 | T-09 | D-01, D-03 | The system shall award a location badge for the first check-in at each location and activity badges for reaching fixed numbers of check-ins, and show the student's badge collection. | Should | The badge appears in the collection after a qualifying check-in. |
| FR-35 | T-09 | D-03 | The mobile app shall offer a demo mode, open only to the team's demo accounts, in which the presenter chooses the location used for check-in. | Should | In demo mode a chosen location triggers check-in; other accounts cannot use the mode. |
| FR-36 | T-10 | D-01, D-02, D-03 | The system shall create an in-app notification when: (a) someone replies to the user's thread or comment; (b) the user receives a study group invitation, a join request to their group, or a decision on their own request; (c) the user is removed from a study group; (d) an unoffered-course petition the user signed creates its community; (e) a moderator removes the user's content; (f) someone joins or leaves the user's listing, or a listing the user joined is edited or cancelled; (g) the user earns a badge. | Should | Each event creates exactly one notification for the right user. |
| FR-37 | T-10 | D-01, D-02, D-03 | The system shall show a notification center with unread notifications marked and let the user mark them as read. | Should | The unread count drops when notifications are read. |
| FR-38 | T-10 | D-01, D-02, D-03 | The system shall show each user's profile to all users, with their badges, communities and active listings. | Should | The profile shows the user's current badges, communities and listings. |
| FR-39 | T-11 | D-02, D-03 | The mobile app shall open the course features (catalog, communities, petitions, study groups, document assistant) inside the app without a second login. | Must | Each course feature opens inside the app, already logged in. |
| FR-40 | T-12 | D-01, D-02 | The system shall let users report a listing, thread, comment or assistant answer with a reason, and show reports to the community's moderators and administrators (only administrators for listings). | Must | A reported item appears in the right moderation queue. |
| FR-41 | T-12 | D-01, D-02, D-04 | The system shall check new listings, threads and comments automatically and flag likely inappropriate ones for review, leaving them visible until reviewed; if the check is not available, items are published unchecked. | Must | Flagged items appear in the moderation queue; with the AI service unavailable, posting still works. |
| FR-42 | T-12 | D-01, D-02 | The system shall let moderators, and administrators in any community, remove or dismiss reported and flagged items; a removed item is shown as "removed by a moderator". | Must | Removed items are hidden; dismissed items leave the queue. |
| FR-43 | T-12 | D-01, D-02 | The system shall let administrators, on the web only, view users, change their roles and suspend accounts; a suspended user cannot log in and their open sessions end. | Must | A role change applies at the next request; a suspended user's login and open sessions are refused. |
| FR-44 | T-12 | D-01, D-02 | The system shall let administrators upload a term's course list as a CSV file, reject a file without the expected columns, and report rows that fail validation without loading them. | Must | A file with wrong columns is rejected with the expected columns shown; otherwise valid rows are loaded and invalid rows are listed with the reason. |
| FR-45 | T-12 | D-01, D-02 | The system shall let administrators create, edit and remove campus locations (name, category, coordinates, check-in radius); a location with upcoming events cannot be removed. | Should | A new location is available for events and check-ins; removing a location with upcoming events is refused. |
| FR-46 | T-04, T-12 | D-01, D-02 | The system shall let administrators set the signature threshold for unoffered-course petitions. | Must | A petition that reaches the new threshold creates its community (FR-17). |
| FR-47 | T-08, T-12 | D-01, D-02 | The system shall let administrators create clubs and give a user the club representative role for a club. | Should | The representative can publish events for that club only. |
| FR-48 | T-10 | D-01, D-02, D-03 | The system shall let users hide their location badges from other users. | Should | Other users no longer see the hidden badges on the profile. |

**Functional requirement notes:**
- Any `@itu.edu.tr` address can register (students and staff such as teaching assistants); every account starts with the student role. Administrators give the moderator role for a community, the club representative role for a club (FR-47) and the administrator role. Administrators use only the administration and moderation features, on the web.
- Course data comes only from administrator uploads (FR-44); HiveITU is not connected to ITU's student information system. HiveITU shows demand only; it has no course ratings or reviews.
- Members-only community content (FR-09) means threads, documents and study groups; the community's name and announcements are visible to all users.
- Must features never depend on notifications: invitations, join requests and removed content are visible where they occur (FR-19, FR-20, FR-42). Notifications (FR-36) only add an alert. Events have no participant list, so cancelling an event creates no notification.
- When two questions count as "similar" (FR-24) is defined in the Software Design report; FR-24 also applies to "not covered" replies.

### 2.2 Non-functional Requirements

| Requirement ID | Quality attribute | Non-functional requirement (natural language) | Applies to | Verification / measurement |
|---|---|---|---|---|
| NFR-01 | Security | Every access rule shall be enforced by the server for each request, not only hidden in the interface. | FR-04, FR-21, FR-27 | Requests sent directly to the server for each role |
| NFR-02 | Security | Passwords shall never be stored or displayed in readable form; a session shall expire after 1 day on the web and 30 days in the mobile app. | FR-01–FR-05, FR-43 | Data inspection; a session older than the limit is refused |
| NFR-03 | Performance | List and detail pages shall load their data within 500 ms for 95% of requests with 50 concurrent users. | List and detail pages (e.g. FR-06, FR-11, FR-25, FR-31) | Load test on the deployed system |
| NFR-04 | Performance | For 95% of the questions in the evaluation set, the assistant shall return a stored answer within 1 s and a new answer within 10 s. | FR-23, FR-24 | Timing on the evaluation set |
| NFR-05 | Accuracy | At least 80% of the questions in the team's evaluation set shall be answered correctly with the correct slide/page reference. | FR-23 | Team review of the answers to the evaluation set |
| NFR-06 | Accuracy | The automatic content check shall flag at least 80% of the inappropriate items and at most 10% of the acceptable items in a labeled test set of listings, threads and comments. | FR-41 | Run on the labeled test set |
| NFR-07 | Usability | Signing a petition, joining a listing and checking in shall each take at most 3 steps from the feature's main page. | FR-14, FR-29, FR-33 | Steps counted on web and mobile; confirmed in the usability test |
| NFR-08 | Usability | Every web page shall work at a screen width of 360 px without horizontal scrolling, and web and mobile shall use the same colors, fonts and icons. | All user-facing FRs | Manual tests at 360 px and on desktop; visual review |
| NFR-09 | Reliability | If the AI or email service fails, the user shall see a clear message, stored assistant answers shall still be returned and all other features shall keep working. | FR-02, FR-15, FR-23, FR-24, FR-41 | Tests with the external service unavailable |
| NFR-10 | Privacy | The device location shall be read only at check-in and never stored; a check-in stores only which campus location was visited. | FR-33, FR-34 | Review of the stored data |
| NFR-11 | Compatibility | The web application shall work in current Chrome, Firefox and Safari on desktop and mobile; the mobile app on Android and iOS. | Web and mobile applications | Manual tests on each platform |
| NFR-12 | Cost | AI service spending shall stay within 20 USD per month; the team shall be alerted at 80% of the limit, and the usage of every AI request shall be recorded. | FR-15, FR-23, FR-24, FR-41 | Spending report and usage records |
| NFR-13 | Accuracy | At most 5% of the stored answers returned for a similar (not identical) question shall fail to answer the new question. | FR-24 | Team review of reused answers on the evaluation set |

**Non-functional requirement notes / assumptions:**
- A "step" (NFR-07) is one user action that changes the screen: a tap, a click or a form submission.
- The evaluation set (NFR-04, NFR-05, NFR-13) has at least 50 questions on the documents of two courses, at least 10 of them not covered by the documents and some asked in several wordings. The labeled test set (NFR-06) has at least 100 items, at least 30 of them inappropriate. For an uncovered question the correct answer is the "not covered" message. An answer or label counts as correct when two team members agree.
- "Concurrent users" (NFR-03) are simulated users sending requests at the same time.

---

## 3. Use Cases

### 3.1 User Types

| User type ID | User type / actor | Description and responsibilities | Goals / typical actions | Related requirement ID(s) |
|---|---|---|---|---|
| UT-01 | Student | Any registered ITU user; the role every account starts with | Mark courses, join communities, sign petitions, join study groups, ask documents, use listings, events and badges | FR-03, FR-05–FR-09, FR-11–FR-21, FR-23–FR-29, FR-31–FR-34, FR-36–FR-40, FR-48 |
| UT-02 | Community moderator | ITU user who moderates one or more course communities | Publish announcements, add documents, review reports | FR-10, FR-22, FR-40, FR-42 |
| UT-03 | Club representative | ITU user who represents a club | Publish the club's events | FR-30 |
| UT-04 | Administrator | ITU user, for example a staff member, with the administrator role; web only; does not use the student features | Manage users, roles, clubs, courses, locations and the petition threshold; moderate and publish announcements everywhere | FR-04, FR-10, FR-22, FR-30, FR-40–FR-47 |
| UT-05 | Visitor | Person without an account | Register | FR-01, FR-02 |
| UT-06 | AI service (external) | Language model used by HiveITU | Answer document questions, draft petitions, check content | FR-15, FR-23, FR-41 |
| UT-07 | Email service (external) | Sends emails for HiveITU | Deliver verification links | FR-02 |
| UT-08 | Device location (external) | Location service of the student's phone | Report the location at check-in | FR-33 |

**Access or role distinctions:** Moderators act only in their communities and club representatives only for their club. Administrators can act in every community, use the web application only and do not use the student features. External actors (UT-06 to UT-08) never start a use case.

### 3.2 User Scenarios

**SC-01 — Checking demand and starting a petition**  
**Persona:** P-01 — Elif, 2nd-year Computer Engineering student  
**Related requirements:** FR-01–FR-03, FR-06–FR-08, FR-13–FR-16

Elif could not register for a full course last term. She registers, adds the course to her "want to take" list and sees that 87 students want it. She starts a quota petition with an AI-drafted text, collects signatures over two weeks and exports the petition as a PDF for the department.

**SC-02 — Proposing an unoffered course**  
**Persona:** P-02 — Mert, 3rd-year student  
**Related requirements:** FR-13, FR-14, FR-17

Mert starts an unoffered-course petition for a course the department no longer teaches, entering its name and a reason. When enough students sign it, HiveITU opens a community for the course, where the signers continue together.

**SC-03 — Asking a course document before a midterm**  
**Persona:** P-02 — Mert  
**Related requirements:** FR-23–FR-25, FR-27, FR-40

The night before a midterm, Mert opens the week's slides in his course community, reads the questions others already asked and asks his own. The answer cites two slides; when a classmate asks almost the same question later, she gets Mert's stored answer at once. Mert reports an older answer that contradicts the slides.

**SC-04 — Forming a study group**  
**Persona:** P-02 — Mert  
**Related requirements:** FR-09, FR-11, FR-12, FR-18–FR-21

Mert follows a homework thread whose new comments appear while he reads. He creates a private study group, invites two classmates and accepts a third student's join request; the four plan their sessions in the group thread.

**SC-05 — Moderating a community**  
**Persona:** P-03 — Zeynep, community moderator  
**Related requirements:** FR-10, FR-22, FR-24, FR-40–FR-42

Zeynep adds the new lecture slides and announces the homework deadline. In her queue she removes a flagged comment and deletes a reported answer, so the next question gets a new one.

**SC-06 — Publishing a club event**  
**Persona:** P-04 — Can, club representative  
**Related requirements:** FR-30–FR-32

Can publishes his club's Thursday talk at a campus building. Students see it in the calendar and on the map, and on Thursday the "happening now" filter shows it.

**SC-07 — Exploring the campus by phone**  
**Persona:** P-05 — Burak, 1st-year student  
**Related requirements:** FR-05, FR-28, FR-29, FR-33, FR-34, FR-36–FR-39

Burak stays logged in on the mobile app. He checks in at the library and earns a badge, joins an evening football listing and opens his course community inside the app. A notification tells him that the listing time has changed, and his profile shows the new badge.

**SC-08 — Preparing a new term**  
**Persona:** P-06 — Deniz, administrator  
**Related requirements:** FR-43–FR-47

Deniz uploads the term's course list, fixes the three rows the system rejected, adds a new building with its check-in radius, creates a new club and gives moderator and club representative roles.

#### User Stories Linked to the Project Plan

Activities of the same behavior on web and mobile share one user story. Technical activities are listed in the last row.

| Scenario ID | Project Plan WBS activity ID | User story | Related requirement ID(s) |
|---|---|---|---|
| SC-01 | WBS-1.1, 1.2, 1.4, 1.5 | US-01: As a visitor, I want to register with my ITU address, verify it and log in on web or mobile, so that I can use HiveITU with my ITU account. | FR-01–FR-03, FR-05 |
| SC-08 | WBS-1.3 | US-02: As an administrator, I want every action limited to the right roles, so that students cannot perform moderator or administrator actions. | FR-04, FR-43 |
| SC-01 | WBS-2.1, 2.2, 2.3 | US-03: As a student, I want to mark the courses I want and see their demand, so that I know which courses many students want. | FR-06–FR-08 |
| SC-04 | WBS-3.1, 3.2, 3.3 | US-04: As a community member, I want to follow announcements and discussions whose new comments appear while I read, on web or mobile, so that I keep up with the course. | FR-09–FR-12, FR-39 |
| SC-01, SC-02 | WBS-4.1, 4.2, 4.4 | US-05: As a student, I want to create and sign petitions with a drafted text, so that our demand reaches the department. | FR-13–FR-15, FR-17, FR-46 |
| SC-01 | WBS-4.3 | US-06: As a petition signer, I want a PDF of the petition in the official form with my known details filled in, so that I can complete the rest by hand, sign and submit it. | FR-16 |
| SC-04 | WBS-5.1, 5.2 | US-07: As a student, I want public and private study groups with invitations and join requests, so that I study with people I choose. | FR-18–FR-21 |
| SC-05 | WBS-6.2 | US-08: As a moderator, I want to add and replace course documents, so that students can ask about them. | FR-22, FR-26 |
| SC-03 | WBS-6.3, 6.4, 6.6 | US-09: As a student, I want answers from a course document with references, at once if the question was asked before, so that I prepare for exams quickly. | FR-23, FR-24, FR-27 |
| SC-03 | WBS-6.7 | US-10: As a student, I want to see and report the answers others received, so that I learn from them and wrong answers are fixed. | FR-25, FR-40 |
| SC-07 | WBS-7.1, 7.2, 7.3 | US-11: As a student, I want to create and join activity listings, so that I find people for sports and games. | FR-28, FR-29 |
| SC-06 | WBS-8.1, 8.2, 8.3, 8.4 | US-12: As a club representative, I want to publish events at campus locations that students see in a calendar and on a map, so that students find our events. | FR-30–FR-32, FR-45, FR-47 |
| SC-07 | WBS-9.1, 9.2, 9.3 | US-13: As a student, I want to check in at campus locations and collect badges, so that I explore the campus. | FR-33–FR-35 |
| SC-07 | WBS-10.1, 10.2, 10.3 | US-14: As a student, I want notifications and a profile, so that I do not miss what concerns me. | FR-36–FR-38, FR-48 |
| SC-07 | WBS-11.2 | US-15: As a mobile user, I want course features to open inside the app without logging in again, so that I use one app. | FR-39 |
| SC-05 | WBS-12.1 | US-16: As a moderator, I want reported and flagged content collected for me, so that I keep the community clean. | FR-40–FR-42 |
| SC-08 | WBS-12.2, 12.3 | US-17: As an administrator, I want to manage users, roles, clubs, course lists, campus locations and the petition threshold from the web, so that HiveITU is ready for each term. | FR-43–FR-47 |
| — | WBS-6.1, 6.5, 9.4, 11.1, 11.3, 11.4, 13.1–13.5, 14.1–14.8, 15.1–15.6, 16.1–16.4, 17.1–17.4 | Technical activities (prototypes, design, infrastructure, testing, reports, management): no user-facing behavior of their own. | — |

### 3.3 Use Case Diagrams

The diagrams show user goals only; steps inside a use case are described in Section 3.4.

#### 3.3.1 Whole-System Use Case Diagram

![Whole-system use case diagram](uc-whole.png)

**Whole-system diagram notes:** Moderators and club representatives also have the student role and use all student use cases (generalization arrows); only their additional use cases are drawn. Administrators use only the use cases drawn for them. External actors are called by HiveITU during a use case. Every task from T-01 to T-12 is covered (Section 3.4.1).

#### 3.3.2 Functionality-Specific Use Case Diagram — Accounts and Access

![Accounts and access](uc-02.png)

**Functionality covered:** T-01, T-11 / FR-01–FR-05, FR-39 / UC-01, UC-02, UC-17  
**Diagram notes:** Course features in the mobile app use the login of UC-02; no second login is needed (FR-39).

#### 3.3.3 Functionality-Specific Use Case Diagram — Courses and Petitions

![Courses and petitions](uc-03.png)

**Functionality covered:** T-02, T-04 / FR-06–FR-08, FR-13–FR-17, FR-46 / UC-03, UC-05, UC-06  
**Diagram notes:** Drafting with AI (UC-05 A1) extends both kinds of petition; exporting a PDF (UC-05 A3) extends signing a petition.

#### 3.3.4 Functionality-Specific Use Case Diagram — Communities and Study Groups

![Communities and study groups](uc-04.png)

**Functionality covered:** T-03, T-05 / FR-09–FR-12, FR-18–FR-21 / UC-04, UC-07  
**Diagram notes:** Publishing an announcement (UC-04 A1) extends taking part in a community; it is open to the community's moderators and to administrators.

#### 3.3.5 Functionality-Specific Use Case Diagram — AI Course Document Assistant

![AI course document assistant](uc-05.png)

**Functionality covered:** T-06 / FR-22–FR-27 / UC-08, UC-09  
**Diagram notes:** Reporting a wrong answer (UC-08 A3) extends asking a document; the report is handled in UC-15.

#### 3.3.6 Functionality-Specific Use Case Diagram — Listings, Events and Badges

![Listings, events and badges](uc-06.png)

**Functionality covered:** T-07, T-08, T-09 / FR-28–FR-35, FR-47 / UC-10–UC-13  
**Diagram notes:** All use cases in this diagram are Should features.

#### 3.3.7 Functionality-Specific Use Case Diagram — Notifications, Moderation and Administration

![Notifications, moderation and administration](uc-07.png)

**Functionality covered:** T-10, T-12 / FR-36–FR-38, FR-40–FR-48 / UC-14–UC-16  
**Diagram notes:** The automatic content check runs when a listing, thread or comment is posted (UC-04, UC-10) and calls the AI service; flagged items are handled in UC-15. Administration is web only.

### 3.4 Use Cases

#### 3.4.1 Use Case Coverage Matrix

| Project Plan task ID | Functional requirement ID(s) | Use case ID(s) | Scenario ID(s) |
|---|---|---|---|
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
| T-13 to T-17 | — | — (technical tasks with no user-facing behavior; see the last row of the user story table) | — |


#### 3.4.2 UC-01 — Register and Verify Account

| Field | Description |
|---|---|
| **Use case ID** | UC-01 |
| **Use case name** | Register and verify account |
| **Goal / Purpose** | A visitor gets an account tied to a verified ITU address. |
| **Actor(s)** | UT-05 — Visitor; UT-07 — Email service |
| **Related Project Plan task(s)** | T-01 |
| **Related functional requirement(s)** | FR-01, FR-02 |

**Pre-condition(s):**
The visitor has an `@itu.edu.tr` mailbox.

**Main success flow:**

1. **Actor:** Enters name, `@itu.edu.tr` address and password.
2. **System:** Creates an unverified student account and sends a verification link.
3. **Actor:** Opens the link.
4. **System:** Marks the account as verified and shows the login page.

**Alternative flows:**

- **A1 — Address already registered (branches from step 2):**
  1. The system offers to log in or, if the account is unverified, to resend the link.
  2. The use case ends, or continues at step 2 with a new link.
- **A2 — Link expired (branches from step 3):**
  1. The system sends a new link.
  2. Continues at step 3.

**Exception / error flows (if applicable):**

- **E1 — Not an ITU address (occurs at step 1):** The system rejects the address and keeps the other fields; the flow returns to step 1.
- **E2 — Email service unavailable (occurs at step 2):** The account is created unverified and the system offers to resend the link later; the use case ends.

**Post-condition(s):**
A verified account with the student role exists.

#### 3.4.3 UC-02 — Log In

| Field | Description |
|---|---|
| **Use case ID** | UC-02 |
| **Use case name** | Log in |
| **Goal / Purpose** | A user reaches the features of their roles on web or mobile. |
| **Actor(s)** | UT-01 — Student (and every other role; administrators on the web only) |
| **Related Project Plan task(s)** | T-01, T-11 |
| **Related functional requirement(s)** | FR-03, FR-04, FR-05, FR-43 |

**Pre-condition(s):**
The user has an account.

**Main success flow:**

1. **Actor:** Enters email address and password.
2. **System:** Checks them and opens the home page with the features of the user's roles.

**Alternative flows:**

- **A1 — Still logged in on mobile (branches before step 1):**
  1. The app opens the home page directly.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Wrong credentials or unverified account (occurs at step 2):** The system shows an error (and offers a new verification link if unverified); the flow returns to step 1.
- **E2 — Suspended account (occurs at step 2):** Login is refused; the use case ends.

**Post-condition(s):**
The user is logged in and sees only the actions of their roles.

#### 3.4.4 UC-03 — Mark Wanted Courses and View Demand

| Field | Description |
|---|---|
| **Use case ID** | UC-03 |
| **Use case name** | Mark wanted courses and view demand |
| **Goal / Purpose** | A student records the courses they want and sees how many others want them. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-02 |
| **Related functional requirement(s)** | FR-06, FR-07, FR-08 |

**Pre-condition(s):**
The student is logged in.

**Main success flow:**

1. **Actor:** Searches the catalog and opens a course.
2. **System:** Shows the course with its demand and instructor preference counts.
3. **Actor:** Adds it to the "want to take" list, optionally choosing an instructor.
4. **System:** Saves the choice and updates the counts.

**Alternative flows:**

- **A1 — Remove or change (branches from step 3):**
  1. The course is already in the list; the student removes it or picks another instructor.
  2. Continues at step 4.

**Exception / error flows (if applicable):**

- **E1 — No course list for the term (occurs at step 1):** The system says the list is not available yet; the use case ends.

**Post-condition(s):**
The list and the counts reflect the student's choice.

#### 3.4.5 UC-04 — Take Part in a Course Community

| Field | Description |
|---|---|
| **Use case ID** | UC-04 |
| **Use case name** | Take part in a course community |
| **Goal / Purpose** | Students discuss a course in one place and read moderator announcements. |
| **Actor(s)** | UT-01 — Student; UT-02 — Community moderator; UT-04 — Administrator (announcements) |
| **Related Project Plan task(s)** | T-03 |
| **Related functional requirement(s)** | FR-09, FR-10, FR-11, FR-12, FR-36, FR-41 |

**Pre-condition(s):**
The user is logged in.

**Main success flow:**

1. **Actor:** Opens the course community, joining it if not a member.
2. **System:** Shows its announcements, threads, documents and study groups.
3. **Actor:** Creates a thread or comments on one.
4. **System:** Checks it automatically (FR-41), shows it to all members, notifies the author of the thread or comment replied to (FR-36 a) and shows new comments on open threads (FR-12).

**Alternative flows:**

- **A1 — Announcement (branches from step 3):**
  1. A moderator of the community or an administrator publishes an announcement.
  2. The system shows it at the top; the use case ends.
- **A2 — Leave (branches from step 2):**
  1. The member leaves the community.
  2. Members-only content is hidden; the use case ends.

**Exception / error flows (if applicable):**

- **E1 — Empty text (occurs at step 3):** The thread or comment is not posted and the system asks for text; the flow returns to step 3.

**Post-condition(s):**
The new thread, comment or announcement is visible to all members.

#### 3.4.6 UC-05 — Create and Sign a Petition

| Field | Description |
|---|---|
| **Use case ID** | UC-05 |
| **Use case name** | Create and sign a petition |
| **Goal / Purpose** | Students collect signatures for a quota increase or a new section and take them to the department. |
| **Actor(s)** | UT-01 — Student; UT-06 — AI service |
| **Related Project Plan task(s)** | T-04 |
| **Related functional requirement(s)** | FR-13, FR-14, FR-15, FR-16 |

**Pre-condition(s):**
The student is logged in.

**Main success flow:**

1. **Actor:** Starts a petition for a catalog course and chooses its type.
2. **Actor:** Writes the text and publishes the petition.
3. **System:** Shows it in the petition list and the course community with its signature count.
4. **Actor (any student):** Signs the petition.
5. **System:** Records the signature and updates the count.

**Alternative flows:**

- **A1 — Draft with AI (branches from step 2):**
  1. The creator asks for a drafted text.
  2. The system shows an editable draft.
  3. Continues at step 2.
- **A2 — Withdraw (branches from step 4):**
  1. A signer withdraws the signature.
  2. The count decreases; the use case ends.
- **A3 — Export (branches from step 5):**
  1. A signer views or downloads the petition as an official petition form (PDF) with the course and their signing date, name and email.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Draft not available (occurs at A1 step 2):** The system says the draft cannot be generated; continues at step 2.
- **E2 — Already signed (occurs at step 4):** The system shows the existing signature and offers withdrawal; continues as A2 or ends.

**Post-condition(s):**
The petition is published with a correct signature count.

#### 3.4.7 UC-06 — Propose an Unoffered Course

| Field | Description |
|---|---|
| **Use case ID** | UC-06 |
| **Use case name** | Propose an unoffered course |
| **Goal / Purpose** | Students show demand for a course the department does not offer and get a community for it. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-04 |
| **Related functional requirement(s)** | FR-13, FR-14, FR-17, FR-36, FR-46 |

**Pre-condition(s):**
The student is logged in.

**Main success flow:**

1. **Actor:** Creates an unoffered-course petition, entering the course name or code and a reason, and publishes it (drafting as in UC-05 A1).
2. **System:** Shows it in the petition list with its signature count.
3. **Actor (other students):** Sign it (as in UC-05, steps 4–5).
4. **System:** When the signatures reach the threshold (FR-46), creates a community for the course with the signers as members and notifies them (FR-36 d).

**Alternative flows:**

- **A1 — Withdraw before the threshold (branches from step 3):**
  1. A signer withdraws; the count decreases.
  2. Continues at step 3.
- **A2 — Threshold not reached (branches from step 3):**
  1. The petition stays open in the petition list.
  2. The use case ends without a community.

**Exception / error flows (if applicable):**

- **E1 — No threshold set (occurs at step 4):** No community is created until an administrator sets the threshold; the use case ends.

**Post-condition(s):**
After the threshold, a community for the course exists with the signers as members.

#### 3.4.8 UC-07 — Manage a Study Group

| Field | Description |
|---|---|
| **Use case ID** | UC-07 |
| **Use case name** | Manage a study group |
| **Goal / Purpose** | Students form a study group for a course and talk inside it. |
| **Actor(s)** | UT-01 — Student (owner and members) |
| **Related Project Plan task(s)** | T-05 |
| **Related functional requirement(s)** | FR-18, FR-19, FR-20, FR-21, FR-36 |

**Pre-condition(s):**
The student is a member of the course community.

**Main success flow:**

1. **Actor (owner):** Creates a public or private group.
2. **Actor (owner):** Invites community members.
3. **System:** Shows the invitation on each invited student's study groups page and notifies them (FR-36 b).
4. **Actor (invited student):** Accepts.
5. **System:** Adds the student to the group and its thread.

**Alternative flows:**

- **A1 — Join a public group (branches from step 2):**
  1. A member joins a public group directly.
  2. Continues at step 5.
- **A2 — Request to join a private group (branches from step 2):**
  1. A member sends a request; it appears on the group page for the owner.
  2. The requester is notified of the decision (FR-36 b); if the owner accepts, continues at step 5; if not, the use case ends.
- **A3 — Decline (branches from step 4):**
  1. The invited student declines; the use case ends.
- **A4 — Remove a member (branches from step 5):**
  1. The owner removes a member, who loses access to the thread and is notified (FR-36 c).
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Not a community member (occurs at step 2):** The invitation cannot be sent; the flow returns to step 2.

**Post-condition(s):**
Only the group's members can read and write its thread.

#### 3.4.9 UC-08 — Ask a Course Document

| Field | Description |
|---|---|
| **Use case ID** | UC-08 |
| **Use case name** | Ask a course document |
| **Goal / Purpose** | A student gets an answer from a course document and learns from the questions others asked on it. |
| **Actor(s)** | UT-01 — Student; UT-06 — AI service |
| **Related Project Plan task(s)** | T-06 |
| **Related functional requirement(s)** | FR-23, FR-24, FR-25, FR-27, FR-40 |

**Pre-condition(s):**
The student is logged in and the course has at least one document.

**Main success flow:**

1. **Actor:** Opens a document.
2. **System:** Shows the document and the questions already asked on it, with answers, most asked first.
3. **Actor:** Asks a question.
4. **System:** Answers from the opened document with slide/page references and adds the question to the document's list.

**Alternative flows:**

- **A1 — Asked before (branches from step 4):**
  1. The same or a similar question was answered for the same version of the document, and the answer was not removed.
  2. The system shows the stored answer at once and counts the question again; the use case ends.
- **A2 — Not covered (branches from step 4):**
  1. The document does not cover the question.
  2. The system says so and keeps this reply for the same question (FR-24); the use case ends.
- **A3 — Report a wrong answer (branches from step 2 or 4):**
  1. The student reports an answer with a reason; it goes to the moderators (UC-15).
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Not a member (occurs at step 1):** Access is refused with an offer to join the community; the use case ends.
- **E2 — AI service unavailable (occurs at step 4):** The system says the answer cannot be generated now; stored answers (A1) still work. The use case ends.

**Post-condition(s):**
The student has an answer with references or a "not covered" message; the question is listed for other members.

#### 3.4.10 UC-09 — Add Course Documents

| Field | Description |
|---|---|
| **Use case ID** | UC-09 |
| **Use case name** | Add course documents |
| **Goal / Purpose** | Course documents become available for reading and asking. |
| **Actor(s)** | UT-02 — Community moderator; UT-04 — Administrator |
| **Related Project Plan task(s)** | T-06 |
| **Related functional requirement(s)** | FR-22, FR-26 |

**Pre-condition(s):**
The actor moderates the community or is an administrator.

**Main success flow:**

1. **Actor:** Adds a PDF with a title and confirms that it may be shared with the community.
2. **System:** Makes the document available in the course library.

**Alternative flows:**

- **A1 — Replace a document (branches from step 1):**
  1. The actor uploads a new version of an existing document.
  2. The system stops reusing its stored answers and marks them as based on an earlier version (FR-26); the use case ends.
- **A2 — Remove a document (branches from step 1):**
  1. The actor removes it with its questions and answers; the use case ends.

**Exception / error flows (if applicable):**

- **E1 — No confirmation, not a PDF or larger than 20 MB (occurs at step 1):** The document is not added and the reason is shown; the flow returns to step 1.

**Post-condition(s):**
The document is available to community members.

#### 3.4.11 UC-10 — Create and Join a Listing

| Field | Description |
|---|---|
| **Use case ID** | UC-10 |
| **Use case name** | Create and join a listing |
| **Goal / Purpose** | Students find others for sports and games. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-07 |
| **Related functional requirement(s)** | FR-28, FR-29, FR-36, FR-41 |

**Pre-condition(s):**
The student is logged in.

**Main success flow:**

1. **Actor:** Creates a listing with category, place, future time and capacity.
2. **System:** Checks it automatically (FR-41) and publishes it.
3. **Actor (another student):** Joins it.
4. **System:** Updates the free places and notifies the creator (FR-36 f).

**Alternative flows:**

- **A1 — Leave (branches from step 4):**
  1. A participant leaves; the place is freed and the creator is notified (FR-36 f).
  2. The use case ends.
- **A2 — Edit or cancel (branches from step 2):**
  1. The creator edits or cancels the listing; participants are notified (FR-36 f).
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Listing full (occurs at step 4):** Joining is refused; the use case ends.
- **E2 — Time in the past (occurs at step 2):** The listing is not published; the flow returns to step 1.

**Post-condition(s):**
The listing shows its participants and free places.

#### 3.4.12 UC-11 — Publish an Event

| Field | Description |
|---|---|
| **Use case ID** | UC-11 |
| **Use case name** | Publish an event |
| **Goal / Purpose** | A club or the university announces an event at a campus location. |
| **Actor(s)** | UT-03 — Club representative; UT-04 — Administrator |
| **Related Project Plan task(s)** | T-08 |
| **Related functional requirement(s)** | FR-30 |

**Pre-condition(s):**
The actor represents the club or is an administrator.

**Main success flow:**

1. **Actor:** Enters title, description, start and end time, and chooses a campus location.
2. **System:** Publishes the event in the calendar and on the map.

**Alternative flows:**

- **A1 — Edit or cancel (branches from step 1):**
  1. The actor edits or cancels one of their events; the calendar and map are updated.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — End before start (occurs at step 2):** The event is not published; the flow returns to step 1.

**Post-condition(s):**
The event is visible to all users.

#### 3.4.13 UC-12 — Browse Events

| Field | Description |
|---|---|
| **Use case ID** | UC-12 |
| **Use case name** | Browse events |
| **Goal / Purpose** | A student finds out what is happening on campus and where. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-08 |
| **Related functional requirement(s)** | FR-31, FR-32 |

**Pre-condition(s):**
The student is logged in.

**Main success flow:**

1. **Actor:** Opens the events page.
2. **System:** Shows this week's calendar and the campus map with event pins.
3. **Actor:** Selects an event.
4. **System:** Shows its details and location.

**Alternative flows:**

- **A1 — Happening now (branches from step 2):**
  1. The student turns on the filter; only events in progress are shown.
  2. Continues at step 3.

**Exception / error flows (if applicable):**

- **E1 — No events (occurs at step 2):** The system says there are no events in the period; the use case ends.

**Post-condition(s):**
The student has seen this week's events, or those happening now.

#### 3.4.14 UC-13 — Check In and Earn Badges

| Field | Description |
|---|---|
| **Use case ID** | UC-13 |
| **Use case name** | Check in and earn badges |
| **Goal / Purpose** | A student explores the campus and collects badges. |
| **Actor(s)** | UT-01 — Student; UT-08 — Device location |
| **Related Project Plan task(s)** | T-09 |
| **Related functional requirement(s)** | FR-33, FR-34, FR-35, FR-36 |

**Pre-condition(s):**
The student uses the mobile app.

**Main success flow:**

1. **Actor:** Selects a nearby campus location and checks in.
2. **System:** Confirms that the device is within the location's radius.
3. **System:** Awards any new badges, shows them in the collection and notifies the student (FR-36 g).

**Alternative flows:**

- **A1 — Badge already earned (branches from step 3):**
  1. The location badge was already earned; the check-in counts towards activity badges only.
  2. The use case ends.
- **A2 — Demo mode (branches from step 2):**
  1. The location chosen in demo mode (FR-35) is used instead of the device location.
  2. Continues at step 3.

**Exception / error flows (if applicable):**

- **E1 — Outside the radius (occurs at step 2):** Check-in is refused with the distance shown; the use case ends.
- **E2 — Location not available (occurs at step 2):** The app asks for location access; the use case ends.

**Post-condition(s):**
The visited campus location and any new badges are saved; the device location is not.

#### 3.4.15 UC-14 — View Notifications and Profile

| Field | Description |
|---|---|
| **Use case ID** | UC-14 |
| **Use case name** | View notifications and profile |
| **Goal / Purpose** | A user follows what concerns them and views profiles. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-10 |
| **Related functional requirement(s)** | FR-36, FR-37, FR-38, FR-48 |

**Pre-condition(s):**
The user is logged in.

**Main success flow:**

1. **Actor:** Opens the notification center.
2. **System:** Lists notifications (FR-36), newest first, unread ones marked.
3. **Actor:** Opens a notification.
4. **System:** Marks it as read and shows the related item.

**Alternative flows:**

- **A1 — Mark all as read (branches from step 2):**
  1. All notifications are marked as read; the use case ends.
- **A2 — View a profile (replaces steps 1–4):**
  1. The user opens their own or another user's profile with its badges, communities and listings.
  2. The use case ends.
- **A3 — Hide location badges (branches from A2, on the user's own profile):**
  1. The user hides their location badges; other users no longer see them.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Item no longer available (occurs at step 4):** The system says so; the use case ends.

**Post-condition(s):**
Opened notifications are marked as read.

#### 3.4.16 UC-15 — Report and Moderate Content

| Field | Description |
|---|---|
| **Use case ID** | UC-15 |
| **Use case name** | Report and moderate content |
| **Goal / Purpose** | Inappropriate content and wrong answers are found and removed. |
| **Actor(s)** | UT-01 — Student; UT-02 — Community moderator; UT-04 — Administrator; UT-06 — AI service |
| **Related Project Plan task(s)** | T-12, T-06 |
| **Related functional requirement(s)** | FR-24, FR-36, FR-40, FR-41, FR-42 |

**Pre-condition(s):**
The moderator moderates the item's community, or is an administrator (only administrators handle listings).

**Main success flow:**

1. **Actor (student):** Reports a listing, thread, comment or assistant answer with a reason.
2. **System:** Adds it to the responsible moderation queue.
3. **Actor (moderator):** Opens the item with its reports and removes it.
4. **System:** Shows it as "removed by a moderator" and notifies the author of a removed listing, thread or comment (FR-36 e); a removed assistant answer is not reused, so the next same question gets a new answer (FR-24).

**Alternative flows:**

- **A1 — Automatic flag (replaces steps 1–2):**
  1. A new listing, thread or comment is checked automatically and flagged as likely inappropriate; it stays visible.
  2. Continues at step 3.
- **A2 — Dismiss (branches from step 3):**
  1. The moderator finds the item acceptable and dismisses the report or flag; the item stays visible.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — AI service unavailable (occurs at A1):** The item is published unchecked; reports by users still work. The use case ends.

**Post-condition(s):**
Each reported or flagged item is either removed or dismissed.

#### 3.4.17 UC-16 — Administer Users, Courses and Locations

| Field | Description |
|---|---|
| **Use case ID** | UC-16 |
| **Use case name** | Administer users, courses and locations |
| **Goal / Purpose** | An administrator prepares and maintains course data, campus locations, clubs, users and the petition threshold. |
| **Actor(s)** | UT-04 — Administrator |
| **Related Project Plan task(s)** | T-12, T-02, T-04, T-08 |
| **Related functional requirement(s)** | FR-04, FR-43, FR-44, FR-45, FR-46, FR-47 |

**Pre-condition(s):**
The administrator is logged in on the web.

**Main success flow:**

1. **Actor:** Uploads the term's course list.
2. **System:** Loads valid rows and lists rejected rows with the reason; the use case ends.

**Alternative flows:**

- **A1 — Manage a campus location (replaces steps 1–2):**
  1. The administrator adds, edits or removes a location with its check-in radius; removal is refused if the location has upcoming events.
  2. The use case ends.
- **A2 — Manage clubs (replaces steps 1–2):**
  1. The administrator creates a club and gives a user its club representative role.
  2. The use case ends.
- **A3 — Manage users (replaces steps 1–2):**
  1. The administrator views users and changes their roles, which apply at the user's next request, or suspends an account, which ends its sessions.
  2. The use case ends.
- **A4 — Set the petition threshold (replaces steps 1–2):**
  1. The administrator sets the signature threshold for unoffered-course petitions.
  2. The use case ends.

**Exception / error flows (if applicable):**

- **E1 — Wrong file format (occurs at step 2):** The whole file is rejected with the expected columns; the flow returns to step 1.

**Post-condition(s):**
Courses, locations, clubs, roles and the threshold are as the administrator set them.

#### 3.4.18 UC-17 — Use Course Features in the Mobile App

| Field | Description |
|---|---|
| **Use case ID** | UC-17 |
| **Use case name** | Use course features in the mobile app |
| **Goal / Purpose** | A mobile user reaches the course features without a second login. |
| **Actor(s)** | UT-01 — Student |
| **Related Project Plan task(s)** | T-11 |
| **Related functional requirement(s)** | FR-05, FR-39 |

**Pre-condition(s):**
The student is logged in on the mobile app (UC-02).

**Main success flow:**

1. **Actor:** Selects a course feature.
2. **System:** Opens it inside the app with the same account; the student continues as in UC-03 to UC-09.

**Alternative flows:**

- None.

**Exception / error flows (if applicable):**

- **E1 — No connection (occurs at step 2):** The app offers to retry; the flow returns to step 1.
- **E2 — Session expired (occurs at step 2):** The app asks the student to log in (UC-02); the use case ends.

**Post-condition(s):**
The student uses the course feature with the same account and data as on the web.
