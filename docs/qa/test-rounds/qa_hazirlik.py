"""Yük ve güvenlik testleri (#37) için ortak hazırlık: hesaplar, katalog, dilekçeler.

`regresyon_api.py`'deki yardımcıları (hesap açma, rol atama, CSV ile ders yükleme) yeniden kullanır;
yalnızca YEREL ve ayrı bir veritabanında çalışır (`--local-db`). Railway'e istek göndermez:
`/health` `env: prod` dönerse durur.
"""

from __future__ import annotations

import argparse
import importlib
import random
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
rg: ModuleType = importlib.import_module("regresyon_api")

COURSES = 300
PETITIONS = 40


def prepare(
    base_url: str, local_db: str, compose_files: list[str], tag: str | None = None
) -> ModuleType:
    """Boş veritabanında admin + rol hesaplarını açar, katalog ve dilekçeleri doldurur."""
    ns = argparse.Namespace(
        base_url=base_url,
        local_db=local_db,
        compose_file=compose_files,
        accounts=None,
        register_remote=False,
        admin_email=None,
        tag=tag,
    )
    rg.R = rg.Run(ns)
    rg.HTTP = rg.client()
    health = rg.HTTP.get("/health").json()
    if health.get("env") == "prod" or not local_db:
        raise SystemExit(
            "DUR: yalnızca yerel, ayrı veritabanında çalışır (env=prod reddedilir)."
        )
    rg.setup_admin()
    rg.setup_accounts()
    seed_catalog()
    seed_petitions()
    return rg


def seed_catalog() -> None:
    rows = ["course_code,course_name,crn,instructor"]
    crn = 40000
    for i in range(COURSES):
        code = f"YUK {100 + i}"
        for j in range(2):
            crn += 1
            rows.append(f"{code},Yük Testi Dersi {i},{crn},Öğretim Üyesi {i}-{j}")
    r = rg.import_csv(rg.U("admin"), rows, f"yuk-{rg.R.tag}", f"Yük {rg.R.tag}", True)
    rg.need(r, 200, "ders yükleme")


def seed_petitions() -> None:
    course = rg.find_course(rg.U("ogrenci-a"), "YUK 100")
    rg.R.data["course"] = course
    users = [rg.U(k) for k in ("ogrenci-a", "ogrenci-b", "ogrenci-c", "ogrenci-d")]
    ids = []
    for i in range(PETITIONS):
        u = users[i % len(users)]
        typ = random.choice(["quota_increase", "new_section"])
        r = u.post(
            "/petitions",
            json={
                "type": typ,
                "course_id": course["id"],
                "title": f"Yük {i}",
                "body": "Gerekçe.",
            },
        )
        ids.append(rg.need(r, 201, "dilekçe")["id"])
    rg.R.data["petition_ids"] = ids


def data() -> dict[str, Any]:
    return rg.R.data
