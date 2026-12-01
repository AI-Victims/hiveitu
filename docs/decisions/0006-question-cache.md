# ADR-0006: Document Chat Source and Question Cache — Opened Document Only, Stored Answers Before Any AI Call

- **Status:** Proposed (to be reviewed with Cenk and in the WBS-17.4 design review)
- **Related:** WBS-17.3 (#40), WBS-6.6 (#41), WBS-6.7 (#42), WBS-6.5 (#36); amends ADR-0005
- **Requirements:** FR-22–FR-27, NFR-04, NFR-05, NFR-09, NFR-12, NFR-13 (Requirements Specification v1.1); data model of Requirements Analysis v1.0, Section 5.1

## Context

- The team decided (K2) and Requirements Specification v1.1 states (FR-23) that the assistant answers **only from the document the student opened**. ADR-0005 searches the whole course collection (`course_<course_id>`), so an answer could cite another document.
- FR-24 requires that the same or a similar question on the same version of a document returns the stored answer **without a new AI request**, unless a moderator removed that answer. FR-26 forbids reusing answers of an earlier version. FR-25 counts a reused question again.
- NFR-13 allows at most 5% of answers reused for a similar (not identical) question to fail to answer the new question. NFR-04 requires a stored answer within 1 s for 95% of the evaluation set. NFR-09 requires stored answers to work when the AI service is down. NFR-12 caps AI spending at 20 USD per month.

## Decision

### 1. Answer source (amends ADR-0005)

1. Every chunk in Chroma also stores `document_id` and `document_version` in its metadata (in addition to `course_id`, `deck_id`, `slide_number`). The per-course collection of ADR-0005 stays.
2. Retrieval for a question is filtered to the opened document's current version: `where document_id = <opened> and document_version = <current>`.
3. ADR-0005's "not covered" rule is unchanged: if no chunk passes the retrieval threshold, the reply is "not covered" without an AI call. This reply is stored and reused like any other answer.

### 2. Stored data

- **MySQL `DocumentQA`** (one row per distinct question per document version): `qa_id`, `document_id`, `document_version`, `question_text`, `question_norm`, `answer_text`, `page_refs` (list of page/slide numbers), `is_not_covered`, `ask_count`, `is_stale`, `is_removed`, `created_at`, `last_asked_at`. Unique key: (`document_id`, `document_version`, `question_norm`).
- **Chroma collection `qcache_course_<course_id>`** (the `QuestionCacheVectors` store): one vector per `DocumentQA` row, id = `qa_id`, metadata `document_id`, `document_version`. The vector is the question embedded with the same sentence-transformers model as the chunks.

### 3. Normalization

`question_norm` = Unicode NFKC → Turkish-aware lower case (`İ`→`i`, `I`→`ı`, then lower) → punctuation removed → whitespace collapsed and trimmed.

### 4. Lookup order for a new question

1. **Membership:** a non-member gets 403 (FR-27).
2. **Exact match:** a `DocumentQA` row with the same (`document_id`, current `document_version`, `question_norm`), `is_removed = false` and `is_stale = false` → reuse.
3. **Similar match:** embed the question and query `qcache_course_<course_id>` filtered to the document and its current version; take the top 3 candidates with cosine similarity ≥ **0.90** (initial value). Run the local chunk retrieval for the new question (no AI call). Accept the first candidate, highest similarity first, whose answer is still reusable (not removed, not stale) and that passes the **page check**:
   - a covered candidate: the new question's retrieved pages share at least one page with the candidate's `page_refs`;
   - a "not covered" candidate: the new question also has no chunk above the retrieval threshold.
4. **Reuse (steps 2–3):** return the stored answer, `ask_count += 1`, update `last_asked_at` (FR-25). No AI request and no AI usage log entry; the hit is counted for the WBS-6.5 evaluation.
5. **Miss:** the ADR-0005 flow through `app.core.llm` (ADR-0004). The answer is stored as a new `DocumentQA` row with its vector, and the AI usage is logged (NFR-12). If two identical questions arrive at once, the unique key keeps one row and the second request returns it.

### 5. Replaced, removed and deleted

- **Document replaced:** `version_num + 1`; all `DocumentQA` rows of the old version get `is_stale = true` and are never reused; the shared question list marks them as based on an earlier version (FR-26).
- **Answer removed by a moderator:** `is_removed = true` and its vector is deleted; the next same question gets a new answer (FR-24).
- **Document removed:** its chunks, `DocumentQA` rows and vectors are deleted (FR-22).

### 6. AI service unavailable

Steps 1–4 are local and keep working (NFR-09). On a miss the student is told that a new answer cannot be generated now; nothing is stored.

### 7. Parameters

`QCACHE_SIMILARITY_THRESHOLD` (0.90), `QCACHE_TOP_K` (3) and the minimum page overlap (1) are settings, not constants. WBS-6.5 tunes them on the evaluation set (≥ 50 questions, ≥ 10 not covered, some asked in several wordings): the chosen threshold is the one with the most reuse while no more than 5% of reused similar-question answers are wrong (NFR-13).

## Options considered

| Option | For | Against | Result |
|---|---|---|---|
| Exact match only | No wrong reuse | Barely meets "similar" in FR-24; few hits, so little saving | Rejected |
| Exact + question similarity | Simple; more hits | Similar wording with a different meaning ("advantages of TCP" vs "disadvantages of TCP") can reuse a wrong answer, risking NFR-13 | Rejected |
| **Exact + similarity + page check** | The page check confirms the two questions point to the same part of the document; cheap because retrieval is local | One more local retrieval per question; some valid paraphrases are rejected | **Chosen** |
| Question vectors in MySQL, compared in memory | No second store | Slows down as questions grow; repeats what Chroma already does | Rejected |
| **Question vectors in a separate Chroma collection** | Same tool and model as the chunks; filtering by document and version | Vectors must be deleted together with removed answers and documents | **Chosen** |

## Consequences

- Repeated and similar questions cost no AI request, which keeps spending within NFR-12 and makes stored answers fast (NFR-04); they also work when the AI service is down (NFR-09).
- Every question runs one local embedding and one local retrieval, also on a hit.
- The page check lowers the hit rate in exchange for fewer wrong reuses; WBS-6.5 measures both.
- The `slides` module (#21) must store `document_id` and `document_version` on chunks and filter retrieval by them; #21 is updated accordingly.

## Open points

- With Furkan (WBS-6.7, #42): after a document is replaced, are earlier-version questions listed after the current ones or in a separate section?
- With Cenk: confirm the initial threshold and the page check before WBS-6.6 (#41) starts.
