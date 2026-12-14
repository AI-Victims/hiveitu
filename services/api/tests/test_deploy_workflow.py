"""`.github/workflows/deploy.yml` adımlarının testleri: deploy sonrası bekleme döngüsü (#112) ve
deploy ayarları kontrolü (#115).

Bekleme döngüsü: adımın betiği dosyadan okunur ve gerçek `bash` ile, ulaşılamayan bir adrese
karşı çalıştırılır. İlk "Deneme" satırı okununca süreç durdurulur; testin 10 dakikalık bekleme
süresini beklemesi gerekmez.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "deploy.yml"
STEP = "- name: Health kontrolü (yeni SHA)"
UNREACHABLE = "http://127.0.0.1:9"  # discard portu: bağlantı hemen reddedilir

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("curl") is None, reason="bash ve curl gerekir"
)
# Bekleme döngüsü testleri betiği süreç grubuyla birlikte `os.killpg` ile durdurur. Windows'ta
# `os.killpg` yoktur; bu testler orada atlanır, Linux CI'da ve macOS'ta koşar (#127).
needs_killpg = pytest.mark.skipif(
    not hasattr(os, "killpg"), reason="os.killpg gerekir (Windows'ta yok, #127)"
)


def _step_script() -> str:
    """Adımın `run: |` bloğunu girintisi kaldırılmış olarak döndürür."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == STEP)
    run = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip()) + 2
    body = []
    for line in lines[run + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) < indent:
            break
        body.append(line[indent:])
    return "\n".join(body) + "\n"


