"""`.github/workflows/deploy.yml` adımlarının testleri: deploy sonrası bekleme döngüsü (#112) ve
deploy ayarları kontrolü (#115).

Bekleme döngüsü: adımın betiği dosyadan okunur ve gerçek `bash` ile, ulaşılamayan bir adrese
karşı çalıştırılır. İlk "Deneme" satırı okununca süreç durdurulur; testin 10 dakikalık bekleme
süresini beklemesi gerekmez.
"""

import functools
import http.server
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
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


def _bash_runs_scripts(bash: str = "bash") -> bool:
    """`bash` dosyadaki bir betiği ortam değişkenleriyle çalıştırabiliyor mu?

    Windows'ta PATH'te önce WSL'in `System32` altındaki `bash.exe`'si bulunabilir: Windows
    yolundaki betiği açamaz ve testin ortam değişkenlerini almaz. Git Bash, Linux ve macOS'ta
    `True` döner.
    """
    with tempfile.TemporaryDirectory() as directory:
        script = Path(directory) / "probe.sh"
        # `newline`: Windows'ta varsayılan CRLF'dir; bash `\r`'yi komutun parçası sayar.
        script.write_text('printf %s "$HIVEITU_PROBE"\n', encoding="utf-8", newline="\n")
        try:
            proc = subprocess.run(  # noqa: S603 (test dizinindeki sabit betik)
                [bash, str(script)],
                env={**os.environ, "HIVEITU_PROBE": "ok"},
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
    return proc.returncode == 0 and proc.stdout == "ok"


# İş akışı adımını dosyadan gerçek bash'le çalıştıran testler. Böyle bir bash yoksa (ör. Windows'ta
# yalnızca WSL'in bash.exe'si varsa) atlanır; CI'da (Linux) ve macOS'ta koşar.
needs_script_bash = pytest.mark.skipif(
    not _bash_runs_scripts(), reason="dosyadaki betiği çalıştırabilen bash gerekir (Git Bash)"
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


def _settings_env(step: str = SETTINGS_STEP) -> dict[str, str]:
    """Adımın `env:` bloğundaki `EXPECTED_*` değerleri."""
    found = {}
    for line in _step_lines(step):
        m = re.match(r"\s+(EXPECTED_\w+):\s*(.+?)\s*$", line)
        if m:
            found[m.group(1)] = m.group(2)
    return found


def _settings_script(step: str = SETTINGS_STEP) -> str:
    lines = _step_lines(step)
    run = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip()) + 2
    return "\n".join(line[indent:] for line in lines[run + 1 :]) + "\n"


def _deployments(pre_deploy: object = (PRE_DEPLOY,), healthcheck: object = HEALTHCHECK) -> list:
    deploy = {
        "preDeployCommand": list(pre_deploy) if isinstance(pre_deploy, tuple) else pre_deploy,
        "healthcheckPath": healthcheck,
    }
    return [{"id": "d1", "status": "SUCCESS", "meta": {"serviceManifest": {"deploy": deploy}}}]


def _check_settings(
    tmp_path: Path,
    output: object,
    *,
    cli_fails: bool = False,
    step: str = SETTINGS_STEP,
    service: str = "api",
):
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
    script.write_text(_settings_script(step), encoding="utf-8")
    env = {
        **os.environ,
        **_settings_env(step),
        "PATH": os.pathsep.join([str(bin_dir), "/usr/bin", "/bin"]),
        "FAKE_DIR": str(tmp_path),
        "SERVICE": service,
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


# --- Web servisi (#243) ---------------------------------------------------------------------------
# Web, API ile aynı workflow'da, aynı kurallarla deploy edilir: `changes` job'u iki servise de
# bakar, `deploy-web` yalnızca web değiştiyse çalışır, `verify-web` `/version.json`'da yeni SHA'yı
# bekler. API job'ları değişmez.

WEB_STEP = "- name: Web kontrolü (yeni SHA)"


def _job_text(job: str) -> str:
    return "\n".join(_job_lines(job))


def test_changes_job_reports_api_and_web() -> None:
    text = _job_text("changes")

    assert "api: ${{ steps.diff.outputs.api }}" in text
    assert "web: ${{ steps.webdiff.outputs.web }}" in text
    assert "--service web" in text
    assert "WEB_URL: ${{ vars.RAILWAY_WEB_URL }}" in text


def test_manual_dispatch_passes_the_requested_service() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "options: [all, api, web]" in text
    assert text.count('--requested "$REQUESTED"') == 2
    assert "REQUESTED: ${{ inputs.target || 'all' }}" in text


def test_api_jobs_still_run_only_when_the_api_changed() -> None:
    assert "if: needs.changes.outputs.api == 'true'" in _job_text("deploy")
    assert "needs: [changes, deploy]" in _job_text("settings")
    assert "needs: [changes, deploy]" in _job_text("verify")


def test_web_deploy_runs_only_when_the_web_changed() -> None:
    text = _job_text("deploy-web")

    assert "needs.changes.outputs.web == 'true'" in text
    assert "container: ghcr.io/railwayapp/cli:5.77.2" in text


def test_web_deploy_waits_for_the_api_to_go_live() -> None:
    """API ve web aynı merge'de değişirse web, API'nin yeni sürümü görüldükten sonra çıkar.

    API değişmediyse `deploy` ve `verify` atlanır ve web hemen deploy edilir. API'nin deploy'u
    düşerse `verify` "skipped" olur; bu yüzden ikisine de bakılır. Biri düşerse web de çıkmaz
    (ikisi tutarlı kalır, sonraki çalışma yakalar).
    """
    lines = [line.strip() for line in _job_lines("deploy-web")]

    assert "needs: [changes, deploy, verify]" in lines
    assert (
        "if: ${{ !cancelled() && needs.changes.outputs.web == 'true'"
        " && needs.deploy.result != 'failure' && needs.verify.result != 'failure' }}"
    ) in lines


def test_web_deploy_writes_git_sha_before_uploading_the_repo_root() -> None:
    lines = _job_lines("deploy-web")
    service = "--service \"${{ vars.RAILWAY_WEB_SERVICE || 'web' }}\""
    set_sha = next(i for i, line in enumerate(lines) if "railway variable set" in line)
    upload = next(i for i, line in enumerate(lines) if "railway up" in line)

    assert set_sha < upload
    assert service in lines[set_sha] and "--skip-deploys" in lines[set_sha]
    assert lines[upload].strip() == f"run: railway up . --path-as-root {service} --ci"
    # Web imajının build bağlamı repo kökü (apps/web/Dockerfile): services/api'den yüklenmez.
    assert not any("working-directory" in line for line in lines)


def test_web_verify_waits_for_the_new_web_deploy() -> None:
    text = _job_text("verify-web")

    assert "needs: [changes, deploy-web]" in text
    assert "WEB_URL: ${{ vars.RAILWAY_WEB_URL }}" in text


def test_web_verify_runs_when_the_api_jobs_were_skipped() -> None:
    # Örtük success() bütün zincire bakar: yalnızca web değiştiğinde `deploy` ve `verify`
    # "skipped" olur ve koşulsuz bir verify-web de atlanır (#260 incelemesi). Kontrol yalnızca
    # web deploy'unun kendi sonucuna bağlı olmalı.
    assert "if: ${{ !cancelled() && needs.deploy-web.result == 'success' }}" in _job_text(
        "verify-web"
    )


def test_railway_token_is_only_in_jobs_that_call_railway() -> None:
    for job in ("changes", "verify", "verify-web"):
        assert "RAILWAY_TOKEN" not in _job_text(job), job
    for job in ("deploy", "deploy-web"):
        assert "RAILWAY_TOKEN: ${{ secrets.RAILWAY_TOKEN }}" in _job_text(job), job


# --- Web deploy ayarları (#312) -------------------------------------------------------------------
# API'deki `settings` job'unun web karşılığı: web'in pre-deploy'u yok, yalnızca healthcheck yolu
# (§3.4 adım 4) kontrol edilir. Railway bu alanı web'in deploy kaydında da aynı yerde tutuyor
# (2026-12-18, son web deploy'u: `healthcheckPath` = `/healthz`, `preDeployCommand` = `null`).
WEB_SETTINGS_STEP = "- name: Web deploy ayarlarını kontrol et (healthcheck)"
WEB_HEALTHCHECK = "/healthz"


def _web_deployments(healthcheck: object = WEB_HEALTHCHECK) -> list:
    return _deployments(pre_deploy=None, healthcheck=healthcheck)


def _check_web_settings(tmp_path: Path, output: object, *, cli_fails: bool = False):
    return _check_settings(
        tmp_path, output, cli_fails=cli_fails, step=WEB_SETTINGS_STEP, service="web"
    )


def test_web_settings_step_expects_the_healthcheck_in_section_3_4() -> None:
    """Adımdaki beklenen yol §3.4'teki panel ayarıyla aynı (biri unutulmasın)."""
    text = RAILWAY_DOC.read_text(encoding="utf-8")
    section = text[text.index("### 3.4") : text.index("### 3.5")]

    assert f"**Settings → Deploy → Healthcheck Path:** `{WEB_HEALTHCHECK}`" in section
    assert _settings_env(WEB_SETTINGS_STEP) == {"EXPECTED_HEALTHCHECK": WEB_HEALTHCHECK}


@needs_jq
def test_web_settings_check_passes_when_the_healthcheck_is_applied(tmp_path: Path) -> None:
    code, out, args = _check_web_settings(tmp_path, _web_deployments())

    assert code == 0, out
    assert args == ["deployment", "list", "--service", "web", "--limit", "1", "--json"]


@needs_jq
@pytest.mark.parametrize(
    "deployments",
    [
        _web_deployments(healthcheck=None),
        _web_deployments(healthcheck="/api/v1/health"),
        [{"id": "d1", "meta": {}}],
    ],
    ids=["health-null", "health-wrong", "no-manifest"],
)
def test_web_settings_check_fails_when_the_healthcheck_is_missing_or_wrong(
    tmp_path: Path, deployments: list
) -> None:
    """Healthcheck uygulanmazsa Railway yeni web sürümünü hazır olmadan yayına alabilir."""
    code, out, _ = _check_web_settings(tmp_path, deployments)

    assert code != 0, out
    assert "::error::" in out and "healthcheckPath" in out and "§3.4" in out, out
    assert "not found" not in out, out


@needs_jq
@pytest.mark.parametrize(
    ("output", "cli_fails"),
    [
        ([], False),
        ("Unauthorized", False),
        ("", True),
        ([{"id": "d1", "meta": {"serviceManifest": {"deploy": []}}}], False),
    ],
    ids=["empty-list", "not-json", "cli-error", "deploy-not-object"],
)
def test_web_settings_check_fails_when_the_deployment_cannot_be_read(
    tmp_path: Path, output: object, cli_fails: bool
) -> None:
    code, out, _ = _check_web_settings(tmp_path, output, cli_fails=cli_fails)

    assert code != 0, out
    assert "::error::" in out and "§3.4" in out, out


def test_web_settings_job_runs_after_the_web_deploy_even_when_api_jobs_were_skipped() -> None:
    # verify-web gibi: yalnızca web değiştiğinde API job'ları atlanır; örtük success() bu job'u
    # da atlardı. Yalnızca web deploy'unun kendi sonucuna bağlı.
    lines = [line.strip() for line in _job_lines("settings-web")]

    assert "needs: [changes, deploy-web]" in lines
    assert "if: ${{ !cancelled() && needs.deploy-web.result == 'success' }}" in lines
    assert "container: ghcr.io/railwayapp/cli:5.77.2" in lines
    assert "SERVICE: ${{ vars.RAILWAY_WEB_SERVICE || 'web' }}" in lines


def test_railway_token_is_given_only_to_the_web_settings_check_step() -> None:
    step = _step_lines(WEB_SETTINGS_STEP)
    rest = [line for line in _job_lines("settings-web") if line not in step]

    assert any(line.strip() == "RAILWAY_TOKEN: ${{ secrets.RAILWAY_TOKEN }}" for line in step), step
    assert not any("RAILWAY_TOKEN" in line for line in rest), rest


def _web_step_script() -> str:
    lines = _step_lines(WEB_STEP)
    run = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip()) + 2
    return "\n".join(line[indent:] for line in lines[run + 1 :]) + "\n"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 (üst sınıfın imzası)
        pass


@pytest.fixture
def web_server(tmp_path: Path):
    """`/version.json`'ı sunan yerel bir HTTP sunucusu; (adres, dizin) döner."""
    root = tmp_path / "srv"
    root.mkdir()
    handler = functools.partial(_QuietHandler, directory=str(root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", root
    finally:
        server.shutdown()
        server.server_close()


def _run_web_step(tmp_path: Path, **env: str) -> subprocess.CompletedProcess[str]:
    script = tmp_path / "web.sh"
    script.write_text(_web_step_script(), encoding="utf-8", newline="\n")  # Windows'ta da LF
    return subprocess.run(  # noqa: S603 (repodaki iş akışı betiği, test dizini)
        ["bash", str(script)],  # noqa: S607
        env={**os.environ, "GITHUB_STEP_SUMMARY": os.devnull, **env},
        capture_output=True,
        text=True,
        timeout=30,
    )


@needs_jq
@needs_script_bash
def test_web_check_passes_when_version_json_has_the_new_sha(tmp_path: Path, web_server) -> None:
    url, root = web_server
    sha = "a" * 40
    (root / "version.json").write_text(json.dumps({"commit": sha}), encoding="utf-8")

    proc = _run_web_step(tmp_path, WEB_URL=url, SHA=sha)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert sha in proc.stdout


@needs_script_bash
def test_web_check_fails_without_the_web_address(tmp_path: Path) -> None:
    proc = _run_web_step(tmp_path, WEB_URL="", SHA="a" * 40)

    assert proc.returncode != 0
    assert "::error::" in proc.stdout and "RAILWAY_WEB_URL" in proc.stdout


# `_bash_runs_scripts` kontrolünün testleri. Sahte "bash"lar `/bin/sh` betiğidir; çalıştırılabilir
# betik POSIX ister (Windows'ta atlanır, kontrolün kendisi orada da çalışır).
needs_posix = pytest.mark.skipif(os.name != "posix", reason="sahte bash için POSIX gerekir")


def _fake_bash(tmp_path: Path, body: str) -> str:
    fake = tmp_path / "fake-bash"
    fake.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    fake.chmod(0o755)
    return str(fake)


@needs_posix
def test_bash_probe_accepts_a_bash_that_runs_the_script_with_the_environment(
    tmp_path: Path,
) -> None:
    assert _bash_runs_scripts(_fake_bash(tmp_path, 'exec /bin/sh "$1"')) is True


@needs_posix
@pytest.mark.parametrize(
    "body",
    [
        'echo "/bin/bash: $1: No such file or directory" >&2; exit 127',  # WSL bash.exe gibi
        'exec env -i /bin/sh "$1"',  # betiği çalıştırıyor ama ortam değişkenlerini almıyor
    ],
    ids=["cannot-open-the-script", "drops-the-environment"],
)
def test_bash_probe_rejects_a_bash_that_cannot_run_the_script(tmp_path: Path, body: str) -> None:
    assert _bash_runs_scripts(_fake_bash(tmp_path, body)) is False


def test_bash_probe_rejects_a_missing_bash(tmp_path: Path) -> None:
    assert _bash_runs_scripts(str(tmp_path / "no-such-bash")) is False


def test_web_step_tests_need_a_bash_that_runs_scripts() -> None:
    for test in (
        test_web_check_passes_when_version_json_has_the_new_sha,
        test_web_check_fails_without_the_web_address,
    ):
        assert needs_script_bash.mark in getattr(test, "pytestmark", []), test.__name__


@pytest.fixture
def windows_newlines(monkeypatch: pytest.MonkeyPatch) -> None:
    """`Path.write_text`'i Windows gibi yapar: `newline` verilmezse `\\n` → `\\r\\n` yazılır."""
    original = Path.write_text

    def write_text(self: Path, data: str, encoding=None, errors=None, newline=None) -> int:
        if newline is None:
            data, newline = data.replace("\n", "\r\n"), ""
        return original(self, data, encoding=encoding, errors=errors, newline=newline)

    monkeypatch.setattr(Path, "write_text", write_text)


@needs_script_bash
def test_bash_probe_writes_the_script_with_unix_newlines(windows_newlines: None) -> None:
    assert _bash_runs_scripts() is True


@needs_script_bash
def test_web_step_script_is_written_with_unix_newlines(
    tmp_path: Path, windows_newlines: None
) -> None:
    proc = _run_web_step(tmp_path, WEB_URL="", SHA="a" * 40)

    assert "::error::" in proc.stdout and "RAILWAY_WEB_URL" in proc.stdout
