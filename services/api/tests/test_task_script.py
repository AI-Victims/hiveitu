"""`scripts/task.py` için testler (#52, Cenk'in #53 incelemesi madde 3).

Betik `services/api` paketinin parçası değildir; `verify.py` yalnızca bu klasördeki testleri
çalıştırdığı için testi burada tutup betiği dosya yolundan yüklüyoruz.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "task.py"


@pytest.fixture(scope="module")
def task() -> ModuleType:
    spec = importlib.util.spec_from_file_location("task_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("body", "nums", "codes"),
    [
        ("- **Depends-On:** None", [], []),
        ("- **Depends-On:** #21, #40", [21, 40], []),
        ("- **Depends-On:** T-06.1", [], ["T-06.1"]),
        ("- **Depends-On:** #3 (F-03), #13 (T-02.1)", [3, 13], ["F-03", "T-02.1"]),
        ("### Goal\nNo dependency line here.", [], []),
        ("- **Depends-On:** None\n- **Related:** #21", [], []),
    ],
    ids=["none", "issue-numbers", "task-code", "mixed", "no-line", "next-line-ignored"],
)
def test_parse_depends_on(task: ModuleType, body: str, nums: list[int], codes: list[str]) -> None:
    assert task.parse_depends_on(body) == (nums, codes)
