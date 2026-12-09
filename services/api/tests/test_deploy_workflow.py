"""`.github/workflows/deploy.yml` deploy sonrası bekleme döngüsünün testi (#112).

Adımın betiği dosyadan okunur ve gerçek `bash` ile, ulaşılamayan bir adrese karşı çalıştırılır.
İlk "Deneme" satırı okununca süreç durdurulur; testin 10 dakikalık bekleme süresini beklemesi
gerekmez.
"""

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


def test_wait_log_counts_from_the_start_of_the_wait(tmp_path: Path) -> None:
    """Sayaç beklemenin başladığı andan sayar, kabuğun başından değil (M-01, #100 sonrası)."""
    line = _first_attempt_line(shell_age=700, tmp_path=tmp_path)

    m = re.match(r"Deneme 1 \((\d+)/600 sn\)", line)
    assert m, line
    # `SECONDS` tam saniye tutar: başlangıçla ilk log arasında saniye sınırı geçilirse 1 olur
    # (birebir 0 beklemek ara sıra kırılıyordu). Eski kod kabuğun yaşını (700) yazardı.
    assert int(m.group(1)) < 5, line


def test_wait_deadline_is_relative_to_the_start_of_the_wait(tmp_path: Path) -> None:
    """Kabuk 600 sn'den uzun süredir çalışıyor olsa da döngü hemen bitmez, en az bir kez dener."""
    line = _first_attempt_line(shell_age=700, tmp_path=tmp_path)

    assert line.startswith("Deneme 1 "), line
