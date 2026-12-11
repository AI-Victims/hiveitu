"""GitHub Issues / PR / Review durumlarını GitHub Project V2 panosuyla senkronlar.

`project-sync.yml` tarafından olay bazlı (`issues`, `pull_request`, `pull_request_review`),
gecelik güvenlik taraması (`schedule`) veya tek seferlik toplu senkronizasyon
(`workflow_dispatch`) için çalıştırılır.

Kurallar:
- `closed` issue veya `MERGED` / `CLOSED` PR → `Done`
- Bir issue `COMPLETED` olarak kapandığında ona `Depends-On` ile bağlı açık ve atanmamış
  issue'lar tüm bağımlılıkları tamamlandıysa `Backlog` → `Ready` terfi ettirilir
  (`NOT_PLANNED` kapanışları bağımlılığı tamamlamaz).
- `status:blocked` → `Blocked` (`Backlog` fallback)
- `status:review`, açık non-draft PR → `In review`
- Review `CHANGES_REQUESTED` veya draft PR veya `status:in-progress` veya atanmış+hazır
  issue → `In progress`
- Review `APPROVED` → `Ready to merge` (`In review` fallback)
- Atanmamış ve tüm bağımlılıkları bitmiş açık issue → `Ready` (`Backlog` fallback)
- Açık bağımlılığı kalan issue → `Backlog`

Yalnızca Python standart kütüphanesi kullanır.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"
TIMEOUT_SECONDS = 30

DEPENDS_LINE_RE = re.compile(r"Depends-On:(.*)")
DEPENDS_HEADING_RE = re.compile(r"(?im)^#{2,6}\s*[^\n]*\bDepends-On\b[^\n]*$")
MD_HEADING_RE = re.compile(r"^#{1,6}\s")
TASK_CODE_RE = re.compile(r"\b([FTQP]-\d+(?:\.\d+)?)\b")
TITLE_CODE_RE = re.compile(r"^\s*\[([FTQP]-\d+(?:\.\d+)?)\]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

STATUS_FALLBACKS: dict[str, tuple[str, ...]] = {
    "Done": ("Done",),
    "Blocked": ("Blocked", "Backlog"),
    "Ready to merge": ("Ready to merge", "In review"),
    "In review": ("In review",),
    "In progress": ("In progress",),
    "Ready": ("Ready", "Backlog"),
    "Backlog": ("Backlog",),
}

PROJECT_CONFIG_QUERY = """
query($owner: String!, $number: Int!) {
  organization(login: $owner) {
    projectV2(number: $number) {
      id
      title
      field(name: "Status") {
        ... on ProjectV2SingleSelectField {
          id
          options {
            id
            name
          }
        }
      }
    }
  }
}
"""

PROJECT_ITEMS_QUERY = """
query($projectId: ID!, $cursor: String) {
  node(id: $projectId) {
    ... on ProjectV2 {
      items(first: 100, after: $cursor) {
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          id
          content {
            ... on Issue {
              id
              number
            }
            ... on PullRequest {
              id
              number
            }
          }
          fieldValueByName(name: "Status") {
            ... on ProjectV2ItemFieldSingleSelectValue {
              optionId
              name
            }
          }
        }
      }
    }
  }
}
"""

REPO_ISSUES_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $cursor, orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        id
        number
        title
        state
        stateReason
        body
        closedAt
        labels(first: 30) {
          nodes {
            name
          }
        }
        assignees(first: 10) {
          nodes {
            login
          }
        }
      }
    }
  }
}
"""