def _first_attempt_line(shell_age: int, tmp_path: Path) -> str:
    """Kabuk `shell_age` sn'dir çalışıyormuş gibi betiği başlatır; ilk deneme satırını döndürür."""
    script = tmp_path / "wait.sh"
    script.write_text(f"SECONDS={shell_age}\n" + _step_script(), encoding="utf-8")
    env = {
        **os.environ,
        "API_URL": UNREACHABLE,
        "SHA": "0" * 40,
        "GITHUB_STEP_SUMMARY": os.devnull,
    }
    proc = subprocess.Popen(  # noqa: S603 (repodaki iş akışı betiği, test dizini)
        ["bash", str(script)],  # noqa: S607
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 20
        assert proc.stdout is not None
        while time.monotonic() < deadline:
            line = proc.stdout.readline()
            if line.startswith("Deneme") or line.startswith("::error::") or not line:
                return line.strip()
        return ""
    finally:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


@needs_killpg
def test_wait_log_counts_from_the_start_of_the_wait(tmp_path: Path) -> None:
    """Sayaç beklemenin başladığı andan sayar, kabuğun başından değil (M-01, #100 sonrası)."""
    line = _first_attempt_line(shell_age=700, tmp_path=tmp_path)

    m = re.match(r"Deneme 1 \((\d+)/600 sn\)", line)
    assert m, line
    # `SECONDS` tam saniye tutar: başlangıçla ilk log arasında saniye sınırı geçilirse 1 olur
    # (birebir 0 beklemek ara sıra kırılıyordu). Eski kod kabuğun yaşını (700) yazardı.
    assert int(m.group(1)) < 5, line


@needs_killpg
def test_wait_deadline_is_relative_to_the_start_of_the_wait(tmp_path: Path) -> None:
    """Kabuk 600 sn'den uzun süredir çalışıyor olsa da döngü hemen bitmez, en az bir kez dener."""
    line = _first_attempt_line(shell_age=700, tmp_path=tmp_path)

    assert line.startswith("Deneme 1 "), line


# --- Deploy ayarları kontrolü (#115) ---------------------------------------------------------
# Railway bir panel ayarını uygulamazsa (#103) yeni deploy'un kaydında alan boş kalır. Adım,
# `railway deployment list` çıktısındaki pre-deploy komutunu ve healthcheck yolunu beklenen
# değerlerle karşılaştırır (docs/deploy/railway.md §3.6). `railway` burada sahte bir betiktir.

SETTINGS_STEP = "- name: Deploy ayarlarını kontrol et (pre-deploy, healthcheck)"
PRE_DEPLOY = "alembic upgrade head"
HEALTHCHECK = "/api/v1/health"
RAILWAY_DOC = WORKFLOW.parents[2] / "docs" / "deploy" / "railway.md"

needs_jq = pytest.mark.skipif(shutil.which("jq") is None, reason="jq gerekir")


def _step_lines(step: str) -> list[str]:
    """Adımın satırları: `- name:` satırından bir sonraki adıma ya da job'a kadar."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == step)
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) <= indent
        ),
        len(lines),
    )
    return lines[start:end]


def _settings_env() -> dict[str, str]:
    """Adımın `env:` bloğundaki `EXPECTED_*` değerleri."""
    found = {}
    for line in _step_lines(SETTINGS_STEP):
        m = re.match(r"\s+(EXPECTED_\w+):\s*(.+?)\s*$", line)
        if m:
            found[m.group(1)] = m.group(2)
    return found


def _settings_script() -> str:
    lines = _step_lines(SETTINGS_STEP)
    run = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip()) + 2
    return "\n".join(line[indent:] for line in lines[run + 1 :]) + "\n"


def _deployments(pre_deploy: object = (PRE_DEPLOY,), healthcheck: object = HEALTHCHECK) -> list:
    deploy = {
        "preDeployCommand": list(pre_deploy) if isinstance(pre_deploy, tuple) else pre_deploy,
        "healthcheckPath": healthcheck,
    }
    return [{"id": "d1", "status": "SUCCESS", "meta": {"serviceManifest": {"deploy": deploy}}}]


def _check_settings(tmp_path: Path, output: object, *, cli_fails: bool = False):
    """Adımı sahte `railway` ile çalıştırır; (çıkış kodu, stdout, CLI argümanları) döner."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "out.json").write_text(
        output if isinstance(output, str) else json.dumps(output), encoding="utf-8"
    )
    fake = bin_dir / "railway"
    fake.write_text(
        '#!/bin/sh\necho "$*" > "$FAKE_DIR/args"\n'
        + ('echo "Unauthorized" >&2\nexit 1\n' if cli_fails else 'cat "$FAKE_DIR/out.json"\n'),
        encoding="utf-8",
    )
    fake.chmod(0o755)
    # Adım yalnızca sahte `railway`'i, `jq`'yu ve sistem araçlarını görsün: mesajdaki bir şey
    # yanlışlıkla komut olarak çalışırsa (ör. `alembic`) bulunamasın ve test bunu yakalasın.
    (bin_dir / "jq").symlink_to(shutil.which("jq") or "jq")
    script = tmp_path / "check.sh"
    script.write_text(_settings_script(), encoding="utf-8")
    env = {
        **os.environ,
        **_settings_env(),
        "PATH": os.pathsep.join([str(bin_dir), "/usr/bin", "/bin"]),
        "FAKE_DIR": str(tmp_path),
        "SERVICE": "api",
        "GITHUB_STEP_SUMMARY": os.devnull,
    }
    proc = subprocess.run(  # noqa: S603 (repodaki iş akışı betiği, test dizini)
        ["sh", "-e", str(script)],  # noqa: S607 (Actions'ın Alpine container'daki kabuğu)
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    args_file = tmp_path / "args"
    args = args_file.read_text(encoding="utf-8").split() if args_file.exists() else []
    return proc.returncode, proc.stdout + proc.stderr, args


def _section_3_6_table() -> dict[str, str]:
    """`docs/deploy/railway.md` §3.6 tablosundaki ayar adı → ilk `kod` değeri."""
    text = RAILWAY_DOC.read_text(encoding="utf-8")
    section = text[text.index("### 3.6") :]
    section = section[: section.index("\n## ")]
    return dict(re.findall(r"\*\*([^*]+)\*\* \| `([^`]+)`", section))


def test_settings_step_expects_the_panel_values_in_section_3_6() -> None:
    """Adımdaki beklenen değerler §3.6'daki panel tablosuyla aynı (biri unutulmasın)."""
    table = _section_3_6_table()

    assert table["Pre-deploy Command"] == PRE_DEPLOY, table
    assert table["Healthcheck Path"] == HEALTHCHECK, table
    assert _settings_env() == {
        "EXPECTED_PRE_DEPLOY": PRE_DEPLOY,
        "EXPECTED_HEALTHCHECK": HEALTHCHECK,
    }


@needs_jq
@pytest.mark.parametrize(
    "pre_deploy",
    [(PRE_DEPLOY,), PRE_DEPLOY],
    ids=["array", "string"],
)
def test_settings_check_passes_when_both_settings_are_applied(
    tmp_path: Path, pre_deploy: object
) -> None:
    """Railway komutu tek elemanlı dizi olarak verir (§3.6); düz metin de aynı komuttur."""
    code, out, args = _check_settings(tmp_path, _deployments(pre_deploy=pre_deploy))

    assert code == 0, out
    assert args == ["deployment", "list", "--service", "api", "--limit", "1", "--json"]


@needs_jq
@pytest.mark.parametrize(
    ("deployments", "missing"),
    [
        (_deployments(pre_deploy=None), "preDeployCommand"),
        (_deployments(pre_deploy=[]), "preDeployCommand"),
        (_deployments(pre_deploy=("alembic current",)), "preDeployCommand"),
        # Railway'in belgeleri dizi elemanlarının ayrı komut mu, tek komutun parçaları mı
        # olduğunu söylemiyor; bu yüzden yalnızca §3.6'daki biçim kabul edilir (M-05, #158).
        (_deployments(pre_deploy=tuple(PRE_DEPLOY.split())), "preDeployCommand"),
        (_deployments(pre_deploy=(PRE_DEPLOY, "echo bitti")), "preDeployCommand"),
        (_deployments(healthcheck=None), "healthcheckPath"),
        (_deployments(healthcheck="/health"), "healthcheckPath"),
        ([{"id": "d1", "meta": {}}], "preDeployCommand"),
    ],
    ids=[
        "pre-null",
        "pre-empty",
        "pre-wrong",
        "pre-split-array",
        "pre-two-commands",
        "health-null",
        "health-wrong",
        "no-manifest",
    ],
)
def test_settings_check_fails_when_a_setting_is_missing_or_wrong(
    tmp_path: Path, deployments: list, missing: str
) -> None:
    """#103'teki gibi ayar uygulanmazsa job kırmızı olur ve §3.6'ya yönlendirir."""
    code, out, _ = _check_settings(tmp_path, deployments)

    assert code != 0, out
    assert "::error::" in out and missing in out and "§3.6" in out, out
    # Mesajdaki bir şey kabukta komut olarak çalışmasın (ör. çift tırnak içinde ters tırnak).
    assert "not found" not in out, out


@needs_jq
@pytest.mark.parametrize(
    ("output", "cli_fails"),
    [
        ([], False),
        ("Unauthorized", False),
        ("", True),
        # `meta` nesne değil metin gelirse jq hata verir; adım mesajsız kesilmesin (M-05, #158).
        ([{"id": "d1", "meta": json.dumps(_deployments()[0]["meta"])}], False),
        ([{"id": "d1", "meta": {"serviceManifest": {"deploy": []}}}], False),
    ],
    ids=["empty-list", "not-json", "cli-error", "meta-as-text", "deploy-not-object"],
)
def test_settings_check_fails_when_the_deployment_cannot_be_read(
    tmp_path: Path, output: object, cli_fails: bool
) -> None:
    """Liste okunamazsa ayar "doğru" sayılmaz: job kırmızı olur."""
    code, out, _ = _check_settings(tmp_path, output, cli_fails=cli_fails)

    assert code != 0, out
    assert "::error::" in out and "§3.6" in out, out


def _job_lines(job: str) -> list[str]:
    """Job'un satırları: `  <job>:` satırından bir sonraki job'a kadar."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = lines.index(f"  {job}:")
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) <= 2
        ),
        len(lines),
    )
    return lines[start:end]


def test_railway_token_is_given_only_to_the_settings_check_step() -> None:
    """Token job'un tamamına değil, yalnızca Railway'i çağıran adıma verilir (M-05, #158)."""
    step = _step_lines(SETTINGS_STEP)
    rest = [line for line in _job_lines("settings") if line not in step]

    assert any(line.strip() == "RAILWAY_TOKEN: ${{ secrets.RAILWAY_TOKEN }}" for line in step), step
    assert not any("RAILWAY_TOKEN" in line for line in rest), rest
