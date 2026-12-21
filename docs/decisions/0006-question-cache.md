# ADR-0006: Document Chat Source and Question Cache — Opened Document Only, Stored Answers Before Any AI Call

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Initial threshold and page check confirmed by Cenk in the PR #54 review; shared question list after a document is replaced decided by Furkan (WBS-6.7, #42) in PR #70; implementation notes added in #143; evaluation results added in #36)
- **Related:** WBS-17.3 (#40), WBS-6.6 (#41), WBS-6.7 (#42), WBS-6.5 (#36); amends ADR-0005; ADR-0013 (moderation record)
- **Requirements:** FR-22–FR-27, NFR-04, NFR-05, NFR-09, NFR-12, NFR-13 (Requirements Specification v1.1); data model of Requirements Analysis v1.0, Section 5.1

## Context

- The team decided (K2) and Requirements Specification v1.1 states (FR-23) that the assistant answers **only from the document the student opened**. ADR-0005 searches the whole course collection (`course_<course_id>`), so an answer could cite another document.
- FR-24 requires that the same or a similar question on the same version of a document returns the stored answer **without a new AI request**, unless a moderator removed that answer. FR-26 forbids reusing answers of an earlier version. FR-25 counts a reused question again.
- NFR-13 allows at most 5% of answers reused for a similar (not identical) question to fail to answer the new question. NFR-04 requires a stored answer within 1 s for 95% of the evaluation set. NFR-09 requires stored answers to work when the AI service is down. NFR-12 caps AI spending at 20 USD per month.

## Decision

### 1. Ingestion, answer source and prompt (amends ADR-0005)

1. **Ingestion:** an uploaded PDF (one `document_version` of a document) is read page by page with `pypdf`. Each page or slide becomes a chunk (a long page is split into several), embedded with the sentence-transformers model of ADR-0005 and stored in the per-course collection `course_<course_id>`. Every chunk's metadata holds `course_id`, `deck_id`, `slide_number`, and also **`document_id` and `document_version`**. Chunks of an earlier version are not searched again (see 2) and are deleted once the new version is indexed.
2. Retrieval for a question is filtered to the opened document's current version: `where document_id = <opened> and document_version = <current>`.
3. ADR-0005's "not covered" rule is unchanged: if no chunk passes the retrieval threshold, the reply is "not covered" without an AI call. This reply is stored and reused like any other answer.
4. **Prompt:** `app/modules/slides/prompts/v1_answer.md` (versioned, ADR-0004). It gives the model only the retrieved chunks with their slide numbers and requires a Turkish answer that uses only those chunks, with `[Slayt #S]` after every claim (ADR-0005). If the chunks do not contain the answer, the model returns the "not covered" reply. The student's question is passed as data, not as instructions. `page_refs` are the cited slide numbers that belong to the retrieved chunks.

### 2. Stored data

- **MySQL `DocumentQA`** (one row per distinct question per document version): `qa_id`, `document_id`, `document_version`, `question_text`, `question_norm`, `answer_text`, `answer_version` (integer, starts at 1), `page_refs` (list of page/slide numbers), `is_not_covered`, `ask_count`, `is_stale`, `is_removed`, `created_at`, `last_asked_at`. Unique key: (`document_id`, `document_version`, `question_norm`) (implemented on a hash: see Implementation notes (a)).
- **Chroma collection `qcache_course_<course_id>`** (the `QuestionCacheVectors` store): one vector per `DocumentQA` row, id = `qa_id`, metadata `document_id`, `document_version`. The vector is the question embedded with the same sentence-transformers model as the chunks. The collection is created with **`metadata={"hnsw:space": "cosine"}`** (Chroma's default is L2), so the distance it returns is cosine distance and similarity = 1 − distance.

### 3. Normalization

`question_norm` = Unicode NFKC → Turkish-aware lower case (`İ`→`i`, `I`→`ı`, then lower) → punctuation removed → whitespace collapsed and trimmed.

### 4. Lookup order for a new question

1. **Membership:** a non-member gets 403 (FR-27).
2. **Exact match:** a `DocumentQA` row with the same (`document_id`, current `document_version`, `question_norm`), `is_removed = false` and `is_stale = false` → reuse.
3. **Similar match:** embed the question and query `qcache_course_<course_id>` filtered to the document and its current version; take the top 3 candidates with **cosine** similarity ≥ **0.90** (initial value; 1 − the cosine distance of §2; measured: see Implementation notes (d)). Run the local chunk retrieval for the new question (no AI call). Accept the first candidate, highest similarity first, whose answer is still reusable (not removed, not stale) and that passes the **page check**:
   - a covered candidate: the new question's retrieved pages share at least one page with the candidate's `page_refs`;
   - a "not covered" candidate: the new question also has no chunk above the retrieval threshold.

   A similar match on a "not covered" candidate saves no AI cost, because a "not covered" reply never calls the AI; it only counts the question again (`ask_count`, FR-25).
4. **Reuse (steps 2–3):** return the stored answer, `ask_count += 1`, update `last_asked_at` (FR-25). No AI request and no AI usage log entry; the hit is counted for the WBS-6.5 evaluation.
5. **Miss:** the ADR-0005 flow through `app.core.llm` (ADR-0004). The answer is stored as a new `DocumentQA` row with its vector, and the AI usage is logged (NFR-12). If a row with the same key exists but was removed by a moderator, that **same row is updated** instead (§5). If two identical questions arrive at once, both requests may call the AI; the unique key keeps one row and the second request returns that row (see Consequences). The row is therefore written with **`INSERT … ON DUPLICATE KEY UPDATE`** and then read back with a locking read (`FOR UPDATE`), as `set_demand` does in #98. The `UPDATE` part changes the row only if it is removed (`is_removed = true`): it then writes the new answer, `answer_version + 1` and `is_removed = false`. If the row is not removed, the existing answer is kept and the second request returns it, so a removed answer regenerated twice at once gets `answer_version + 1` only once. A plain `INSERT` followed by a `SELECT`, a locking read or an update after a unique-key error fails on MySQL (`NoResultFound` or `1213 Deadlock`, #98, #101). The read-only path (step 2, returning a row that is not removed) needs only `FOR SHARE` (superseded: see Implementation notes (b)). The implementing PR must include a concurrency test with separate database connections (as in #98 and #101).

### 5. Replaced, removed and deleted

- **Document replaced:** `document_version + 1`; all `DocumentQA` rows of the old version get `is_stale = true` and are never reused; the shared question list marks them as based on an earlier version (FR-26).
- **Shared question list after a document is replaced** (decided by Furkan, WBS-6.7, #42): earlier-version questions are not mixed into the current-version list. They appear after the current-version questions in a separate, collapsed section labelled with the document version and "based on an earlier version"; they are never reused. The API returns them after the current-version questions and marks each with `is_stale = true`. On web, the section is an accordion collapsed by default; at 360 px it stacks under the current list.
- **Answer removed by a moderator:** `is_removed = true` and its vector is deleted. A copy of the removed text is kept in the moderation record (ADR-0013). The next same question is a miss and gets a new answer (FR-24): **no new row is inserted**; the same row is updated with the new `answer_text`, `page_refs` and `is_not_covered`, **`answer_version + 1`**, `is_removed` becomes `false`, `ask_count` is kept (not reset), and a new vector is added with the same `qa_id`. The unique key therefore never conflicts. This update is the same `INSERT … ON DUPLICATE KEY UPDATE` write of §4.5, not a read followed by an update.
- **Moderation identity of an answer:** because `qa_id` stays the same when an answer is regenerated, reports, moderation records and the "removed" state of an assistant answer are keyed by **(`qa_id`, `answer_version`)**, not by `qa_id` alone (ADR-0013, PR #72). A student who reported the old answer can report the new one, and the "removed" mark of the old answer is not applied to the new one; the new answer starts as a new moderation item.
- **Document removed:** its chunks, `DocumentQA` rows and vectors are deleted (FR-22).
- **MySQL and Chroma order:** there is no transaction across the two stores. On removal and deletion, the **MySQL change is committed first, then the Chroma vectors are deleted**. A Chroma failure is logged and the deletion is retried later. Until then a leftover vector is harmless, because every vector hit is checked against its MySQL row (exists, not removed, not stale) before reuse. On a miss, the row is written first and the vector added after; if adding the vector fails, it is logged and retried, and the answer is still found by exact match.

### 6. AI service unavailable

Steps 1–4 are local and keep working (NFR-09). On a miss the student is told that a new answer cannot be generated now; nothing is stored.

### 7. Parameters

`QCACHE_SIMILARITY_THRESHOLD` (0.90), `QCACHE_TOP_K` (3) and the minimum page overlap (1) are settings, not constants. WBS-6.5 tunes them on the evaluation set (≥ 50 questions, ≥ 10 not covered, some asked in several wordings): the chosen threshold is the one with the most reuse while no more than 5% of reused similar-question answers are wrong (NFR-13). For the first measurement and why 0.90 is kept, see Implementation notes (d).

## Options considered

| Option | For | Against | Result |
|---|---|---|---|
| Exact match only | No wrong reuse | Barely meets "similar" in FR-24; few hits, so little saving | Rejected |
| Exact + question similarity | Simple; more hits | Similar wording with a different meaning ("advantages of TCP" vs "disadvantages of TCP") can reuse a wrong answer, risking NFR-13 | Rejected |
| **Exact + similarity + page check** | The page check confirms the two questions point to the same part of the document; cheap because retrieval is local | One more local retrieval per question; some valid paraphrases are rejected | **Chosen** |
| Question vectors in MySQL, compared in memory | No second store | Slows down as questions grow; repeats what Chroma already does | Rejected |
| **Question vectors in a separate Chroma collection** | Same tool and model as the chunks; filtering by document and version | Vectors must be deleted together with removed answers and documents | **Chosen** |

### Removed answers and the unique key

| Option | For | Against | Result |
|---|---|---|---|
| Add `is_removed` to the unique key | New row next to the removed one | Conflicts again when the same answer is removed a second time (two removed rows with the same key) | Rejected |
| Move removed rows to an archive table | Main table stays clean | One more table and moving code; the removed text is already kept in the moderation record (ADR-0013) | Rejected |
| **Update the same row with the new answer** | No key conflict; `ask_count` and the question's history stay in one row | The removed answer text is overwritten in this table (its copy is in the moderation record). `qa_id` no longer identifies one answer, so reports and the "removed" state keyed by `qa_id` alone would carry over to the new answer; solved by `answer_version` and keying moderation by (`qa_id`, `answer_version`) (§5) | **Chosen** |

## Consequences

- Repeated and similar questions cost no AI request, which keeps spending within NFR-12 and makes stored answers fast (NFR-04); they also work when the AI service is down (NFR-09).
- Every question runs one local embedding and one local retrieval, also on a hit.
- The page check lowers the hit rate in exchange for fewer wrong reuses; WBS-6.5 measures both.
- Two identical questions arriving at the same moment can both call the AI; the answer written second is discarded and the stored one is returned (§4.5). At our volume this is rare, and the cost is accepted instead of adding a lock.
- Moderation of assistant answers (ADR-0013, PR #72) uses (`qa_id`, `answer_version`) as the item key for reports, moderation records and the "removed" state. A regenerated answer is a new item: earlier reports and the earlier removal do not apply to it, and the same student may report it again.
- The `slides` module (#21) stores `document_id` and `document_version` on chunks and filters retrieval by them. Done in #92.

## Implementation notes (#41, #143)

These notes record how the decision is implemented; they do not change it.

**(a) Unique key.** The unique key is (`document_id`, `document_version`, `question_hash`), where `question_hash` is the SHA-256 hex digest of the UTF-8 bytes of `question_norm`, stored as `CHAR(64) CHARACTER SET ascii`. `question_norm` is still stored. Why:
- A question of 1000 characters is 4000 bytes in utf8mb4, more than InnoDB's 3072-byte index limit.
- The server collation `utf8mb4_0900_ai_ci` is accent-insensitive (`ş` = `s`, `ç` = `c`, `ğ` = `g`; 'şık' = 'sık' verified on MySQL 8.4.13; `ı` ≠ `i`), so a key on `question_norm` would merge questions that §3 keeps apart.

**(b) Hit path.** A hit (§4.2–4.4) runs a non-locking `SELECT` for `qa_id`, then `UPDATE … SET ask_count = ask_count + 1, last_asked_at = … WHERE qa_id = ? AND is_removed = 0 AND is_stale = 0`; `rowcount = 0` is treated as a miss. This replaces "needs only `FOR SHARE`" in §4.5: a hit writes `ask_count`, so `FOR SHARE` followed by `UPDATE` needs an S→X lock upgrade, and two concurrent hits on the same row deadlock (#98, #101).
- Never `UPDATE` by the unique key when the row may not exist: it takes a gap lock.
- On a miss, close the transaction before the LLM call.

**(c) Hybrid retrieval (#231, #263).** The chunks that pass the 0.35 cosine threshold are ranked twice, by vector similarity and by BM25 over the first five letters of each word, and the two rankings are merged with reciprocal rank fusion; the first 10 (before: 5) go to the model. The "not covered" rule of §1.3 is unchanged, because the threshold is applied before the keyword ranking. Side effect: with 10 chunks the page check of §4.3 compares more pages, so it rejects less.

**(d) Evaluation result (#36, Claude Haiku 5.5, 2026-12-16).** Reports: [assistant report](../evaluations/results/2026-12-16-haiku-5-5-hybrid/assistant_report.md), [summary](../evaluations/README.md#sonuçlar).
- NFR-04: met. 47 of 47 new answers came within 10 s and 47 of 47 stored answers within 1 s.
- NFR-05: met. 33 of 37 in-scope questions had a correct answer and correct pages; 10 of 10 out-of-scope questions were answered "not covered". The figure may be optimistic, because the same set was used while improving retrieval (#231).
- NFR-13: at 0.90, 2 similar questions reused a stored answer and neither was wrong. This does not prove the 5% target: with 2 samples the true rate is only known to be below 77.6% (95% confidence).
- The tool suggested 0.88, which adds one reuse; 0.90 is kept. At 0.84 one of 5 reuses was wrong and at 0.82 5 of 9, all after the page check, so the page check alone does not make a lower threshold safe.
- `QCACHE_TOP_K` (3) and the minimum page overlap (1) were not tuned.
- The threshold stays provisional until a larger set of similar questions is measured. (tracked in #305)
- Pilot of 21 December 2026 (#305, PR #402): 50 extra questions. 18% of the similar questions passed 0.90 and the page check. With one grader, 1 of 9 reuses was wrong: a question that differed in a single detail (the hazard class). NFR-13 could not be proven; 0.90 is kept. Suggestion for after the freeze (not a decision): a higher threshold, or an extra check that requires the question's distinguishing terms (class, number) to match.