REPO_PRS_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(first: 100, after: $cursor, orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        id
        number
        title
        state
        isDraft
        reviewDecision
        closedAt
        mergedAt
        closingIssuesReferences(first: 20) {
          nodes {
            number
          }
        }
        latestOpinionatedReviews(last: 20) {
          nodes {
            state
          }
        }
      }
    }
  }
}
"""

ADD_ITEM_MUTATION = """
mutation($projectId: ID!, $contentId: ID!) {
  addProjectV2ItemById(input: {projectId: $projectId, contentId: $contentId}) {
    item {
      id
    }
  }
}
"""

UPDATE_STATUS_MUTATION = """
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $optionId: String!) {
  updateProjectV2ItemFieldValue(
    input: {
      projectId: $projectId
      itemId: $itemId
      fieldId: $fieldId
      value: {singleSelectOptionId: $optionId}
    }
  ) {
    projectV2Item {
      id
    }
  }
}
"""


class GraphQLError(RuntimeError):
    """GitHub GraphQL isteği hata döndürdü veya beklenen alan bulunamadı."""


class GraphQLCaller(Protocol):
    def query(self, query: str, variables: Mapping[str, Any] | None = None) -> dict[str, Any]: ...


Transport = Callable[[str, dict[str, str], bytes], bytes]


@dataclass(frozen=True)
class IssueSnapshot:
    node_id: str
    number: int
    title: str
    state: str
    body: str
    closed_at: str | None
    labels: frozenset[str]
    assignees: tuple[str, ...]
    state_reason: str | None = None


@dataclass(frozen=True)
class PullRequestSnapshot:
    node_id: str
    number: int
    title: str
    state: str
    is_draft: bool
    review_decision: str | None
    review_states: tuple[str, ...]
    closed_at: str | None
    merged_at: str | None
    closing_issue_numbers: tuple[int, ...]


@dataclass(frozen=True)
class ProjectItem:
    item_id: str
    content_id: str
    status_option_id: str | None
    status_name: str | None


@dataclass(frozen=True)
class ProjectConfig:
    project_id: str
    title: str
    status_field_id: str
    status_options: dict[str, tuple[str, str]]


@dataclass(frozen=True)
class SyncAction:
    kind: str
    number: int
    title: str
    content_id: str
    action: str
    previous_status: str | None
    target_status: str
    reason: str


def _default_transport(url: str, headers: dict[str, str], payload: bytes) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"Yalnızca https adresleri desteklenir: {url}")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")  # noqa: S310
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


class GraphQLClient:
    """Standart kütüphane tabanlı minimal GitHub GraphQL istemcisi."""

    def __init__(
        self,
        token: str,
        endpoint: str = GRAPHQL_ENDPOINT,
        transport: Transport | None = None,
    ) -> None:
        if not token.strip():
            raise ValueError("GraphQLClient için geçerli bir token gerekir.")
        self._token = token.strip()
        self.endpoint = endpoint
        self._transport = transport or _default_transport

    def query(self, query: str, variables: Mapping[str, Any] | None = None) -> dict[str, Any]:
        body = json.dumps({"query": query, "variables": dict(variables or {})}).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "User-Agent": "hiveitu-project-sync",
        }
        try:
            raw = self._transport(self.endpoint, headers, body)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise GraphQLError(f"GitHub GraphQL HTTP {exc.code}: {detail[:300]}") from exc
        except OSError as exc:
            raise GraphQLError(f"GitHub GraphQL bağlantı hatası: {exc}") from exc

        try:
            parsed = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise GraphQLError(f"GitHub GraphQL JSON ayrıştırma hatası: {exc}") from exc

        if not isinstance(parsed, dict):
            raise GraphQLError("GitHub GraphQL beklenmedik yanıt döndürdü.")
        errors = parsed.get("errors")
        if errors:
            messages = "; ".join(str(err.get("message", err)) for err in errors)
            raise GraphQLError(f"GitHub GraphQL hatası: {messages}")
        data = parsed.get("data")
        if not isinstance(data, dict):
            raise GraphQLError("GitHub GraphQL yanıtında 'data' alanı yok.")
        return data


def _extract_depends_on_line(body: str) -> str:
    """`Depends-On:` satırını ya da form başlığı altındaki ilk değer satırını döndürür."""
    text = body or ""
    if match := DEPENDS_LINE_RE.search(text):
        return match.group(1)
    if heading := DEPENDS_HEADING_RE.search(text):
        for raw_line in text[heading.end() :].splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            if MD_HEADING_RE.match(stripped):
                return ""
            return stripped
    return ""


def parse_depends_on(body: str) -> tuple[list[int], list[str]]:
    """`Depends-On:` satırından veya `### ... (Depends-On)` bölümünden bağımlılıkları ayıklar."""
    line = _extract_depends_on_line(body)
    nums = list(dict.fromkeys(int(n) for n in re.findall(r"#(\d+)", line)))
    codes = list(dict.fromkeys(TASK_CODE_RE.findall(line)))
    return nums, codes


def extract_task_code(title: str) -> str | None:
    """Başlığın başındaki `[F-01]`, `[T-04.1]`, `[Q-02]`, `[P-01]` kodunu döndürür."""
    match = TITLE_CODE_RE.match(title or "")
    return match.group(1) if match else None


def issue_counts_as_completed(issue: IssueSnapshot) -> bool:
    """Bağımlılık hesabında yalnızca tamamlanarak kapanan issue'lar bitti sayılır."""
    return issue.state == "CLOSED" and issue.state_reason in (None, "COMPLETED")


