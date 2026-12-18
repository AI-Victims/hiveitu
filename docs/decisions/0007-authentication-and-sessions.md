# ADR-0007: Authentication and Sessions — Short-Lived JWT over Server-Side Sessions, Password-Confirmed Email Verification

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Implemented in PR #65; refresh token reuse detection in PR #79; rate limiting in PR #262)
- **Related:** WBS-1.1–1.3 (#7), WBS-17.2 (#51); follow-ups #66 (refresh token reuse, concurrent refresh, session cleanup; PR #79), #67 (production JWT secret length; merged in PR #78) and #86 (rate limiting); auth handoff of ADR-0003 (T-11) builds on these sessions
- **Requirements:** FR-01–FR-05, FR-43, NFR-01, NFR-02, NFR-09 (Requirements Specification v1.1); UC-01, UC-02

## Context

- Only students with a verified `@itu.edu.tr` address may use the system, one account per address (FR-01, FR-02). The value of the platform rests on this: an account must belong to the person who controls the mailbox.
- NFR-02 fixes the session length: **1 day on the web, 30 days in the mobile app**. FR-05 keeps the mobile user logged in until then.
- FR-43 requires that a role change applies at the next request and that suspending a user ends their **open** sessions immediately. A stateless token alone cannot be withdrawn before it expires.
- NFR-01 requires every access rule to be checked by the server on each request. NFR-02 forbids storing passwords in readable form.
- NFR-09: if the email service (Brevo) fails, registration must still work and the user must see a clear message.
- The team has no budget for paid identity services; new dependencies need approval (AGENTS.md §1.9).

## Decision

### 1. Tokens and sessions

1. **Login opens a server-side session** (`auth_sessions` row) for a client type given in the request: `web` or `mobile`. Its **absolute expiry is fixed at login**: login + 1 day (web) or + 30 days (mobile). Refreshing never extends it.
2. The client receives two tokens:
   - an **access token**: HS256 JWT, valid for 30 minutes, with claims `sub` (user), `sid` (session), `typ: "access"`, `iat`, `exp`. Only HS256 is accepted; `sub`, `sid` and `exp` are required. The signing key (`JWT_SECRET`) is at least 32 bytes; production refuses to start with a shorter key or with the development default (#67).
   - a **refresh token**: 256-bit random string. A new one is issued on every refresh and the previous one stops working (rotation).
3. **On every authenticated request** the server decodes the access token, loads the session and the user from the database and checks, in this order: session exists and is not revoked, the session belongs to the token's user, the user is not suspended, the session version matches (§4), the absolute expiry has not passed. The user's roles are read from the database on the same request.
4. Logout revokes only the current session. Refresh tokens and verification tokens are stored **only as SHA-256 hashes**.
5. **Refresh token reuse (#66, PR #79).** Every replaced refresh token is remembered (its hash and the time it was replaced) for as long as its session exists. The token swap is a single conditional update on the presented token, so of two concurrent refreshes with the same token only one gets new tokens. A replaced token that comes back:
   - **within 30 seconds of its own replacement** gets `401 REFRESH_TOKEN_ROTATED`: no new tokens, but the session stays open (another tab or a network retry won the race);
   - **later** is treated as stolen: the whole session is revoked (`401 SESSION_EXPIRED`) and a warning is logged.

   A token that was never issued gets `401 SESSION_EXPIRED` and closes nothing. Sessions that ended or were revoked more than 30 days ago are deleted together with their used tokens (`delete_finished_sessions`; how often it runs is decided with ADR-0012).

   **Accepted risk:** if an attacker refreshes with a stolen token first and the user's app presents the old token within the 30 seconds, nothing is revoked at that moment; the app logs the user out, and the attacker's session lives on until the old token is presented again after the window or the session expires (1 day on the web, 30 days on mobile).
6. Other modules use only `app.modules.auth.public`: `get_current_user`, `require_roles(*roles)` (any of the listed roles is enough) and `CurrentUser` (ADR-0001).

### 2. Passwords

1. Passwords are hashed with **scrypt from the Python standard library**, N = 2¹⁴, r = 8, p = 5 (OWASP Password Storage Cheat Sheet; 16 MiB per hash), a 16-byte random salt per user and a 32-byte key. The parameters are stored in the hash (`scrypt$n$r$p$salt$hash`), so they can be raised later without breaking older hashes.
2. Before hashing, the password is normalized with **Unicode NFKC**, so Turkish letters typed as one or as two code points on different devices give the same password.
3. Login with an unknown email still runs scrypt against a dummy hash, so the response time does not reveal which addresses have accounts. An unknown address and a wrong password give the same error.

### 3. Registration and email verification

1. The address is normalized to lower case and accepted only if the domain is exactly `itu.edu.tr` and the local part uses only `a-z 0-9 . _ -`. ITU user names contain nothing else.
   - Accented letters are refused because MySQL's default collation ignores accents (`ayşe@` = `ayse@`), so accented variants would collide with real addresses.
   - `+` and `%` are refused because the mail server may deliver addresses such as `ali+1@` to the mailbox of `ali@` (plus addressing, on by default in Microsoft 365). One person could otherwise open many verified accounts and inflate petition signatures, course demand counts and badges, which all assume one student, one account.
2. A new account is created **unverified**, with the student role, and is committed **before** the email is sent. If sending fails, the account stays and a new link can be requested (UC-01 E2, NFR-09).
3. A verification link is valid for 24 hours. Requesting a new one replaces the unused old one. At most one email per account is sent per 60 seconds; a failed send does not start this wait.
   - **Opening an expired link sends a new one automatically** (UC-01 A2): the response is `400 VERIFICATION_LINK_EXPIRED` with `details.new_link_sent` (`false` if the email service is down). No password is asked, as with "resend link". The new link replaces the expired one, so opening the same expired link again is refused as invalid and sends no further email.
4. **Verification requires the account's password** together with the token (`POST /auth/verify-email {token, password}`). Registering an address that belongs to an **unverified** account replaces that account's name and password and continues as a new registration (UC-01 A1); an address of a **verified** account gets `409 EMAIL_ALREADY_REGISTERED`.
5. A link opened again within its lifetime, with the correct password, returns the same success (double clicks, mail link scanners).

### 4. Roles and suspension

1. Roles are stored per user (`user_roles`); a user can have several of the four roles of FR-04. New accounts are students. A stored role the code does not know (for example after rolling back a release that added it) grants nothing and is logged; it does not break the user's requests.
2. Each user has a `session_version`; each session stores the version at login. **Suspending a user increases the version**, so all their open sessions fail at the next request. Lifting the suspension does not bring the old sessions back; the user logs in again.
3. A suspended user gets `403 ACCOUNT_SUSPENDED` on login and on every request.

### 5. Email delivery

Verification emails go through the **Brevo HTTP API** with a 5-second timeout. Without an API key, development and test environments print the email to the console; production treats the send as failed instead of leaking the link to the logs. Tests replace the sender with a fake one (no network).

The email contains only the link, not the name typed at registration, so the registration form cannot be used to deliver arbitrary text to someone else's mailbox in HiveITU's name. Links point to `WEB_BASE_URL`; production refuses to start unless it is an `https` address that is not local, because the link carries the verification token.

## Options considered

### Session model

| Option | For | Against | Result |
|---|---|---|---|
| Stateless JWT only (long-lived) | No database read per request | Cannot end sessions on suspension (FR-43); a role change waits until the token expires; a stolen token lives for 30 days | Rejected |
| Server-side session only (opaque token) | Simplest revocation | Same database reads as the chosen option, plus no standard format for the T-11 handoff and clients | Rejected |
| **Short-lived JWT + server-side session with absolute expiry** | Revocation and role changes are immediate; NFR-02 limits are enforced by the server; the JWT carries the session id for ADR-0003 handoff | Two to three small queries per request; refresh token theft is detected only after a 30-second window (§1.5) | **Chosen** |

### Password hashing

| Option | For | Against | Result |
|---|---|---|---|
| bcrypt / argon2 (`passlib`, `argon2-cffi`) | Widely used; argon2 is the OWASP first choice | New dependency; bcrypt truncates passwords at 72 bytes | Rejected |
| **scrypt (standard library)** | No new dependency; memory-hard; OWASP-listed parameters | ~0.3 s CPU per login or registration on a laptop | **Chosen** |

### Protecting verification against account pre-hijacking

Without a password at verification, an attacker can register a student's address with the attacker's password; the student later uses "resend link", clicks it and verifies an account whose password the attacker knows.

| Option | For | Against | Result |
|---|---|---|---|
| Link only, re-registration refused (409) | Simplest | Pre-hijacking possible; the real owner cannot recover the address | Rejected |
| Link only, re-registration overwrites the password | Owner can recover | An attacker who re-registers after the owner gets the latest link verified with the attacker's password | Rejected |
| **Link + password; re-registration overwrites** | Verifying needs both the mailbox and the current password; the attacker has no mailbox and the owner types their own password | Verification page needs a password field (#8, #9); an attacker can keep resetting an unverified account (nuisance, no takeover) | **Chosen** |

## Consequences

- **Clients (#8, #9, T-11):**
  - The email verification screen asks for the password.
  - On `401` and on `403 ACCOUNT_SUSPENDED` the user is logged out.
  - Refreshes are serialized (one at a time per session), because a rotated refresh token works only once.
  - On `401 REFRESH_TOKEN_ROTATED` the client re-reads its stored refresh token. If it has changed (another tab refreshed), it retries once with the new one; otherwise the user is treated as logged out.
  - Logout needs a valid access token; if it has expired, the client refreshes first or simply deletes its tokens.
- **Each authenticated request reads the session, the user and the roles.** This is acceptable at the project's scale (NFR-03: 50 concurrent users) and can be reduced to one join later.
- **Rate limiting (#86, PR #262):** login, registration, resend-verification and verify-email are rate-limited in `auth/limits.py` before scrypt and e-mail work. Limits: login 10 failed attempts/15 min per e-mail and 50/5 min per IP (a successful login resets the e-mail counter); register 3/hour per e-mail and 20/hour per IP; resend-verification 3/hour per e-mail and 20/hour per IP; verify-email 30/15 min per IP. A rejected request gets `429 TOO_MANY_REQUESTS` with `Retry-After`; existing and unknown addresses are counted alike. The limiter is an in-memory sliding window per API process.
- **Operations:** `EMAIL_FROM` must be a sender verified in Brevo; otherwise every email fails and only a warning is logged. `JWT_SECRET` (at least 32 bytes) and `WEB_BASE_URL` (the web app's `https` address) must be set in production, or the API does not start (#43).
- **Admin panel (T-12):** It must prevent removing the last administrator role. The "administrators on the web only" rule of FR-43 is enforced there.
