# ADR-0008: API Conventions — Versioned REST under `/api/v1`, One Error Envelope, Opaque Cursor Pagination

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Implemented in PR #55 and its follow-ups in PR #82; written from those PRs and checked by their author Hamza on PR #68)
- **Related:** F-02 (#2, PR #55), F-02 follow-ups (#75, PR #82), WBS-17.2 (#51); ADR-0001 (modules), ADR-0002 (OpenAPI contract and shared client); ADR-0009 (polling with `?since=`, implemented)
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
3. Framework errors are converted to the same envelope, always with a Turkish message:
   - The status codes in the default table (`_HTTP_DEFAULTS`: 400, 401, 403, 404, 405, 409, 413, 415, 422, 429, 500, 503) get their own default message, for example no such route (404) or wrong method (405).
   - Other codes keep the `HTTPStatus` name as `code` (418 → `IM_A_TEAPOT`) and get a generic message: `İstek işlenemedi.` for 4xx, the 500 message for 5xx.
   - A custom `detail` given to `HTTPException` is used as the message. The HTTP phrase (`Not Found`) and FastAPI's own English texts (for example `Not authenticated` from `HTTPBearer`) do not count as custom and are replaced with the Turkish default.

   This is only a safety net. Modules raise `AppError` subclasses (see 2), and security dependencies use `auto_error=False` and raise `UnauthorizedError` (`docs/conventions.md`).
4. **Validation errors** return `422 VALIDATION_ERROR` with `details.fields = [{loc, msg, type}]`. The submitted value is **never** included, so passwords and tokens are not echoed back.
5. **Unexpected errors** return `500 INTERNAL_ERROR` with no internal details. The log records the method, the path and the traceback, but never the request body or query values (personal data). The 500 envelope is sent inside the CORS layer (`InternalErrorMiddleware`), so it carries the CORS headers and a browser can read it.
6. Routers document their error responses in OpenAPI with `responses=error_responses(404, ...)`, so the generated client knows the envelope.

### 3. List endpoints: cursor (keyset) pagination

1. A list endpoint takes `?cursor=<opaque>&limit=<n>`: `limit` is 20 by default and at most 100. It returns:

   ```json
   {"items": [ ... ], "next_cursor": "eyJ..." }
   ```

   `next_cursor: null` means the last page. To get the next page, the client sends `next_cursor` back unchanged as `cursor`.
2. The cursor is **opaque** to clients. It carries the sort values of the last item, as base64url-encoded JSON. A malformed cursor returns `400 INVALID_CURSOR`. This includes a non-finite number (`NaN`, `Infinity`) and a value that does not match its column's type (for example text for a date column).
3. Lists are sorted by one or more columns in one direction (newest first by default). **The last sort column is unique** (usually `id`), so equal timestamps do not lose or repeat items at a page boundary. Sort columns must be `NOT NULL`. Modules page through the shared helper `app.core.pagination.paginate` and do not write their own paging. `paginate` raises `ValueError` for a nullable sort column. It does not check that the last column is unique, because this cannot always be read from the model; the caller ensures it.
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
- **Review notes on PR #55** were fixed in PR #82 (#75) and are part of the decision above: `NaN`/`Infinity` and wrongly typed cursor values (§3.2), CORS headers on 500 (§2.5), nullable sort columns (§3.3) and English framework messages (§2.3).
- **Not decided here:**
  - Rate limiting details: ADR-0007 (#86, PR #262); the `429 TOO_MANY_REQUESTS` envelope code is used by the auth endpoints.
  - Polling details: ADR-0009.