def dependencies_satisfied(
    body: str,
    closed_nums: AbstractSet[int],
    closed_codes: AbstractSet[str],
) -> bool:
    """Issue üzerindeki tüm `Depends-On` bağımlılıkları kapanmış/merge edilmiş mi?"""
    nums, codes = parse_depends_on(body)
    return all(n in closed_nums for n in nums) and all(c in closed_codes for c in codes)


def effective_review_decision(pr: PullRequestSnapshot) -> str | None:
    """Branch protection kapalıyken bile son opinionated review'lardan karar çıkarır."""
    if "CHANGES_REQUESTED" in pr.review_states:
        return "CHANGES_REQUESTED"
    if "APPROVED" in pr.review_states:
        return "APPROVED"
    if pr.review_decision in ("CHANGES_REQUESTED", "APPROVED"):
        return pr.review_decision
    return None


def decide_pr_status(pr: PullRequestSnapshot) -> tuple[str, str]:
    """Bir PR için hedef board `Status` adını ve gerekçesini döndürür."""
    if pr.state in ("MERGED", "CLOSED"):
        return "Done", "PR kapandı/merge edildi"
    if pr.is_draft:
        return "In progress", "Draft PR"
    decision = effective_review_decision(pr)
    if decision == "CHANGES_REQUESTED":
        return "In progress", "Review'da değişiklik istendi"
    if decision == "APPROVED":
        return "Ready to merge", "Review onaylandı"
    return "In review", "Açık PR inceleme bekliyor"


def decide_issue_status(
    issue: IssueSnapshot,
    *,
    closed_nums: AbstractSet[int],
    closed_codes: AbstractSet[str],
    linked_open_prs: Sequence[PullRequestSnapshot] = (),
) -> tuple[str, str]:
    """Bir issue için hedef board `Status` adını ve gerekçesini döndürür."""
    if issue.state == "CLOSED":
        return "Done", "Issue kapandı"
    if "status:blocked" in issue.labels:
        return "Blocked", "status:blocked etiketi"
    if "status:review" in issue.labels:
        return "In review", "status:review etiketi"
    if linked_open_prs:
        non_draft = [pr for pr in linked_open_prs if not pr.is_draft]
        if non_draft:
            decisions = [effective_review_decision(pr) for pr in non_draft]
            if "CHANGES_REQUESTED" in decisions:
                return "In progress", "Bağlı PR'da değişiklik istendi"
            if "APPROVED" in decisions:
                return "Ready to merge", "Bağlı PR onaylandı"
            return "In review", "Bağlı PR inceleme bekliyor"
        return "In progress", "Bağlı draft PR"
    if "status:in-progress" in issue.labels:
        return "In progress", "status:in-progress etiketi"

    deps_ok = dependencies_satisfied(issue.body, closed_nums, closed_codes)
    if issue.assignees:
        if deps_ok:
            return "In progress", "Atanmış ve bağımlılıkları tamam"
        return "Backlog", "Atanmış ama açık bağımlılığı var"
    if deps_ok:
        return "Ready", "Bağımlılıkları tamam ve atanmamış"
    return "Backlog", "Açık bağımlılık bekliyor"


