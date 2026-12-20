# Project Charter: HiveITU

## 1. Project Purpose and Objectives
HiveITU is a web and mobile application exclusively for Istanbul Technical University (ITU) students that brings the academic and social sides of campus life into one place. Its core feature lets students see the courses offered each term, mark the ones they want to take and see how much demand each course has, so that course demand becomes visible to students and the university. Students who want the same course can gather in course communities, run collective petitions for a quota increase, a new section or opening a course that is not offered, and get help from an AI assistant that answers questions from the course slides. Around this core, the platform offers study groups, social listings, a campus event calendar with a map and a location-based badge game that motivates students to explore the campus, replacing scattered messaging groups with a single trusted, ITU-only platform.

## 2. Stakeholders & Roles
* **Product Owner:** Cemalcan Sağlam
* **Software Engineering Team:**
    * Yusuf Ensar Baştuğ : Backend, Mobile & DevOps Developer / Project Manager
    * Cemalcan Sağlam : Mobile & Frontend Developer / Product Owner
    * Hamza Can : Backend & AI Integration Developer / Scrum Master
    * Furkan Efe Öztürk : Frontend Developer (Web) & UI/UX Designer / Documentation Lead
    * Cenk Halis : Backend, Mobile & DevOps Developer / QA Lead
    * Claude (AI agent) : Documentation drafting, code and test generation, code review support; used by all team members, all output reviewed through pull requests
    * Gemini (AI agent) : Research and brainstorming, documentation drafting, code and test generation support; used by all team members, all output reviewed through pull requests
* **GH Repo/Project URL:** {_Do not fill this field in yet; to be filled after charter approval_}

## 3. Project Scope
### Project domain
Education and campus life. Possible customers are ITU and its units (Student Affairs, faculties and departments) and student clubs. Key users are ITU students (registration restricted to @itu.edu.tr email addresses), community moderators, student club / organization representatives who publish events, and system administrators.
### In-Scope 
* Authentication & Authorization: registration only with an @itu.edu.tr email address and email verification; role-based access for students, community moderators, club/organization representatives and administrators
* Course Catalog & Demand Tracking: courses offered each term, a "want to take" list, per-course demand counts and per-instructor preference counts (no ratings or reviews)
* Course Communities & Collective Petitions: a community page for each course with announcements, discussion threads and auto-refreshing comments; petition campaigns for quota increases or new sections with signature collection, AI-assisted petition drafting and PDF export; students can also propose courses that are not offered, and a community and petition campaign are created once a demand threshold is reached
* Course Study Groups: public or private small groups attached to a course community, with invitations, join requests, owner permissions and group discussion threads
* AI Course Slide Assistant: course slides (PDF) uploaded to a course community are indexed, and an assistant answers students' questions only from these slides with slide/page references (retrieval-augmented generation, no model training); available only to members of that course community
* Social Listings: categorized listings that any user can create (e.g. missing players for pick-up football, board game meetups, team sports) with place, time, capacity and join/leave
* Event Calendar & Campus Map: events published by student clubs and the university, with a calendar view, map pins based on predefined campus locations and a "happening now" filter
* Campus Badge Game: location-based badges earned by checking in at predefined campus locations, plus activity badges (e.g. signing a first petition, joining events); badge collection and an optional leaderboard
* Notifications & User Profiles: an in-app notification center (replies, listing participants, petition updates, earned badges) and user profiles showing badges, communities and listings
* Mobile Application: an Expo (React Native) app covering all user-facing features natively; course features are delivered incrementally, and until a screen is implemented natively it is provided through the mobile-optimized web interface embedded in the app
* Moderation & Admin Panel (web only): content reporting, course data upload (CSV), and user and role management

### Out-of-Scope 
* Real-time chat (instant messaging in the style of WhatsApp)
* File sharing and voice/video calls inside study groups
* Sharing PDF copies of books
* Training or fine-tuning AI models
* Instructor ratings and reviews
* Integration with ITU's official student information system
* Free-form location picking on the map when creating events or listings (predefined campus locations are used instead)
* Continuous or background location tracking and storing users' location history (the badge game checks location only at the moment of a check-in)
* Detection of GPS spoofing in the badge game
* Push notifications
* Publishing the mobile app to app stores
* Offline mode
* Payment processing

## 4. Technology Stack

### Backend Stack
* Python
* FastAPI
* SQLAlchemy & Alembic
* Pydantic
* JWT-based authentication
* MySQL 8
* Brevo (transactional email for verification)
* pytest
* Docker
* Railway
* GitHub Actions

### Frontend Stack
* Web: React with TypeScript (Vite)
* Web: MUI (Material UI)
* Web: TanStack Query
* Web: Leaflet with OpenStreetMap
* Web: FullCalendar
* Web testing: Vitest, React Testing Library and Playwright
* Mobile: Expo (React Native) with TypeScript
* Mobile: React Navigation, TanStack Query, react-native-maps, expo-location and react-native-webview
* Mobile testing: Jest and React Native Testing Library

### AI Stack
* Anthropic Claude API (Claude Haiku 5.5) as the LLM for the slide assistant, petition drafting and content moderation
* Retrieval-augmented generation pipeline for the slide assistant: PDF text extraction (pypdf), text embeddings with an open-source multilingual sentence-transformers model, and Chroma as the vector store
* AI agents: Claude and Gemini, used for documentation, code and test generation; usage, token cost and human review effort are reported in every pull request

## 5. Project Milestones
| Deliverable                       | Deadline          |
|---                                |---                |
| Project Charter                   | 05.10.2026 23:59  |
| Project Plan                      | 19.10.2026 23:59  |
| Requirement Specification Report  | 02.11.2026 23:59  |
| Requirement Analysis Report       | 23.11.2026 23:59  |
| Software Design Report            | 07.12.2026 23:59  |
| Software Test Report              | 21.12.2026 23:59  |
| Codebase                          | 25.12.2026 23:59  |
| Demo                              | 26.12.2026 23:59  |
| Presentation                      | 28.12.2026 23:59  |
