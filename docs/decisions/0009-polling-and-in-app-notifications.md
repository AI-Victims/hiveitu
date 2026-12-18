# ADR-0009: Live Updates by Short Polling with `?since=`, In-App Notifications Only

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Implemented in PR #102 (comment polling) and PR #105 (notifications))
- **Related:** WBS-3.1 (#15), WBS-5.1 (#19), WBS-10.1 (#31), WBS-10.3 (#33), WBS-17.2 (#51); ADR-0003 (embedded web view and bridge), ADR-0008 (envelope, cursor pagination)
- **Requirements:** FR-11, FR-12, FR-21, FR-36, FR-37, NFR-03, NFR-09 (Requirements Specification v1.1); out-of-scope list of Project Plan v1.2 §1.1

## Context

- FR-12: new comments on an open thread must appear **within 10 seconds without reloading**. Study group threads (FR-21) behave the same way. This is the only "live" requirement; real-time chat is out of scope.
- FR-36/37 (Should): an in-app notification for seven kinds of events and a notification center with unread markers. **Push notifications are out of scope** (Project Plan §1.1).
- Must features never depend on notifications: invitations, join requests and removals are visible where they happen. A notification only adds an alert (Requirements Specification, functional requirement notes).
- The system runs as one FastAPI service on a small Railway instance (ADR-0001). NFR-03 requires 500 ms (p95) at 50 concurrent users.
- Course features run inside the mobile app's web view, and notifications and the profile are native screens (ADR-0003).

## Decision

### 1. New comments: short polling with a server-issued `since`

1. While a thread is **visible**, the client calls `GET /api/v1/.../threads/{id}/comments?since=<token>` **every 5 seconds**. It stops when the browser tab is hidden or the app is in the background. When the view becomes visible again, it fetches once immediately and then resumes.
2. The response returns the comments of that thread **created or changed after `since`**, oldest first. This includes edits and "removed by a moderator" placeholders (FR-42). It also returns **`next_since`**, which the client sends on the next call.
3. `since` comes from the **server**, not from the client's clock. It is the `updated_at` and `id` of the last returned row that is older than the settle window (item 5), or the previous `since` if no returned row is that old, encoded like the ADR-0008 cursor. Device clock errors therefore cannot lose comments. The first call (without `since`) returns the latest page and its `next_since`.
4. Every row that can be polled has an indexed `updated_at` (with `id`) that changes on every edit or removal. The same pattern is used for study group threads (FR-21), **also every 5 seconds**, and for any later "live" list. Older comments use the normal cursor pagination of ADR-0008.
5. **Settle window (2 seconds).** `next_since` is moved forward only over rows whose `updated_at` is at least 2 seconds old. A row's `updated_at` and `id` are set when it is written, but it becomes visible only when its transaction commits, so a row written earlier can appear after a row written later. Without the window, `next_since` could pass the earlier row before it is visible and that comment would never be sent. Rows newer than the window are still returned, and they are returned again on the next call. Clients therefore update comments by `id`, and a comment can arrive twice. 2 seconds is enough because creating a comment is a single-insert transaction. The same window applies to every list that uses this pattern.

### 2. Notifications: in-app only, created through the notifications module

1. Notifications are rows in the notifications module's table (`user_id`, `event_type` a–g of FR-36, a target reference, `is_read`, `created_at`). There is no push, email or SMS channel.
2. Other modules create them only through **`app.modules.notifications.public.notify(...)`** (ADR-0001). The call is made **after** the action's own transaction commits. A failure there is logged and does not undo or fail the action, because Must features must not depend on notifications (NFR-09 style degradation).
3. Clients ask for the **unread count every 30 seconds** while the app or tab is in the foreground, and also after navigation. The notification center lists notifications newest first with ADR-0008 pagination and lets the user mark one or all as read (FR-37).
4. In the mobile app, the **native shell** polls the unread count and shows the badge. The embedded web view does not poll notifications; it can ask the shell to refresh through the typed bridge of ADR-0003.

## Options considered

### Delivering new comments

| Option | For | Against | Result |
|---|---|---|---|
| WebSocket | Instant updates; one connection per user | Connection state on the server; scaling and reconnect logic; proxies and the mobile web view need extra care; more than FR-12 (10 s) needs | Rejected |
| Server-Sent Events | Simpler than WebSocket; one-way fits comments | Long-lived connections per open thread on a small instance; reconnect and missed-event handling still needed; no gain over 5 s polling for a 10 s requirement | Rejected |
| Long polling | Lower latency than short polling | Requests held open on a synchronous FastAPI service tie up workers | Rejected |
| **Short polling every 5 s with server-issued `since`** | Plain REST, works everywhere (web, web view, mobile) and with the generated client (ADR-0002); stateless; meets 10 s with margin | Up to 5 s delay; empty responses most of the time | **Chosen** |

### Notification channel

| Option | For | Against | Result |
|---|---|---|---|
| Push notifications (Expo / FCM / APNs) | Reach users outside the app | Out of scope (Project Plan §1.1); device tokens, store accounts and permissions | Rejected |
| Email for each event | No app needed | Brevo free quota (also used by verification, ADR-0007); noisy | Rejected |
| **In-app notification center, polled** | Meets FR-36/37; no external service | User sees alerts only when the app is open | **Chosen** |

### Creating notifications

| Option | For | Against | Result |
|---|---|---|---|
| Same transaction as the action | Never a missing notification | A notification error would fail a Must action | Rejected |
| Event bus or outbox table with a worker | Decoupled, retryable | A worker process and a second deployment unit for a Should feature | Rejected |
| **Direct `notify()` call after commit, errors logged** | Simple; keeps Must actions independent | A crash between commit and `notify()` loses that one alert | **Chosen** |

## Consequences

- **Load estimate:** 50 users each with an open thread give at most 10 comment polls per second, plus at most about 2 unread-count calls per second. Each is a single indexed query that mostly returns nothing, which is well within NFR-03 on one instance. The load test of WBS-14.4 checks this.
- **Indexes:** every pollable table needs an `(parent_id, updated_at, id)` index. Edits and removals must update `updated_at`.
- **Clients** must stop polling in hidden tabs or in the background (battery, data, server load). They keep `next_since` per thread and update comments by `id`, because a comment newer than the settle window (§1.5) is returned again on the next call. On web this rule is implemented in the thread screens of #16 (course community) and #20 (study groups).
- **Notifications:** a lost notification is possible but rare and harmless by design. Each event type a–g has exactly one `notify()` call site, which the module tests check (FR-36 acceptance).
- **If the 10 s requirement ever tightens**, SSE can be added for comments only, without changing the REST endpoints.

## Answered review questions (Furkan, review of PR #70, 2026-12-07)

1. **5 s for comments and 30 s for the unread count are accepted.** Both meet FR-12 (at most 10 s).
2. **Study group threads (FR-21) poll at the same 5 s** as course threads (§1.4).