def resolve_status_option(
    desired: str,
    options: Mapping[str, tuple[str, str]],
) -> tuple[str, str] | None:
    """Hedef sütun adını board'daki gerçek `(ad, option_id)` çiftiyle eşler."""
    candidates = STATUS_FALLBACKS.get(desired, (desired,))
    for candidate in candidates:
        found = options.get(candidate.strip().lower())
        if found is not None:
            return found
    return None


def _dedupe_issues(items: Sequence[IssueSnapshot]) -> list[IssueSnapshot]:
    seen: set[int] = set()
    result: list[IssueSnapshot] = []
    for item in items:
        if item.number not in seen:
            seen.add(item.number)
            result.append(item)
    return result


def _dedupe_prs(items: Sequence[PullRequestSnapshot]) -> list[PullRequestSnapshot]:
    seen: set[int] = set()
    result: list[PullRequestSnapshot] = []
    for item in items:
        if item.number not in seen:
            seen.add(item.number)
            result.append(item)
    return result


def select_targets(
    event: str,
    payload: Mapping[str, Any],
    issues: Sequence[IssueSnapshot],
    prs: Sequence[PullRequestSnapshot],
    *,
    include_closed: bool = False,
    closed_since: str = "",
) -> tuple[list[IssueSnapshot], list[PullRequestSnapshot]]:
    """Tetiklenen GitHub olayına göre güncellenecek issue ve PR'ları seçer."""
    issues_by_num = {issue.number: issue for issue in issues}
    prs_by_num = {pr.number: pr for pr in prs}

    if event in ("workflow_dispatch", "schedule"):
        selected_issues: list[IssueSnapshot] = []
        for issue in issues:
            if issue.state == "OPEN":
                selected_issues.append(issue)
            elif include_closed and issue.state == "CLOSED":
                closed_day = (issue.closed_at or "")[:10]
                if not closed_since or closed_day >= closed_since:
                    selected_issues.append(issue)

        selected_prs: list[PullRequestSnapshot] = []
        for pr in prs:
            if pr.state == "OPEN":
                selected_prs.append(pr)
            elif include_closed and pr.state in ("CLOSED", "MERGED"):
                closed_day = (pr.merged_at or pr.closed_at or "")[:10]
                if not closed_since or closed_day >= closed_since:
                    selected_prs.append(pr)
        return _dedupe_issues(selected_issues), _dedupe_prs(selected_prs)

    if event == "issues":
        issue_num = (payload.get("issue") or {}).get("number")
        selected_issues = []
        if isinstance(issue_num, int) and issue_num in issues_by_num:
            changed = issues_by_num[issue_num]
            selected_issues.append(changed)
            if payload.get("action") in ("closed", "reopened"):
                changed_code = extract_task_code(changed.title)
                for candidate in issues:
                    if candidate.state != "OPEN":
                        continue
                    dep_nums, dep_codes = parse_depends_on(candidate.body)
                    if issue_num in dep_nums or (changed_code and changed_code in dep_codes):
                        selected_issues.append(candidate)
        return _dedupe_issues(selected_issues), []

    if event in ("pull_request", "pull_request_review"):
        pr_payload = payload.get("pull_request") or {}
        pr_num = pr_payload.get("number")
        selected_prs = []
        selected_issues = []
        if isinstance(pr_num, int) and pr_num in prs_by_num:
            pr = prs_by_num[pr_num]
            selected_prs.append(pr)
            for linked_num in pr.closing_issue_numbers:
                if linked_num in issues_by_num:
                    selected_issues.append(issues_by_num[linked_num])

        if (
            event == "pull_request"
            and payload.get("action") == "closed"
            and pr_payload.get("merged") is True
            and isinstance(pr_num, int)
        ):
            for candidate in issues:
                if candidate.state != "OPEN":
                    continue
                dep_nums, _ = parse_depends_on(candidate.body)
                if pr_num in dep_nums:
                    selected_issues.append(candidate)

        return _dedupe_issues(selected_issues), _dedupe_prs(selected_prs)

    return [], []


