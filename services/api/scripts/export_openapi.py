"""FastAPI uygulamasından OpenAPI şemasını üretir → contracts/openapi.json

Kullanım (services/api klasöründen veya repo kökünden):
    python services/api/scripts/export_openapi.py          # dosyayı yaz
    python services/api/scripts/export_openapi.py --check  # güncel değilse exit 1 (CI)

Bu dosya ÜRETİLİR; elle düzenleme. Merge conflict olursa: rebase'i tamamla ve yeniden üret.
"""

import argparse
import json
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]
OUT = REPO_ROOT / "contracts" / "openapi.json"

sys.path.insert(0, str(API_DIR))
for _stream in (sys.stdout, sys.stderr):
    _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]  # Windows konsolu

from app.main import create_app  # noqa: E402


def render() -> str:
    spec = create_app().openapi()
    return json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Yazma, yalnızca farkı kontrol et")
    args = parser.parse_args()

    content = render()
    current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""

    if args.check:
        if current != content:
            print(
                "::error::contracts/openapi.json güncel değil. "
                "`python services/api/scripts/export_openapi.py` çalıştırıp commit et.",
                file=sys.stderr,
            )
            return 1
        print("OpenAPI sözleşmesi güncel.")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"Yazıldı: {OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
