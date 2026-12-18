# ADR-0011: Course Data from an Administrator's CSV Upload — No Student Information System Connection

- **Status:** Accepted (WBS-17.4 design review: three sessions with the TA and the written review of 17–18 December 2026, no objections. Implemented in PR #177)
- **Related:** WBS-2.1 (#13), WBS-12.x admin panel (#34, #35), WBS-17.2 (#51); ADR-0001, ADR-0008
- **Requirements:** FR-06, FR-07, FR-08, FR-44 (Requirements Specification v1.1); data model and data exchanges of Requirements Analysis v1.0 §5; persona Deniz and scenario SC-08

## Context

- HiveITU needs each term's course catalog: course code, name, sections and instructors (FR-06). Students then mark wanted courses and preferred instructors (FR-07, FR-08).
- **HiveITU is not connected to ITU's student information system**; course data comes only from administrator uploads (Requirements Specification, functional requirement notes; Project Plan §1.1 out of scope).
- FR-44: administrators upload a term's course list as a **CSV file**. A file without the expected columns is rejected and the expected columns are shown. Otherwise **valid rows are loaded and invalid rows are listed with the reason**.
- The Requirements Analysis data model has `Term`, `Course` (`term_id`, `code`) and `CourseSection` (`course_id`, `instructor`), and the data exchange is a **UTF-8 CSV file**. Demand (`CourseDemand`) refers to a course and optionally a preferred section.
- Administrators prepare the file in a spreadsheet. Excel on Turkish Windows saves "CSV" in **Windows-1254 with `;` separators** unless "CSV UTF-8" is chosen.

## Decision

### 1. File format

1. One file per term, uploaded on the web admin panel with the term chosen in the form. Size is limited (2 MB).
2. Encoding: **UTF-8**, with or without BOM. The delimiter `,` or `;` is detected from the header line. Any other encoding is rejected with a message telling the administrator to save as "CSV UTF-8".
3. Required header columns, matched case-insensitively and in any order: **`course_code`, `course_name`, `crn`, `instructor`**. One row describes one section; a course with three sections has three rows. Extra columns are ignored.

### 2. Validation in two levels

1. **File level:** wrong encoding, a missing required column or an empty file rejects the **whole file** with `422 CSV_INVALID`. `details.expected_columns` and `details.missing_columns` are returned (FR-44), and nothing is loaded.
2. **Row level:** a row with an empty required value, an invalid course code, or a `crn` repeated in the file is **skipped**. The response lists each skipped row with its line number and a Turkish reason. All other rows are loaded.
3. The valid rows are loaded **in one transaction**, so a failure halfway leaves the previous catalog unchanged. The uploaded file is not stored; the response is the report.

### 3. Loading and re-uploading

1. Rows are **upserted**: a course by (term, `course_code`) and a section by (term, `crn`). A course code is **unique within a term**; the sections of one course are told apart by their CRN. Uploading the term again updates names and instructors.
2. Courses and sections of that term that are **missing from a new upload are deactivated, not deleted**. They disappear from the catalog (FR-06: "the catalog matches the uploaded course list"), but students' demand and the course's community are kept. They come back if a later upload includes them.
3. Administrators mark which term is **current**. The catalog shows the current term.
4. Only the Python standard library (`csv`) is used: no new dependency.
5. **Module ownership:** reading, validating and loading the file belong to the **courses** module (#13), which owns the term, course and section tables, and are exposed as one function in `app.modules.courses.public`. The admin endpoint (#34) only checks the administrator role, receives the file and calls that function. The admin module never writes the course tables itself (ADR-0001). This split is also in the acceptance criteria of #34.

## Options considered

| Option | For | Against | Result |
|---|---|---|---|
| Connection to ITU's student information system | Always up to date | Out of scope; no API access for students | Rejected |
| Scraping ITU's public course schedule pages | No manual file | Breaks when the page changes; terms of use; still needs validation | Rejected |
| Manual entry form per course | No file format to learn | Hundreds of sections each term; error-prone | Rejected |
| Excel (`.xlsx`) upload | What administrators use | New dependency; CSV is what FR-44 and the data model specify | Rejected |
| **CSV upload with file-level and row-level validation** | Matches FR-44; standard library only; partial loading with a clear report | Administrators must export the right columns and encoding | **Chosen** |

### Handling invalid rows

| Option | For | Against | Result |
|---|---|---|---|
| Reject the whole file on any bad row | Simple; never a partial catalog | Contradicts FR-44 ("valid rows are loaded") | Rejected |
| **Load valid rows, report invalid ones** | Matches FR-44 and scenario SC-08 ("fixes the three rejected rows") | The catalog can be briefly incomplete until the rows are fixed and re-uploaded | **Chosen** |

## Consequences

- **Template:** the admin panel offers a downloadable template with the four columns and an example row, and tells the administrator to save as "CSV UTF-8".
- **Stable keys:** demand and communities depend on stable course keys. Changing a course's code between uploads creates a new course; the old one is deactivated with its demand kept.
- **Tests:** the importer is tested in the courses module with files for each file-level error, each row-level error, a Windows-1254 file, a `;`-separated file and a re-upload that deactivates a course. The admin endpoint tests cover the role check (401/403) and that the report is returned unchanged.
- **Seed data:** demo and test data use the same CSV path, so the importer is exercised from the first day.

## Answered review questions (Furkan, review of PR #70, 2026-12-07)

1. **The header names must match the export ITU gives administrators.** The four required columns stay; when a real export is available, the column names are checked against it before the first upload. An optional `course_name_en` column is added only if that export contains an English name; otherwise the four columns are enough.
2. **A course's code is unique within a term** (§3.1); sections are told apart by CRN.