def fetch_project_config(
    client: GraphQLCaller,
    owner: str,
    project_number: int,
) -> ProjectConfig:
    data = client.query(PROJECT_CONFIG_QUERY, {"owner": owner, "number": project_number})
    org = data.get("organization")
    if not isinstance(org, dict) or not isinstance(org.get("projectV2"), dict):
        raise GraphQLError(f"Organizasyon projesi bulunamadı: {owner} #{project_number}")
    project = org["projectV2"]
    field = project.get("field")
    if not isinstance(field, dict) or not field.get("id"):
        raise GraphQLError(f"Proje #{project_number} içinde 'Status' alanı bulunamadı.")
    options: dict[str, tuple[str, str]] = {}
    for opt in field.get("options") or []:
        name = str(opt["name"])
        options[name.strip().lower()] = (name, str(opt["id"]))
    return ProjectConfig(
        project_id=str(project["id"]),
        title=str(project.get("title") or ""),
        status_field_id=str(field["id"]),
        status_options=options,
    )


def fetch_project_items(client: GraphQLCaller, project_id: str) -> dict[str, ProjectItem]:
    items_by_content: dict[str, ProjectItem] = {}
    cursor: str | None = None
    while True:
        data = client.query(PROJECT_ITEMS_QUERY, {"projectId": project_id, "cursor": cursor})
        node = data.get("node")
        if not isinstance(node, dict) or not isinstance(node.get("items"), dict):
            raise GraphQLError(f"Proje öğeleri okunamadı: {project_id}")
        conn = node["items"]
        for raw_item in conn.get("nodes") or []:
            if not isinstance(raw_item, dict):
                continue
            content = raw_item.get("content")
            if not isinstance(content, dict) or not content.get("id"):
                continue
            content_id = str(content["id"])
            status_val = raw_item.get("fieldValueByName") or {}
            items_by_content[content_id] = ProjectItem(
                item_id=str(raw_item["id"]),
                content_id=content_id,
                status_option_id=status_val.get("optionId"),
                status_name=status_val.get("name"),
            )
        page = conn.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        cursor = page.get("endCursor")
    return items_by_content


