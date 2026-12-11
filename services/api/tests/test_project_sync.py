"""`scripts/project_sync.py` ve `.github/workflows/project-sync.yml` için testler.

Betik `services/api` paketinin parçası değildir; `test_task_script.py` ve
`test_deploy_changes.py` desenine uygun olarak dosya yolundan yüklenir.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "project_sync.py"
WORKFLOW = ROOT / ".github" / "workflows" / "project-sync.yml"


@pytest.fixture(scope="module")
def ps() -> ModuleType:
    spec = importlib.util.spec_from_file_location("project_sync_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _issue(
    ps: ModuleType,
    number: int,
    *,
    title: str = "Task",
    state: str = "OPEN",
    body: str = "- **Depends-On:** None",
    closed_at: str | None = None,
    labels: tuple[str, ...] = (),
    assignees: tuple[str, ...] = (),
    state_reason: str | None = None,
):
    return ps.IssueSnapshot(
        node_id=f"I_{number}",
        number=number,
        title=title,
        state=state,
        body=body,
        closed_at=closed_at,
        labels=frozenset(labels),
        assignees=assignees,
        state_reason=state_reason,
    )


def _pr(
    ps: ModuleType,
    number: int,
    *,
    title: str = "PR",
    state: str = "OPEN",
    is_draft: bool = False,
    review_decision: str | None = None,
    review_states: tuple[str, ...] = (),
    closed_at: str | None = None,
    merged_at: str | None = None,
    closing_issue_numbers: tuple[int, ...] = (),
):
    return ps.PullRequestSnapshot(
        node_id=f"PR_{number}",
        number=number,
        title=title,
        state=state,
        is_draft=is_draft,
        review_decision=review_decision,
        review_states=review_states,
        closed_at=closed_at,
        merged_at=merged_at,
        closing_issue_numbers=closing_issue_numbers,
    )


def _config(ps: ModuleType, options: tuple[str, ...] | None = None):
    names = options or (
        "Backlog",
        "Ready",
        "In progress",
        "In review",
        "Blocked",
        "Ready to merge",
        "Done",
    )
    return ps.ProjectConfig(
        project_id="PVT_1",
        title="HiveITU",
        status_field_id="PVTSSF_1",
        status_options={name.lower(): (name, f"opt_{i}") for i, name in enumerate(names, start=1)},
    )


class FakeGraphQLClient:
    """GraphQL çağrılarını ve mutation kayıtlarını ağ olmadan simüle eder."""

    def __init__(
        self,
        *,
        options: tuple[str, ...] | None = None,
        items: list[dict[str, Any]] | None = None,
        issues: list[dict[str, Any]] | None = None,
        prs: list[dict[str, Any]] | None = None,
    ) -> None:
        self.options = list(
            options
            or (
                "Backlog",
                "Ready",
                "In progress",
                "In review",
                "Blocked",
                "Ready to merge",
                "Done",
            )
        )
        self.items = list(items or [])
        self.issues = list(issues or [])
        self.prs = list(prs or [])
        self.mutations: list[tuple[str, dict[str, Any]]] = []
        self._next_item = 1

    @staticmethod
    def _paginate(
        nodes: list[dict[str, Any]], cursor: str | None
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        if cursor is None and len(nodes) > 1:
            return nodes[:1], {"hasNextPage": True, "endCursor": "page2"}
        if cursor == "page2":
            return nodes[1:], {"hasNextPage": False, "endCursor": None}
        return nodes, {"hasNextPage": False, "endCursor": None}

    def query(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        vars_dict = dict(variables or {})
        if "projectV2(number:" in query:
            return {
                "organization": {
                    "projectV2": {
                        "id": "PVT_1",
                        "title": "HiveITU",
                        "field": {
                            "id": "PVTSSF_1",
                            "options": [
                                {"id": f"opt_{i}", "name": name}
                                for i, name in enumerate(self.options, start=1)
                            ],
                        },
                    }
                }
            }
        if "items(first: 100" in query:
            page_nodes, page_info = self._paginate(self.items, vars_dict.get("cursor"))
            return {"node": {"items": {"pageInfo": page_info, "nodes": page_nodes}}}
        if "issues(first: 100" in query:
            page_nodes, page_info = self._paginate(self.issues, vars_dict.get("cursor"))
            return {"repository": {"issues": {"pageInfo": page_info, "nodes": page_nodes}}}
        if "pullRequests(first: 100" in query:
            page_nodes, page_info = self._paginate(self.prs, vars_dict.get("cursor"))
            return {"repository": {"pullRequests": {"pageInfo": page_info, "nodes": page_nodes}}}
        if "addProjectV2ItemById" in query:
            self.mutations.append(("addProjectV2ItemById", vars_dict))
            item_id = f"PVTI_new_{self._next_item}"
            self._next_item += 1
            return {"addProjectV2ItemById": {"item": {"id": item_id}}}
        if "updateProjectV2ItemFieldValue" in query:
            self.mutations.append(("updateProjectV2ItemFieldValue", vars_dict))
            return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": vars_dict["itemId"]}}}
        raise AssertionError(f"Beklenmeyen GraphQL sorgusu: {query[:80]}")


# --- parse_depends_on, extract_task_code & dependencies_satisfied -------------------------------


@pytest.mark.parametrize(
    ("body", "nums", "codes"),
    [
        ("- **Depends-On:** None", [], []),
        ("- **Depends-On:** #21, #40", [21, 40], []),
        ("- **Depends-On:** F-01, T-04.1, Q-02, P-01", [], ["F-01", "T-04.1", "Q-02", "P-01"]),
        ("- **Depends-On:** #3 (F-03), #13 (T-02.1)", [3, 13], ["F-03", "T-02.1"]),
        ("- **Depends-On:** WBS-4.1, FR-36, #7 (T-01.1)", [7], ["T-01.1"]),
        ("- **Depends-On:** None\n- **Related:** #21, T-06.1", [], []),
        (
            "### Bağımlılıklar (Depends-On)\n#17 (T-04.1, dilekçe modeli ve uçları)\n\n"
            "### Kabul Kriterleri\n- [ ] #99",
            [17],
            ["T-04.1"],
        ),
        (
            "### Bağımlılıklar (Depends-On)\n\n#17 (PR #157). "
            "**#157 merge olduktan sonra** başlanır.",
            [17, 157],
            [],
        ),
        ("### Bağımlılıklar (Depends-On)\n\nYok\n\n### Kabul Kriterleri\n- [ ] #12", [], []),
        ("### Bağımlılıklar (Depends-On)\n\nNone", [], []),
        ("### Bağımlılıklar (Depends-On)\n\n_No response_", [], []),
        ("### Bağımlılıklar (Depends-On)\n\n### Kabul Kriterleri\n- [ ] #12", [], []),
        ("No dependency line", [], []),
    ],
    ids=[
        "none",
        "nums",
        "all-prefixes",
        "mixed",
        "ignores-wbs-fr",
        "ignores-related",
        "form-heading-with-next-section",
        "form-heading-pr-number",
        "form-heading-yok",
        "form-heading-none",
        "form-heading-no-response",
        "form-heading-empty-before-next-heading",
        "missing",
    ],
)
def test_parse_depends_on(ps: ModuleType, body: str, nums: list[int], codes: list[str]) -> None:
    assert ps.parse_depends_on(body) == (nums, codes)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("[F-04] Paylaşılan TS İstemcisi", "F-04"),
        ("[T-04.1] Petitions API", "T-04.1"),
        ("[Q-07] Manual Test Cases", "Q-07"),
        ("[P-01] Sprint planning", "P-01"),
        ("[F] Ortak AI kullanım kaydı", None),
        ("[bug] Hata düzeltmesi", None),
    ],
)
def test_extract_task_code(ps: ModuleType, title: str, expected: str | None) -> None:
    assert ps.extract_task_code(title) == expected


def test_dependencies_satisfied_handles_issues_merged_prs_and_codes(ps: ModuleType) -> None:
    closed_nums = {1, 65, 78, 83, 125}
    closed_codes = {"F-01", "T-01.1"}

    assert ps.dependencies_satisfied("- **Depends-On:** #1 (F-01)", closed_nums, closed_codes)
    assert ps.dependencies_satisfied("- **Depends-On:** #83 (merged PR)", closed_nums, closed_codes)
    assert not ps.dependencies_satisfied(
        "- **Depends-On:** #1 (F-01), #4 (F-04)", closed_nums, closed_codes
    )
    assert not ps.dependencies_satisfied("- **Depends-On:** T-06.1", closed_nums, closed_codes)


# --- effective_review_decision & decide_pr_status -----------------------------------------------


def test_effective_review_decision_works_without_branch_protection(ps: ModuleType) -> None:
    approved = _pr(ps, 148, review_decision=None, review_states=("APPROVED",))
    changes = _pr(ps, 149, review_decision=None, review_states=("APPROVED", "CHANGES_REQUESTED"))
    fallback = _pr(ps, 150, review_decision="APPROVED", review_states=())
    none = _pr(ps, 151, review_decision=None, review_states=())

    assert ps.effective_review_decision(approved) == "APPROVED"
    assert ps.effective_review_decision(changes) == "CHANGES_REQUESTED"
    assert ps.effective_review_decision(fallback) == "APPROVED"
    assert ps.effective_review_decision(none) is None


@pytest.mark.parametrize(
    ("kwargs", "expected_status"),
    [
        ({"state": "MERGED"}, "Done"),
        ({"state": "CLOSED"}, "Done"),
        ({"state": "OPEN", "is_draft": True, "review_states": ("APPROVED",)}, "In progress"),
        ({"state": "OPEN", "is_draft": False}, "In review"),
        ({"state": "OPEN", "review_states": ("CHANGES_REQUESTED",)}, "In progress"),
        ({"state": "OPEN", "review_states": ("APPROVED",)}, "Ready to merge"),
    ],
    ids=["merged", "closed", "draft", "open-ready", "changes-requested", "approved"],
)
def test_decide_pr_status(ps: ModuleType, kwargs: dict[str, Any], expected_status: str) -> None:
    status, _ = ps.decide_pr_status(_pr(ps, 10, **kwargs))
    assert status == expected_status


# --- decide_issue_status ------------------------------------------------------------------------


def test_decide_issue_status_precedence(ps: ModuleType) -> None:
    closed_nums = {1, 7}
    closed_codes = {"F-01", "T-01.1"}

    assert (
        ps.decide_issue_status(
            _issue(ps, 10, state="CLOSED", labels=("status:blocked",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "Done"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 4, labels=("status:blocked", "status:review"), assignees=("dev1",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=(_pr(ps, 50, review_states=("APPROVED",)),),
        )[0]
        == "Blocked"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 40, labels=("status:review",), assignees=("dev3",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "In review"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 17, labels=("status:in-progress",), assignees=("dev5",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=(_pr(ps, 157, is_draft=False),),
        )[0]
        == "In review"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 17, labels=("status:in-progress",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=(_pr(ps, 157, is_draft=True),),
        )[0]
        == "In progress"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 17, labels=("status:in-progress",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=(_pr(ps, 157, review_states=("APPROVED",)),),
        )[0]
        == "Ready to merge"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 17, labels=("status:in-progress",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
            linked_open_prs=(_pr(ps, 157, review_states=("CHANGES_REQUESTED",)),),
        )[0]
        == "In progress"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 43, labels=("status:in-progress",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "In progress"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 155, labels=("status:ready",), assignees=("dev1",)),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "In progress"
    )
    assert (
        ps.decide_issue_status(
            _issue(
                ps,
                5,
                labels=("status:ready",),
                assignees=("dev4",),
                body="- **Depends-On:** #4 (F-04)",
            ),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "Backlog"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 23, labels=("status:ready",), body="- **Depends-On:** #7 (T-01.1)"),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "Ready"
    )
    assert (
        ps.decide_issue_status(
            _issue(ps, 24, labels=("status:ready",), body="- **Depends-On:** #23 (T-07.1)"),
            closed_nums=closed_nums,
            closed_codes=closed_codes,
        )[0]
        == "Backlog"
    )


# --- resolve_status_option ----------------------------------------------------------------------


def test_resolve_status_option_supports_case_and_fallbacks(ps: ModuleType) -> None:
    full = _config(ps).status_options
    minimal = {
        "backlog": ("Backlog", "o1"),
        "in progress": ("In Progress", "o2"),
        "in review": ("In Review", "o3"),
        "done": ("Done", "o4"),
    }

    assert ps.resolve_status_option("in progress", full) == ("In progress", "opt_3")
    assert ps.resolve_status_option("Ready to merge", full) == ("Ready to merge", "opt_6")
    assert ps.resolve_status_option("Blocked", minimal) == ("Backlog", "o1")
    assert ps.resolve_status_option("Ready to merge", minimal) == ("In Review", "o3")
    assert ps.resolve_status_option("Ready", minimal) == ("Backlog", "o1")
    assert ps.resolve_status_option("Nonexistent", minimal) is None


# --- select_targets -----------------------------------------------------------------------------


def test_select_targets_issues_closed_promotes_dependents(ps: ModuleType) -> None:
    i4 = _issue(ps, 4, title="[F-04] Shared client", state="CLOSED")
    i5 = _issue(ps, 5, title="[F-05] Web shell", body="- **Depends-On:** #4")
    i6 = _issue(ps, 6, title="[F-06] Mobile shell", body="- **Depends-On:** F-04")
    i9 = _issue(ps, 9, title="[T-01.3] Mobile auth", body="- **Depends-On:** #6")

    t_issues, t_prs = ps.select_targets(
        "issues",
        {"action": "closed", "issue": {"number": 4}},
        [i4, i5, i6, i9],
        [],
    )
    assert [i.number for i in t_issues] == [4, 5, 6]
    assert t_prs == []


def test_select_targets_issues_labeled_only_targets_event_issue(ps: ModuleType) -> None:
    i4 = _issue(ps, 4, title="[F-04] Shared client")
    i5 = _issue(ps, 5, title="[F-05] Web shell", body="- **Depends-On:** #4")

    t_issues, _ = ps.select_targets(
        "issues",
        {"action": "labeled", "issue": {"number": 4}},
        [i4, i5],
        [],
    )
    assert [i.number for i in t_issues] == [4]


def test_select_targets_pull_request_and_merged_pr_dependents(ps: ModuleType) -> None:
    i17 = _issue(ps, 17, title="[T-04.1] Petitions API", state="CLOSED")
    i85 = _issue(ps, 85, title="[F-03] Follow-up", body="- **Depends-On:** #157")
    pr157 = _pr(
        ps,
        157,
        state="MERGED",
        merged_at="2026-12-11T10:00:00Z",
        closing_issue_numbers=(17,),
    )

    t_issues, t_prs = ps.select_targets(
        "pull_request",
        {"action": "closed", "pull_request": {"number": 157, "merged": True}},
        [i17, i85],
        [pr157],
    )
    assert [i.number for i in t_issues] == [17, 85]
    assert [p.number for p in t_prs] == [157]


def test_select_targets_workflow_dispatch_filters_closed_since(ps: ModuleType) -> None:
    open_i = _issue(ps, 23)
    old_i = _issue(ps, 1, state="CLOSED", closed_at="2026-12-05T12:00:00Z")
    new_i = _issue(ps, 10, state="CLOSED", closed_at="2026-12-11T09:00:00Z")
    open_p = _pr(ps, 157)
    old_p = _pr(ps, 55, state="MERGED", merged_at="2026-12-04T19:00:00Z")
    new_p = _pr(ps, 158, state="MERGED", merged_at="2026-12-11T10:00:00Z")

    i_open_only, p_open_only = ps.select_targets(
        "workflow_dispatch",
        {},
        [open_i, old_i, new_i],
        [open_p, old_p, new_p],
        include_closed=False,
    )
    assert [i.number for i in i_open_only] == [23]
    assert [p.number for p in p_open_only] == [157]

    i_since, p_since = ps.select_targets(
        "workflow_dispatch",
        {},
        [open_i, old_i, new_i],
        [open_p, old_p, new_p],
        include_closed=True,
        closed_since="2026-12-07",
    )
    assert [i.number for i in i_since] == [23, 10]
    assert [p.number for p in p_since] == [157, 158]


def test_select_targets_schedule_selects_open_items_only(ps: ModuleType) -> None:
    open_i = _issue(ps, 23)
    closed_i = _issue(ps, 1, state="CLOSED", closed_at="2026-12-11T09:00:00Z")
    open_p = _pr(ps, 157)
    merged_p = _pr(ps, 158, state="MERGED", merged_at="2026-12-11T10:00:00Z")

    t_issues, t_prs = ps.select_targets(
        "schedule",
        {"schedule": "0 4 * * *"},
        [open_i, closed_i],
        [open_p, merged_p],
    )
    assert [i.number for i in t_issues] == [23]
    assert [p.number for p in t_prs] == [157]


# --- sync_targets, GraphQLClient & main ---------------------------------------------------------


def test_sync_targets_add_noop_and_dry_run(ps: ModuleType) -> None:
    config = _config(ps)
    i4 = _issue(ps, 4, labels=("status:blocked",))
    i23 = _issue(ps, 23, labels=("status:ready",))
    existing = {
        "I_23": ps.ProjectItem(
            item_id="PVTI_23",
            content_id="I_23",
            status_option_id=config.status_options["ready"][1],
            status_name="Ready",
        )
    }

    dry_client = FakeGraphQLClient()
    dry_actions = ps.sync_targets(
        dry_client,
        config,
        existing,
        [i4, i23],
        [],
        all_issues=[i4, i23],
        all_prs=[],
        dry_run=True,
    )
    assert [a.action for a in dry_actions] == ["add+set", "noop"]
    assert dry_client.mutations == []

    live_client = FakeGraphQLClient()
    live_actions = ps.sync_targets(
        live_client,
        config,
        existing,
        [i4, i23],
        [],
        all_issues=[i4, i23],
        all_prs=[],
        dry_run=False,
    )
    assert [a.action for a in live_actions] == ["add+set", "noop"]
    assert live_actions[0].target_status == "Blocked"
    assert [name for name, _ in live_client.mutations] == [
        "addProjectV2ItemById",
        "updateProjectV2ItemFieldValue",
    ]
    assert live_client.mutations[0][1] == {"projectId": "PVT_1", "contentId": "I_4"}
    assert live_client.mutations[1][1]["optionId"] == config.status_options["blocked"][1]


def test_sync_targets_counts_merged_pr_as_satisfied_dependency(ps: ModuleType) -> None:
    config = _config(ps)
    i85 = _issue(ps, 85, labels=("status:ready",), body="- **Depends-On:** #83 (merged PR)")

    open_pr_actions = ps.sync_targets(
        None,
        config,
        {},
        [i85],
        [],
        all_issues=[i85],
        all_prs=[_pr(ps, 83, state="OPEN")],
        dry_run=True,
    )
    assert open_pr_actions[0].target_status == "Backlog"

    closed_unmerged_actions = ps.sync_targets(
        None,
        config,
        {},
        [i85],
        [],
        all_issues=[i85],
        all_prs=[_pr(ps, 83, state="CLOSED")],
        dry_run=True,
    )
    assert closed_unmerged_actions[0].target_status == "Backlog"

    merged_pr_actions = ps.sync_targets(
        None,
        config,
        {},
        [i85],
        [],
        all_issues=[i85],
        all_prs=[_pr(ps, 83, state="MERGED")],
        dry_run=True,
    )
    assert merged_pr_actions[0].target_status == "Ready"


def test_sync_targets_does_not_count_not_planned_issue_as_completed_dependency(
    ps: ModuleType,
) -> None:
    config = _config(ps)
    not_planned_4 = _issue(ps, 4, title="[F-04] Shared", state="CLOSED", state_reason="NOT_PLANNED")
    completed_4 = _issue(ps, 4, title="[F-04] Shared", state="CLOSED", state_reason="COMPLETED")
    i5 = _issue(ps, 5, title="[F-05] Web", labels=("status:ready",), body="- **Depends-On:** #4")

    blocked_actions = ps.sync_targets(
        None,
        config,
        {},
        [not_planned_4, i5],
        [],
        all_issues=[not_planned_4, i5],
        all_prs=[],
        dry_run=True,
    )
    assert [(a.number, a.target_status) for a in blocked_actions] == [
        (4, "Done"),
        (5, "Backlog"),
    ]

    ready_actions = ps.sync_targets(
        None,
        config,
        {},
        [completed_4, i5],
        [],
        all_issues=[completed_4, i5],
        all_prs=[],
        dry_run=True,
    )
    assert [(a.number, a.target_status) for a in ready_actions] == [
        (4, "Done"),
        (5, "Ready"),
    ]


def test_fetch_repo_snapshot_paginates_issues_and_prs(ps: ModuleType) -> None:
    fake = FakeGraphQLClient(
        issues=[
            {
                "id": "I_1",
                "number": 1,
                "title": "[F-01] Tokens",
                "state": "CLOSED",
                "stateReason": "COMPLETED",
                "body": "- **Depends-On:** None",
                "closedAt": "2026-12-10T10:00:00Z",
                "labels": {"nodes": []},
                "assignees": {"nodes": []},
            },
            {
                "id": "I_2",
                "number": 2,
                "title": "[F-02] Core",
                "state": "CLOSED",
                "stateReason": "NOT_PLANNED",
                "body": "- **Depends-On:** None",
                "closedAt": "2026-12-11T10:00:00Z",
                "labels": {"nodes": []},
                "assignees": {"nodes": []},
            },
        ],
        prs=[
            {
                "id": "PR_10",
                "number": 10,
                "title": "feat: first",
                "state": "MERGED",
                "isDraft": False,
                "reviewDecision": "APPROVED",
                "closedAt": "2026-12-10T11:00:00Z",
                "mergedAt": "2026-12-10T11:00:00Z",
                "closingIssuesReferences": {"nodes": [{"number": 1}]},
                "latestOpinionatedReviews": {"nodes": [{"state": "APPROVED"}]},
            },
            {
                "id": "PR_11",
                "number": 11,
                "title": "feat: second",
                "state": "OPEN",
                "isDraft": False,
                "reviewDecision": None,
                "closedAt": None,
                "mergedAt": None,
                "closingIssuesReferences": {"nodes": []},
                "latestOpinionatedReviews": {"nodes": []},
            },
        ],
    )

    issues, prs = ps.fetch_repo_snapshot(fake, "AI-Victims", "hiveitu")
    assert [(i.number, i.state_reason) for i in issues] == [(1, "COMPLETED"), (2, "NOT_PLANNED")]
    assert [p.number for p in prs] == [10, 11]


def test_main_skips_cleanly_without_token(
    ps: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = tmp_path / "summary.md"
    code = ps.main(
        ["--event", "workflow_dispatch"],
        env={"GITHUB_STEP_SUMMARY": str(summary)},
    )
    out = capsys.readouterr().out

    assert code == 0
    assert "::warning::" in out
    assert "PROJECT_SYNC_TOKEN" in summary.read_text(encoding="utf-8")


def test_main_end_to_end_with_fake_graphql_and_pagination(ps: ModuleType, tmp_path: Path) -> None:
    event_file = tmp_path / "event.json"
    event_file.write_text(
        json.dumps({"action": "closed", "issue": {"number": 4}}),
        encoding="utf-8",
    )
    summary = tmp_path / "summary.md"
    fake = FakeGraphQLClient(
        items=[
            {
                "id": "PVTI_4",
                "content": {"id": "I_4", "number": 4},
                "fieldValueByName": {"optionId": "opt_5", "name": "Blocked"},
            },
            {
                "id": "PVTI_5",
                "content": {"id": "I_5", "number": 5},
                "fieldValueByName": {"optionId": "opt_1", "name": "Backlog"},
            },
        ],
        issues=[
            {
                "id": "I_4",
                "number": 4,
                "title": "[F-04] Shared",
                "state": "CLOSED",
                "stateReason": "COMPLETED",
                "body": "- **Depends-On:** None",
                "closedAt": "2026-12-11T12:00:00Z",
                "labels": {"nodes": [{"name": "status:blocked"}]},
                "assignees": {"nodes": []},
            },
            {
                "id": "I_5",
                "number": 5,
                "title": "[F-05] Web",
                "state": "OPEN",
                "stateReason": None,
                "body": "- **Depends-On:** #4 (F-04)",
                "closedAt": None,
                "labels": {"nodes": [{"name": "status:ready"}]},
                "assignees": {"nodes": []},
            },
        ],
    )

    code = ps.main(
        ["--event", "issues", "--event-path", str(event_file)],
        env={"GITHUB_STEP_SUMMARY": str(summary)},
        client=fake,
    )

    assert code == 0
    assert [m[1] for m in fake.mutations] == [
        {
            "projectId": "PVT_1",
            "itemId": "PVTI_4",
            "fieldId": "PVTSSF_1",
            "optionId": "opt_7",  # Done
        },
        {
            "projectId": "PVT_1",
            "itemId": "PVTI_5",
            "fieldId": "PVTSSF_1",
            "optionId": "opt_2",  # Ready
        },
    ]
    summary_text = summary.read_text(encoding="utf-8")
    assert "#4" in summary_text and "Done" in summary_text
    assert "#5" in summary_text and "Ready" in summary_text


def test_graphql_client_rejects_non_https_and_graphql_errors(ps: ModuleType) -> None:
    client = ps.GraphQLClient("tok-example", endpoint="http://example.com/graphql")
    with pytest.raises(ValueError, match="https"):
        client.query("{ viewer { login } }")

    err_client = ps.GraphQLClient(
        "tok-example",
        transport=lambda _u, _h, _b: json.dumps({"errors": [{"message": "Forbidden"}]}).encode(),
    )
    with pytest.raises(ps.GraphQLError, match="Forbidden"):
        err_client.query("{ viewer { login } }")


# --- Workflow security & structure --------------------------------------------------------------


def test_project_sync_workflow_security_and_configuration() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "schedule:" in text
    assert 'cron: "0 4 * * *"' in text
    expected_group = (
        "group: project-sync-${{ github.event.issue.number "
        "|| github.event.pull_request.number || github.run_id }}"
    )
    assert expected_group in text
    assert "permissions:\n  contents: read" in text
    assert "ref: ${{ github.event.repository.default_branch || 'main' }}" in text
    assert "persist-credentials: false" in text
    assert "vars.ENABLE_PROJECT_SYNC == 'true' || github.event_name == 'workflow_dispatch'" in text
    assert "PROJECT_SYNC_TOKEN: ${{ secrets.PROJECT_SYNC_TOKEN }}" in text
    assert "fine-grained PAT" in text
    assert "pull_request" in text
    assert "değiştirilmiş betik secret'a erişemesin" not in text

    # Kullanıcı/olay girdileri doğrudan `run:` içine yerleştirilmemeli; `env:` üzerinden okunmalı.
    run_section = text.split("run: |", 1)[1]
    assert "${{" not in run_section
    assert "[ ! -f scripts/project_sync.py ]" in run_section
    assert re.search(r"python3 scripts/project_sync\.py", run_section)
