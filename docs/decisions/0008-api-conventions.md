# ADR-0008: API Conventions — Versioned REST under `/api/v1`, One Error Envelope, Opaque Cursor Pagination

- **Status:** Proposed (implemented in PR #55, merged; written from that PR, checked by its author Hamza on PR #68, to be reviewed in WBS-17.4 design review 1)
- **Related:** F-02 (#2, PR #55), WBS-17.2 (#51); ADR-0001 (modules), ADR-0002 (OpenAPI contract and shared client); ADR-0009 (polling with `?since=`, planned)
- **Requirements:** NFR-01, NFR-03, NFR-09, NFR-11 (Requirements Specification v1.1); maintainability and usability rows of Project Plan v1.2 §1.4

## Context

- Twelve modules (T-01…T-12) are written in parallel by five members and their AI agents (ADR-0001). Web, mobile and the embedded web view use the same API through one generated TypeScript client (ADR-0002). Without shared rules, every module invents its own error shape and list format, and each client has to handle them one by one.
- FastAPI's default error bodies differ by source: `{"detail": "Not Found"}` (a string) for HTTP errors and `{"detail": [ ... ]}` (a list) for validation errors. Their messages are in English. The UI language is Turkish, and NFR-09 asks for clear messages.
- Validation errors by default echo the submitted value (`input`). For a login or registration request, that value can be a password.
- Lists grow while users read them: comments, threads, listings and notifications get new rows every few seconds (T-03, T-07, T-10). NFR-03 requires list pages to load within 500 ms for 95% of requests at 50 concurrent users.

## Decision

### 1. Base path, format and contract

1. Every endpoint is under **`/api/v1`**. Request and response bodies are JSON with **`snake_case`** English field names. Times are ISO 8601 in UTC.
2. The FastAPI code is the source of the contract (ADR-0002). The operation id is `<tag>_<function name>`; renaming it, removing or renaming a field, changing a type or making a field required is a **breaking change**. A breaking change either updates every client in the same pull request, or adds the new field first and marks the old one deprecated (`api-contract-change` skill). A new major version (`/api/v2`) is not planned within the project.

### 2. Error envelope

1. **Every 4xx and 5xx response** has the same body:

   ```json
   {"error": {"code": "PETITION_ALREADY_SIGNED", "message": "Bu dilekçeyi zaten imzaladınız.", "details": {}}}
   ```

   - `code`: machine-readable, `UPPER_SNAKE_CASE`, stable. Clients branch on it; changing it is a breaking change.
   - `message`: Turkish, safe to show to the user.
   - `details`: an object, empty by default, for structured extra data (for example `details.fields` of a validation error).
2. Modules raise **`AppError`** or a subclass (`BadRequestError` 400, `UnauthorizedError` 401, `ForbiddenError` 403, `NotFoundError` 404, `ConflictError` 409) with their own `code` and `message`. They do not build error responses by hand. Response headers such as `WWW-Authenticate: Bearer` on a 401 are kept.
3. Framework errors are converted to the same envelope. The status codes in the default table (`_HTTP_DEFAULTS`: 400, 401, 403, 404, 405, 409, 413, 415, 422, 429, 500, 503) get a Turkish default message, for example no such route (404) or wrong method (405). Other codes fall back to the English HTTP phrase, with the `HTTPStatus` name as `code` (418 → `IM_A_TEAPOT`). A custom `detail` given to `HTTPException` is used as the message unchanged, so modules raise `AppError` subclasses instead (see 2).
4. **Validation errors** return `422 VALIDATION_ERROR` with `details.fields = [{loc, msg, type}]`. The submitted value is **never** included, so passwords and tokens are not echoed back.
5. **Unexpected errors** return `500 INTERNAL_ERROR` with no internal details. The log records the method, the path and the traceback, but never the request body or query values (personal data).
6. Routers document their error responses in OpenAPI with `responses=error_responses(404, ...)`, so the generated client knows the envelope.

### 3. List endpoints: cursor (keyset) pagination

1. A list endpoint takes `?cursor=<opaque>&limit=<n>`: `limit` is 20 by default and at most 100. It returns:

   ```json
   {"items": [ ... ], "next_cursor": "eyJ..." }
   ```

   `next_cursor: null` means the last page. To get the next page, the client sends `next_cursor` back unchanged as `cursor`.
2. The cursor is **opaque** to clients. It carries the sort values of the last item, as base64url-encoded JSON. A malformed cursor returns `400 INVALID_CURSOR`.
3. Lists are sorted by one or more columns in one direction (newest first by default). **The last sort column is unique** (usually `id`), so equal timestamps do not lose or repeat items at a page boundary. Sort columns must be `NOT NULL`. Modules page through the shared helper `app.core.pagination.paginate` and do not write their own paging. `paginate` builds the keyset query, but these two column rules are currently a documented contract that it does not check; enforcing them is tracked in #75.
4. **New items while a page is open** are fetched with `?since=` polling (T-03), not by re-reading pages. This is decided in ADR-0009.

## Options considered

### Error format

| Option | For | Against | Result |
|---|---|---|---|
| FastAPI default (`{"detail": ...}`) | No code | Two shapes (string or list); English messages; no stable machine code; validation errors echo the input | Rejected |
| RFC 9457 Problem Details (`application/problem+json`) | Standard; well-known fields (`type`, `title`, `status`, `detail`) | `type` URIs to define and maintain for every error; a machine code still needs an extension field; more than the clients need | Rejected |
| **Own envelope `{error: {code, message, details}}`** | One shape everywhere; stable `code` for clients, Turkish `message` for users; small | Not a public standard (documented here and in `docs/conventions.md`) | **Chosen** |

### Pagination

| Option | For | Against | Result |
|---|---|---|---|
| No pagination | Simplest | Response size and time grow with the data; breaks NFR-03 on busy lists | Rejected |
| Offset / page number (`?page=3`) | Easy "go to page N" and total counts | Rows added while reading shift the pages, so items repeat or are skipped; deep offsets get slower | Rejected |
| **Keyset cursor** | Stable while rows are added; uses the index on the sort columns; constant cost per page | No jumping to page N and no total count; sort columns must be unique as a set and not null | **Chosen** |

### API versioning

| Option | For | Against | Result |
|---|---|---|---|
| No version in the path | Shortest URLs | No room for an incompatible change later | Rejected |
| Version in a header | Clean URLs | Harder to see in logs, browsers and the web view; more client code | Rejected |
| **Version prefix `/api/v1`** | Visible everywhere; simple routing | A future v2 would duplicate routes | **Chosen** |

## Consequences

- **Clients:**
  - Error handling is written once, in the shared client (ADR-0002): show `message` and branch on `code`.
  - Lists use "load more" or infinite scroll, not page numbers.
  - A screen that needs a total (for example "87 students want this course") gets it from a count field of its own endpoint, not from the list.
- **Modules:**
  - Each module defines its own error codes and Turkish messages, and documents them in OpenAPI with `error_responses`.
  - List endpoints use `paginate` and sort on non-null columns ending with a unique one.
- **Review notes on PR #55** (merged without these; tracked in #75):
  - A cursor containing a non-finite number (`NaN`, `Infinity`) reaches the database and returns 500 instead of `400 INVALID_CURSOR`.
  - Cursor values are not checked against the column types (for example text for a date column); on MySQL this can give a 500 or a wrong page.
  - CORS headers are missing on 500 responses, so a browser shows a CORS error instead of the envelope.
  - `paginate` should reject nullable sort columns explicitly.
  - Some framework messages reach users in English (for example `Not authenticated` from `HTTPBearer`).
- **Not decided here:**
  - Rate limiting (`429 TOO_MANY_REQUESTS` exists in the envelope's code table but is not used yet).
  - Polling details: ADR-0009.