def fetch_repo_snapshot(
    client: GraphQLCaller,
    repo_owner: str,
    repo_name: str,
) -> tuple[list[IssueSnapshot], list[PullRequestSnapshot]]:
    issues: list[IssueSnapshot] = []
    cursor: str | None = None
    while True:
        data = client.query(
            REPO_ISSUES_QUERY,
            {"owner": repo_owner, "name": repo_name, "cursor": cursor},
        )
        repo = data.get("repository")
        if not isinstance(repo, dict) or not isinstance(repo.get("issues"), dict):
            raise GraphQLError(f"Repo issue'ları okunamadı: {repo_owner}/{repo_name}")
        conn = repo["issues"]
        for raw in conn.get("nodes") or []:
            labels = frozenset(
                str(node["name"]) for node in (raw.get("labels") or {}).get("nodes") or []
            )
            assignees = tuple(
                str(node["login"]) for node in (raw.get("assignees") or {}).get("nodes") or []
            )
            issues.append(
                IssueSnapshot(
                    node_id=str(raw["id"]),
                    number=int(raw["number"]),
                    title=str(raw["title"]),
                    state=str(raw["state"]),
                    body=str(raw.get("body") or ""),
                    closed_at=raw.get("closedAt"),
                    labels=labels,
                    assignees=assignees,
                    state_reason=raw.get("stateReason"),
                )
            )
        page = conn.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        cursor = page.get("endCursor")

    prs: list[PullRequestSnapshot] = []
    cursor = None
    while True:
        data = client.query(
            REPO_PRS_QUERY,
            {"owner": repo_owner, "name": repo_name, "cursor": cursor},
        )
        repo = data.get("repository")
        if not isinstance(repo, dict) or not isinstance(repo.get("pullRequests"), dict):
            raise GraphQLError(f"Repo PR'ları okunamadı: {repo_owner}/{repo_name}")
        conn = repo["pullRequests"]
        for raw in conn.get("nodes") or []:
            closing = tuple(
                int(node["number"])
                for node in (raw.get("closingIssuesReferences") or {}).get("nodes") or []
            )
            reviews = tuple(
                str(node["state"])
                for node in (raw.get("latestOpinionatedReviews") or {}).get("nodes") or []
            )
            prs.append(
                PullRequestSnapshot(
                    node_id=str(raw["id"]),
                    number=int(raw["number"]),
                    title=str(raw["title"]),
                    state=str(raw["state"]),
                    is_draft=bool(raw["isDraft"]),
                    review_decision=raw.get("reviewDecision"),
                    review_states=reviews,
                    closed_at=raw.get("closedAt"),
                    merged_at=raw.get("mergedAt"),
                    closing_issue_numbers=closing,
                )
            )
        page = conn.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        cursor = page.get("endCursor")

    return issues, prs


def add_project_item(client: GraphQLCaller, project_id: str, content_id: str) -> str:
    data = client.query(
        ADD_ITEM_MUTATION,
        {"projectId": project_id, "contentId": content_id},
    )
    item = (data.get("addProjectV2ItemById") or {}).get("item") or {}
    item_id = item.get("id")
    if not item_id:
        raise GraphQLError(f"Öğe projeye eklenemedi: {content_id}")
    return str(item_id)


def update_item_status(
    client: GraphQLCaller,
    project_id: str,
    item_id: str,
    field_id: str,
    option_id: str,
) -> None:
    client.query(
        UPDATE_STATUS_MUTATION,
        {
            "projectId": project_id,
            "itemId": item_id,
            "fieldId": field_id,
            "optionId": option_id,
        },
    )


def _apply_status(
    client: GraphQLCaller | None,
    config: ProjectConfig,
    existing_items: Mapping[str, ProjectItem],
    *,
    kind: str,
    number: int,
    title: str,
    content_id: str,
    desired_status: str,
    reason: str,
    dry_run: bool,
) -> SyncAction:
    existing = existing_items.get(content_id)
    prev_status = existing.status_name if existing else None
    resolved = resolve_status_option(desired_status, config.status_options)
    if resolved is None:
        return SyncAction(
            kind=kind,
            number=number,
            title=title,
            content_id=content_id,
            action="skip",
            previous_status=prev_status,
            target_status=desired_status,
            reason=f"Board'da uygun sütun bulunamadı ({desired_status})",
        )

    resolved_name, option_id = resolved
    if existing is None:
        if not dry_run:
            if client is None:
                raise RuntimeError("dry_run=False iken GraphQL istemcisi gerekir.")
            item_id = add_project_item(client, config.project_id, content_id)
            update_item_status(
                client, config.project_id, item_id, config.status_field_id, option_id
            )
        return SyncAction(
            kind=kind,
            number=number,
            title=title,
            content_id=content_id,
            action="add+set",
            previous_status=None,
            target_status=resolved_name,
            reason=reason,
        )

    if existing.status_option_id != option_id:
        if not dry_run:
            if client is None:
                raise RuntimeError("dry_run=False iken GraphQL istemcisi gerekir.")
            update_item_status(
                client,
                config.project_id,
                existing.item_id,
                config.status_field_id,
                option_id,
            )
        return SyncAction(
            kind=kind,
            number=number,
            title=title,
            content_id=content_id,
            action="set",
            previous_status=prev_status,
            target_status=resolved_name,
            reason=reason,
        )

    return SyncAction(
        kind=kind,
        number=number,
        title=title,
        content_id=content_id,
        action="noop",
        previous_status=prev_status,
        target_status=resolved_name,
        reason=reason,
    )


