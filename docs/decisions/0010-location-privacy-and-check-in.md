# ADR-0010: Location Privacy and Check-In — Predefined Locations, Server-Side Radius Check, Position Never Stored

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Check-in and badges implemented in PR #191; demo mode in #190)
- **Related:** WBS-9.1 (#29), WBS-9.2 and 9.3 (#30), WBS-9.4 field test (#38), WBS-8.1 locations (#26), WBS-17.2 (#51); ADR-0001, ADR-0008; risk R-06 of Project Plan v1.2
- **Requirements:** FR-33, FR-34, FR-35, FR-45, FR-48, NFR-01, NFR-07, NFR-10 (Requirements Specification v1.1); out-of-scope list of Project Plan v1.2 §1.1

## Context

- FR-33 (Should): a student checks in at a **campus location** when the device is within that location's **check-in radius**. FR-34 awards a badge for the first check-in at each location and activity badges at fixed numbers of check-ins.
- **NFR-10 (privacy):** the device location is read **only at check-in and never stored**; a check-in stores only which campus location was visited.
- **Out of scope:** free-form location picking, continuous or background tracking, location history and GPS spoofing detection (Project Plan §1.1).
- NFR-01 requires the server, not the app, to enforce every rule. NFR-07 limits a check-in to at most 3 steps.
- Locations are created by administrators with name, category, coordinates and radius (FR-45); 15–25 Ayazağa locations are seeded (#26). Large buildings and indoor GPS make positions inaccurate (risk R-06). The field test (WBS-9.4) tunes the radii.
- FR-35: a demo mode, open only to the team's demo accounts, lets the presenter choose the check-in location.

## Decision

### 1. Locations

Check-in is possible only at **predefined campus locations**. Each location is a point (latitude, longitude) with a **circular check-in radius in metres** (`checkin_radius_m`), set by administrators (FR-45). Radii start generous for large buildings and are adjusted after the field test (WBS-9.4).

### 2. Reading the position (mobile app)

1. The app asks for location permission **only while in use** (no background permission). It reads **one** position only when the student taps "Check in" for a chosen location. Tap location, tap "Check in": two steps (NFR-07).
2. It sends `POST /api/v1/checkins` with `{location_id, latitude, longitude, accuracy_m}` and keeps nothing on the device. If permission is off, the app asks for it and stops (UC-13 E2).

### 3. Verifying on the server

1. The server computes the **Haversine distance** between the sent position and the location's point. It accepts the check-in if the distance is **at most the radius**. Otherwise it refuses with `422 OUTSIDE_CHECKIN_RADIUS` and `details.distance_m`, rounded to 10 m, so the app can show how far away the student is (UC-13 E1).
2. **The position is discarded after this check.** It is not written to the database or to logs (ADR-0008 §2.5 already forbids logging request bodies) and is not passed to other modules or services.
3. A check-in row stores only `user_id`, `location_id`, the time and `is_demo` (Requirements Analysis data model).
4. **Activity badges count distinct locations, not check-ins.** FR-34's "number of check-ins" is read as the number of different locations a student has checked in at, so the next activity badge is earned on the first check-in at a new location. Repeated check-ins at a location already visited are accepted, at most one row per user, location and day, but do not advance any badge. Badges therefore cannot be farmed by repeated taps.
5. Badges are awarded in the same transaction as the check-in. The "badge earned" notification (FR-36 g) is sent after commit (ADR-0009).

### 4. Demo mode (FR-35)

Only accounts marked as **demo accounts** can call the check-in endpoint without a position. The mark is a **flag on the user account set by administrators**, not a list in configuration, so a demo account can be added or removed without a deploy. The server skips the distance check, stores the check-in with `is_demo = true`, and refuses the same request from any other account (`403`). Demo check-ins are kept out of any later statistics.

### 5. Badge visibility

Users can hide their location badges from other users (FR-48). The profile endpoint applies this on the server, not only in the interface (NFR-01).

## Options considered

| Option | For | Against | Result |
|---|---|---|---|
| Check the radius on the device | No position leaves the phone | Anyone can call the API and claim to be inside (NFR-01) | Rejected |
| Store positions for audit or anti-cheat | Could detect suspicious patterns | Violates NFR-10; personal data with no Must use | Rejected |
| Background geofencing (automatic check-in) | No tap needed | Background location permission and tracking are out of scope; battery; privacy | Rejected |
| QR codes placed at locations | No GPS needed; harder to fake | Physical codes at 15–25 places; codes can be photographed and shared; not what FR-33 describes | Rejected |
| Polygon areas per building | Precise for irregular buildings | Complex admin UI (FR-45 asks for coordinates and a radius); indoor GPS error dominates anyway | Rejected |
| **Predefined points + radius, one position sent at check-in, checked on the server, then discarded** | Meets FR-33 and NFR-10; simple admin data; server-enforced | GPS spoofing is possible (accepted: out of scope); indoor accuracy needs generous radii | **Chosen** |

## Consequences

- **Data model:** a check-in has no latitude or longitude columns, and a review of the stored data (NFR-10 verification) finds none. Locations keep their own coordinates, which describe buildings, not people.
- **Spoofing:** a student with a fake-GPS app can check in from anywhere. This is accepted, because detection is out of scope and badges carry no rewards.
- **Accuracy:** `accuracy_m` is received but not used in the decision in v1. If the field test shows many false refusals indoors, the rule can become "distance minus a capped accuracy ≤ radius" without an API change.
- **Testing:** the distance check is a pure function tested with known coordinate pairs. Endpoint tests confirm that no position is stored and that non-demo accounts cannot use demo mode.

## Answered review questions (Furkan, review of PR #70, 2026-12-07)

1. **Activity badges count distinct locations only** (§3.4). Repeated check-ins at the same place do not count, which prevents farming.
2. **A demo account is marked by a flag that administrators set** (§4), not by a list in configuration.
