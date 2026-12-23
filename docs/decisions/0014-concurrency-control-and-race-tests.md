# ADR-0014: Concurrency Control on MySQL and Race Tests

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Written from merged code on 2026-12-11)
- **Related:**
  - **Work items:** WBS-17.2 (#51); the issues and PRs named in *Context*.
  - **ADRs:**
    - ADR-0001 (modular monolith, MySQL 8).
    - ADR-0006 (MySQL and Chroma order).
    - ADR-0007 (refresh token rotation).
    - ADR-0009 (notifications after commit).
    - ADR-0012 (one API instance on Railway).
    - ADR-0013 (claiming work with a conditional update).
- **Requirements:** FR-12 (comments), FR-14 (one signature per student), FR-17 (community when a petition reaches the threshold), FR-44 (course CSV), NFR-03 (500 ms p95 at 50 concurrent users) (Requirements Specification v1.1)

## Context

- **Many write paths are "read, check, write":**
  - counters (petition signatures);
  - single-use values (refresh tokens, handoff codes, invitations, join requests);
  - "create if missing" rows (a course's community, a student's course demand);
  - state changes that other requests depend on (study group ownership transfer, thread removal, the current term).
- **Two requests for the same row are normal, not rare.**
  - NFR-03 assumes 50 concurrent users.
  - Students double-click, and mobile clients retry.
  - During a Railway deploy the old and the new container run at the same time for a short while (ADR-0013 §3.5). This is why locks kept in Python memory are not enough.
- **MySQL 8.4 (InnoDB) runs transactions in REPEATABLE READ.**
  - A transaction's first plain `SELECT` fixes its snapshot: a row another transaction commits later is invisible to plain reads. A locking read (`FOR SHARE` / `FOR UPDATE`) reads the latest committed row.
  - An `INSERT` that fails on a unique key still leaves a shared lock on the existing row, even after its savepoint is rolled back.
  - An `INSERT` with a foreign key takes a shared lock on the parent row.
- **Problems found in reviews and follow-ups** (oldest first; fixed unless noted):
  - **#66 / PR #79 (refresh), found when planning #66:** two concurrent refreshes with one token could both get new tokens.
  - **#98 (course demand), M-01 review; same lock problem in #101 (communities):** concurrent "add" requests returned 500. A plain read after a lost insert found no row (`NoResultFound`). A locking read had to upgrade the shared lock left by the failed insert, and two such requests deadlocked (`1213`).
  - **#108 (study group owner):** while ownership was being transferred, a "leave" could read the old owner and leave the group with an owner who was not a member.
  - **#133 (comments):** two comments on one thread deadlocked: each insert held a shared lock on the thread through the foreign key, and each then tried to update the thread. A comment could also be written to a thread being removed.
  - **#134 (study group invitations):** a concurrent accept and decline could both apply, so a declined invitation could still add the student to a private group.
  - **#41 / PR #147 (question cache), M-01 review:** a row lock taken before the slow re-indexing of a replaced document made concurrent cache hits wait for the whole indexing. Fixed in the PR.
  - **Current term (`courses`), M-05 review of this ADR (PR #168):** two admins who switch to different terms at the same time deadlock (`1213`, a 500 for one of them). Each request locks its target term with `FOR UPDATE`, then its `UPDATE … WHERE id != target` waits for the other request's target row. Reproduced on MySQL 8.4 in 3 of 3 runs. Fixed in #178 (PR #180): every term row is locked in id order, so the second switch waits and the last one wins.
- **Race tests caught some bugs and missed others.**
  - A race test that only checks the result can pass by timing luck: the second request may simply have started after the first one committed.
  - #137 and #151 added a check that the second transaction **is actually waiting on the lock**.
  - #136, #138, #149 and #152 added a check that the threads **finished** before their results are read.

## Decision

### 1. Isolation and tools

1. **Isolation stays REPEATABLE READ** (MySQL's default). No transaction runs as `SERIALIZABLE`.
2. **No application-level locks.** There is no Redis, no `GET_LOCK` and no Python lock. Everything is done inside the MySQL transaction with the patterns below.
3. **No version columns as the general rule.** The exception is ADR-0013's `content_version`: there the AI check runs for seconds without holding a lock.

### 2. Patterns

Every write path that another request can race picks one of these patterns, and its race test (Section 4) proves that it works.

1. **Conditional `UPDATE` or `DELETE` with a `rowcount` check**, for single use and for state changes.
   - The `WHERE` clause contains the condition that a sequential request would check first (`used_at IS NULL`, the old token hash, `removed_at IS NULL`, the invitation still exists).
   - `rowcount == 0` means another request won. The service then returns the same error a later sequential request would get.
   - `rowcount` counts **matched** rows (SQLAlchemy's MySQL driver enables `FOUND_ROWS`). An update that leaves the value unchanged (for example `GREATEST`) still counts as 1.
   - Used by: refresh token rotation and handoff claim (`auth`), invitation answers and join requests (`study_groups`), the thread update before a comment (`communities`), signature withdrawal (`petitions`; there the petition lock of Section 2.2 already orders the two requests, and `rowcount` only decides whether the counter goes down), question cache hits and a moderator's answer removal (`slides`, #147). ADR-0013 uses the same pattern for claiming moderation work.
2. **Lock the parent row first** with `SELECT … FOR UPDATE`, then check and write.
   - Use this when the check needs more than one row, or when a counter on the parent changes.
   - Read with `execution_options(populate_existing=True)` so that an object already in the session is refreshed.
   - Used by: petition signatures, withdrawals and the threshold scan (`petitions`), document replacement (`slides`), switching the current term (`courses`; every term row, in id order, #178), study group ownership transfer (`study_groups`).
   - Removing a document (`slides`) takes no lock first. Its `UPDATE` of the document row still waits for a running replacement, so the two do not overlap.
   - Readers that must not run during the change lock the same row with `FOR SHARE`. For example, `leave` and `remove_member` take `FOR SHARE` while an ownership transfer takes `FOR UPDATE`. A question cache miss (`slides`) reads the document row with `FOR SHARE` before it stores the answer, so it is ordered with a replacement (#147).
3. **A unique key as the last guard.** The row is inserted inside a savepoint (`begin_nested()`), and only a duplicate-key error (`1062`) is caught.
   - Used by: memberships, signatures (FR-14), a course's community, the unoffered-course petition code.
   - Registration (`auth`) relies on the unique e-mail key in the same way, but rolls back the whole transaction instead of a savepoint: nothing else was written before the insert.
   - The course CSV import (`courses`) also rolls back the whole import. Only `1062` becomes `409 CATALOG_IMPORT_CONFLICT`; any other integrity error is a bug, so it is re-raised and stays a 500 (#178).
   - After a lost insert, the winner's row is read with **`FOR SHARE`, never `FOR UPDATE`**. Upgrading the shared lock left by the failed insert to an exclusive lock deadlocks when two requests do it at the same time.
4. **One atomic upsert** (`INSERT … ON DUPLICATE KEY UPDATE`) when "add, or change if it exists" must give the same result every time (course demand, #98; storing a question cache answer, #147).
   - This replaces the "insert → duplicate → read → update" path, which failed in both of the ways described for #98 above.
   - MySQL applies the assignments left to right; when one assignment depends on the old value, the order matters.
   - The upsert leaves the row locked exclusively by this transaction. Reading it afterwards with `FOR UPDATE` (as `set_demand` does) therefore upgrades no lock and does not contradict the "never `FOR UPDATE`" rule of Section 2.3.

### 3. Rules for every write path

1. **Lock order: parent first.** If a transaction both writes a parent row and inserts a child that references it, the parent is locked (updated or `FOR UPDATE`) **before** the child insert (#133).
2. **Short locks.** A row that other user-facing requests wait on (reads, cache hits, writes from other students) is not kept locked during slow work: PDF parsing and indexing, AI calls, e-mail. Such work runs before the lock is taken or after the commit (#147 review; ADR-0006 for the MySQL and Chroma order).
   - A lock may be held during slow work only when it queues a second copy of **the same** slow operation and nothing else waits on it. Example: `slides.replace_document` keeps the document row locked during indexing, so two replacements of one document get version numbers one after the other; questions and lists do not lock that row.
3. **Side effects after commit.**
   - Notifications are written only after the caller's commit (ADR-0009 §2.2). `notify` raises an error if the session still has uncommitted work.
   - E-mails are sent after the commit.
   - Chroma vectors are deleted after the MySQL commit (ADR-0006).
4. **A lost race is a normal answer, never a 500.** The loser gets the error a sequential request would get: `409 PETITION_ALREADY_SIGNED`, `404 INVITATION_NOT_FOUND`, `401 INVALID_HANDOFF_CODE`, `409 THREAD_REMOVED`, `409 PETITION_DUPLICATE_COURSE`, `409 CATALOG_IMPORT_CONFLICT`.
5. **No automatic retry on deadlock (`1213`) or lock wait timeout (`1205`).** Either one means the lock order or the lock length is wrong. The code is fixed instead.

### 4. Race tests

1. **Every pattern in Section 2 has a race test on real MySQL.**
   - The test uses two `Session`s on separate connections, each in its own thread (`db_engine`).
   - Tests that use the database fixtures get the `db` marker automatically. They run in CI's backend job (MySQL 8.4 service) and locally with `python scripts/verify.py --db`.
2. **Shape of a race test.** The shape depends on the pattern.
   - **(a) Lock wait** (`FOR UPDATE` / `FOR SHARE`, unique key, upsert):
     1. The first transaction does its write and stops before commit. It is held by a `threading.Event`, a patched function or a `threading.Barrier`.
     2. The second transaction starts. After a short wait the test asserts that it is **still running** (`thread.is_alive()`). This proves that it waits on the lock rather than running later by luck (#137, #151).
     3. The first transaction commits.
   - **(b) Interleaving** (conditional update with `rowcount`, Section 2.1):
     1. The first transaction reads and is stopped before its `UPDATE`, for example by patching a function it calls in between (`new_token` in the refresh and handoff tests).
     2. The second transaction runs to the end and wins.
     3. The first continues; its `UPDATE` matches no row, and it must lose.
   - **In both shapes**, the test then joins the threads with a timeout and asserts that they **finished** (`assert not thread.is_alive(), outcomes`). A stuck thread then fails with a clear message instead of a `KeyError` (#138).
   - Last, the test checks the outcome: one winner, counters equal to row counts, and the loser's error code.
3. **Tests come first** (Test Strategy §4): the race test is committed red before the fix.
4. **Reviewers run a mutation:** remove the lock or the condition and check that the race test turns red.
5. Race tests write to the real database, so they delete their own rows at the end.

### 5. Where the patterns are used (2026-12-13)

| Module | Conditional update + `rowcount` | `FOR UPDATE` / `FOR SHARE` | Unique key + savepoint | Upsert | Race tests |
|---|---|---|---|---|---|
| `auth` | refresh rotation (#79), handoff claim (#149) | — | registration (unique e-mail; full rollback) | — | `test_auth_refresh_reuse.py`, `test_auth_handoff.py`, `test_auth_register_race.py` (#178) |
| `courses` | — | current term: every term row in id order (#178) | CSV import (full rollback; only `1062` becomes `409 CATALOG_IMPORT_CONFLICT`) | demand (#98, #152) | `test_courses_demand.py`; CSV import: `test_courses_csv_import.py` (no threads: another connection commits the same term after the import's snapshot); current term: `test_courses_term_race.py` (#178) |
| `communities` | thread update before a comment (#136) | winner's community after a lost insert (`FOR SHARE`); pinning locks the community `FOR UPDATE`, then the item, and counts the pins with a locking read (`FORCE INDEX`, so other communities' rows stay unlocked) (#424); every path that adds a thread, comment or announcement, or removes a thread or comment, locks the community `FOR SHARE` before its own row; unpinning locks only its own row | community per course, membership | — | `test_communities.py`, `test_communities_comment_races.py`, `test_communities_pin_races.py` (#424) |
| `study_groups` | invitations (#135), join requests, member removal | group row: transfer `FOR UPDATE`, leave/remove `FOR SHARE` (#108) | membership, removals | — | `test_study_groups.py`, `test_study_groups_invitation_race.py`, `test_study_groups_owner.py`, `test_study_groups_notifications.py` |
| `slides` | question cache hits and answer removal (#147) | document row on replace (held during indexing; only queues other replacements); remove takes no lock, its `UPDATE` waits for a running replace; a cache miss reads it `FOR SHARE` before storing (#147) | — | question cache answer (#147) | `test_slides_replace_race.py`, `test_question_cache_race.py` |
| `petitions` | signature withdrawal (`rowcount` under the petition lock) | petition row on sign and withdraw (#157) and in the threshold scan (#153); the threshold row is read `FOR SHARE` on sign, so a lowered threshold and a signature cannot both miss opening the community (#177) | signatures, unoffered-course code | threshold setting (#177) | `test_petitions_concurrency.py`, `test_petitions_threshold_setting.py` (admin threshold against a signature) |
| `users`, `admin` | — | before a role or status change, both users' rows in id order; the acting admin is re-read with a locking read, so two admins cannot remove each other (last-admin rule, #177) | — | — | `test_admin_races.py` (role removal and suspension) |
| `notifications` | — | — | inserts inside a savepoint, after the caller's commit | — | through the modules' tests |
| `locations`, `events` | — | event row `FOR UPDATE OF events_events` only, so the joined location and club rows stay unlocked; creating or moving an event reads its location `FOR SHARE`, removing a location locks it `FOR UPDATE` and checks upcoming events with a locking read (#182) | location code, club name, club representative (a duplicate representative is ignored) | — | `test_events_location_race.py` (both orders; an edit or cancel does not wait for a removal) |
| `badges` | — | check-in reads the location `FOR SHARE`; the user's progress row is the per-user lock (upsert, then `FOR UPDATE`) (#191) | today's check-in and each badge; "does it exist" is asked by inserting, not by a plain read (stale snapshot) or a locking read of a missing row (gap lock) | progress row (#191) | `test_badges_race.py` (two new locations, the same location, check-in against removal in both orders) |
| `moderation` | — | queue row `FOR UPDATE OF moderation_items` in report, remove and dismiss; a report re-checks `removed` after the lock, because its content read used the older snapshot (#186) | one report per user and item (`1062` → `409 ALREADY_REPORTED`) | queue row on the first report, then `FOR UPDATE` (#186) | `test_moderation_races.py` (two first reports, two reports on an existing item, a double report, a report during a removal or a dismissal (#192), two removals send one notice) |

- **`communities`, community first (#424):** a moderation removal changes `moderation_items.state`, and MySQL then also locks the community row through the foreign key; the opposite order gave `1213`.

## Options considered

| Option | Advantages | Disadvantages | Decision |
|---|---|---|---|
| `SERIALIZABLE` for every transaction | One rule, no per-case thinking | Every plain `SELECT` takes shared locks, so reads wait and deadlocks become more frequent (NFR-03). Lost races still need handling. | Rejected |
| Version columns and retries (optimistic) | No locks held | A version column and a retry loop on every table. Users see more "try again" errors. Single-use values still need a conditional update. | Rejected as the general rule; used only where slow work runs without a lock (ADR-0013 `content_version`) |
| Application-level locks (Python locks, Redis, `GET_LOCK`) | Easy to read in code | Python locks do not cross processes, and two containers run during a deploy. Redis is new infrastructure (ADR-0012 cost limits). `GET_LOCK` is easy to leak and is not tied to the transaction. | Rejected |
| Automatic retry on `1213` / `1205` | Hides rare failures from users | Hides lock-order bugs; repeats side effects that cannot safely run twice | Rejected |
| **Per-case row locks, conditional updates, unique keys and upserts, each proved by a race test on MySQL** | Exact behaviour for each operation; nothing outside MySQL; matches how the code is already written | Each new write path needs a decision and a careful review; race tests are slower | **Chosen** |

## Consequences

- **Correct results under concurrency:**
  - Counters equal their rows.
  - Single-use values are used once.
  - A lost race returns a defined 4xx, not a 500 or a duplicate.
- **The rules stay inside each module** (ADR-0001), and no new service is added.
- **Every new write path needs a decision**, and reviewers check:
  - the chosen pattern;
  - the lock order and the lock length;
  - the race test's waiting proof.

  Today `services/api/AGENTS.md` has one line on this topic. Pointing it to this ADR is a separate small change: `AGENTS.md` files are hot files.
- **Race tests are slower than unit tests** (real database, threads, waits) and need MySQL. They run only where MySQL runs: in CI and with `verify.py --db`.
- **Two existing race tests miss the "finished" check of Section 4.2:** `tests/modules/auth/test_auth_refresh_reuse.py` and `tests/modules/study_groups/test_study_groups_invitation_race.py`. Adding it is a separate small test change (#171, outside #51's scope).
- **REPEATABLE READ pitfalls stay.** A plain `SELECT` after a lost race does not see the winner's row. This ADR documents the locking read to use instead.