def sync_targets(
    client: GraphQLCaller | None,
    config: ProjectConfig,
    existing_items: Mapping[str, ProjectItem],
    target_issues: Sequence[IssueSnapshot],
    target_prs: Sequence[PullRequestSnapshot],
    *,
    all_issues: Sequence[IssueSnapshot],
    all_prs: Sequence[PullRequestSnapshot],
    dry_run: bool = False,
) -> list[SyncAction]:
    """Seçilen issue ve PR'ların board `Status` alanlarını hesaplar ve uygular."""
    closed_nums = {i.number for i in all_issues if issue_counts_as_completed(i)} | {
        p.number for p in all_prs if p.state == "MERGED"
    }
    closed_codes = {
        code
        for i in all_issues
        if issue_counts_as_completed(i) and (code := extract_task_code(i.title)) is not None
    }
    open_prs_by_issue: dict[int, list[PullRequestSnapshot]] = {}
    for pr in all_prs:
        if pr.state == "OPEN":
            for issue_num in pr.closing_issue_numbers:
                open_prs_by_issue.setdefault(issue_num, []).append(pr)

    actions: list[SyncAction] = []
    for issue in target_issues:
        desired, reason = decide_issue_status(
            issue,
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=open_prs_by_issue.get(issue.number, ()),
        )
        actions.append(
            _apply_status(
                client,
                config,
                existing_items,
                kind="issue",
                number=issue.number,
                title=issue.title,
                content_id=issue.node_id,
                desired_status=desired,
                reason=reason,
                dry_run=dry_run,
            )
        )

    for pr in target_prs:
        desired, reason = decide_pr_status(pr)
        actions.append(
            _apply_status(
                client,
                config,
                existing_items,
                kind="pr",
                number=pr.number,
                title=pr.title,
                content_id=pr.node_id,
                desired_status=desired,
                reason=reason,
                dry_run=dry_run,
            )
        )

    return actions


def _date_arg(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return ""
    if not DATE_RE.match(cleaned):
        raise argparse.ArgumentTypeError(f"YYYY-MM-DD biçiminde tarih bekleniyor: {value!r}")
    try:
        dt.date.fromisoformat(cleaned)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Geçersiz tarih: {value!r}") from exc
    return cleaned


def _format_summary(
    actions: Sequence[SyncAction],
    *,
    project_title: str,
    event: str,
    dry_run: bool,
) -> str:
    changed = [a for a in actions if a.action in ("add+set", "set")]
    skipped = [a for a in actions if a.action == "skip"]
    noop_count = sum(1 for a in actions if a.action == "noop")
    mode = " (dry-run)" if dry_run else ""
    lines = [
        f"### Project Board Sync{mode} — `{project_title or 'HiveITU'}`",
        "",
        f"- **Olay:** `{event}`",
        f"- **İncelenen:** {len(actions)} · **Güncellenen/Eklenen:** {len(changed)} · "
        f"**Değişmeyen:** {noop_count} · **Atlanan:** {len(skipped)}",
        "",
    ]
    visible = [a for a in actions if a.action != "noop"]
    if visible:
        lines += [
            "| Tür | # | İşlem | Önceki | Hedef | Gerekçe |",
            "|---|---|---|---|---|---|",
        ]
        for a in visible[:100]:
            label = "Issue" if a.kind == "issue" else "PR"
            prev = a.previous_status or "—"
            lines.append(
                f"| {label} | #{a.number} | `{a.action}` | {prev} "
                f"| {a.target_status} | {a.reason} |"
            )
        if len(visible) > 100:
            lines.append(f"\n*… ve {len(visible) - 100} satır daha.*")
    else:
        lines.append("Tüm hedef öğeler zaten güncel.")
    return "\n".join(lines) + "\n"


def _append_summary(path: str | None, text: str) -> None:
    if not path:
        return
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(text)


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    client: GraphQLCaller | None = None,
) -> int:
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--event",
        default=env.get("GITHUB_EVENT_NAME") or "workflow_dispatch",
        help="Tetikleyen GitHub olay adı (issues, pull_request, pull_request_review, ...)",
    )
    parser.add_argument(
        "--event-path",
        default=env.get("GITHUB_EVENT_PATH") or "",
        help="GitHub olay JSON dosya yolu",
    )
    parser.add_argument(
        "--owner",
        default=env.get("PROJECT_OWNER") or "AI-Victims",
        help="Project V2 sahibi GitHub organizasyonu",
    )
    parser.add_argument(
        "--repo",
        default=env.get("GITHUB_REPOSITORY") or "AI-Victims/hiveitu",
        help="Hedef repository (owner/name)",
    )
    parser.add_argument(
        "--project-number",
        type=int,
        default=int(env.get("PROJECT_NUMBER") or "1"),
        help="GitHub Project V2 numarası",
    )
    parser.add_argument("--dry-run", action="store_true", help="Board'a yazmadan önizle")
    parser.add_argument(
        "--include-closed",
        action="store_true",
        help="workflow_dispatch sırasında kapalı issue ve merge edilmiş PR'ları da ekle",
    )
    parser.add_argument(
        "--closed-since",
        type=_date_arg,
        default="",
        help="Kapalı öğeler için alt tarih sınırı (YYYY-MM-DD)",
    )
    args = parser.parse_args(argv)

    if "/" not in args.repo:
        parser.error(f"Geçersiz --repo formatı (owner/name bekleniyor): {args.repo!r}")
    repo_owner, repo_name = args.repo.split("/", 1)

    summary_path = env.get("GITHUB_STEP_SUMMARY")
    if client is None:
        token = (env.get("PROJECT_SYNC_TOKEN") or "").strip()
        if not token:
            msg = "PROJECT_SYNC_TOKEN tanımlı değil; Project Board senkronizasyonu atlandı."
            print(f"::warning::{msg}")
            _append_summary(summary_path, f"### Project Board Sync Atlandı\n\n{msg}\n")
            return 0
        client = GraphQLClient(token)

    payload: dict[str, Any] = {}
    if args.event_path:
        event_file = Path(args.event_path)
        if event_file.is_file():
            payload = json.loads(event_file.read_text(encoding="utf-8"))

    config = fetch_project_config(client, args.owner, args.project_number)
    existing_items = fetch_project_items(client, config.project_id)
    all_issues, all_prs = fetch_repo_snapshot(client, repo_owner, repo_name)
    target_issues, target_prs = select_targets(
        args.event,
        payload,
        all_issues,
        all_prs,
        include_closed=args.include_closed,
        closed_since=args.closed_since,
    )
    actions = sync_targets(
        client,
        config,
        existing_items,
        target_issues,
        target_prs,
        all_issues=all_issues,
        all_prs=all_prs,
        dry_run=args.dry_run,
    )

    for action in actions:
        if action.action != "noop":
            print(
                f"[{action.action}] {action.kind} #{action.number}: "
                f"{action.previous_status or '—'} -> {action.target_status} ({action.reason})"
            )
    changed_count = sum(1 for a in actions if a.action in ("add+set", "set"))
    print(
        f"Özet: {len(actions)} hedef incelendi, {changed_count} kart güncellendi"
        f"{' (dry-run)' if args.dry_run else ''}."
    )
    _append_summary(
        summary_path,
        _format_summary(
            actions, project_title=config.title, event=args.event, dry_run=args.dry_run
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
