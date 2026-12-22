"""Yük testi (#37, WBS-14.3): yerel API, ayrı veritabanı, httpx + asyncio.

NFR-03: liste ve ayrıntı sayfalarının verisi, 50 eşzamanlı kullanıcıyla isteklerin %95'i için
500 ms içinde gelmeli. Kademeler (varsayılan): 10, 25 ve 50 eşzamanlı sanal kullanıcı, her biri 60 sn.

Her sanal kullanıcı bekleme (think time) olmadan, senaryoları sırayla döner: GET /health, katalog
listesi, katalog arama, ders ayrıntısı, dilekçe listesi, POST /auth/login. Bekleme olmaması gerçek
kullanıcıdan daha sert bir yüktür. Sonuçlar senaryo bazında ve toplam olarak JSON'a yazılır.

Yalnızca YEREL ve ayrı bir veritabanında çalışır; `/health` `env: prod` dönerse durur.
Giriş ucunda istek sınırı vardır (IP başına 5 dakikada 50): 429 yanıtları hata sayılmaz,
"rate_limited" olarak ayrıca sayılır. Her kademeden önce API yeniden başlatılır (sayaçlar sıfırlanır).

Kullanım (repo kökünden; ortam kurulumu: docs/qa/test-report.md §6.2):

    services/api/.venv/bin/python docs/qa/test-rounds/load_test.py \\
        --base-url http://localhost:8000 --local-db hiveitu_load \\
        --compose-file docker-compose.yml --compose-file <override.yml> \\
        --out docs/qa/test-rounds/load_local_2026-12-21.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from typing import Any

import httpx
from qa_hazirlik import data, prepare

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

NFR_P95_MS = 500
NFR_USERS = 50
NFR_SCENARIOS = ("katalog_liste", "katalog_arama", "ders_ayrinti", "dilekce_liste")
SEARCH_TERMS = ["yük", "Dersi 1", "YUK 2", "Öğretim", "103"]


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, max(0, round(q / 100 * len(s) + 0.5) - 1))]


class Vu:
    """Bir sanal kullanıcı: kendi hesabıyla senaryoları sırayla çağırır."""

    def __init__(
        self, client: httpx.AsyncClient, acct: dict[str, str], ctx: dict[str, Any]
    ):
        self.c, self.acct, self.ctx = client, acct, ctx
        self.auth = {"Authorization": f"Bearer {acct['token']}"}

    def requests(self) -> list[tuple[str, str, str, dict[str, Any]]]:
        ctx = self.ctx
        return [
            ("health", "GET", "/health", {}),
            (
                "katalog_liste",
                "GET",
                "/courses",
                {"params": {"limit": 20}, "headers": self.auth},
            ),
            (
                "katalog_arama",
                "GET",
                "/courses",
                {
                    "params": {"q": random.choice(SEARCH_TERMS), "limit": 20},
                    "headers": self.auth,
                },
            ),
            (
                "ders_ayrinti",
                "GET",
                f"/courses/{ctx['course_id']}",
                {"headers": self.auth},
            ),
            (
                "dilekce_liste",
                "GET",
                "/petitions",
                {
                    "params": {"course_id": ctx["course_id"], "limit": 20},
                    "headers": self.auth,
                },
            ),
            (
                "giris",
                "POST",
                "/auth/login",
                {
                    "json": {
                        "email": self.acct["email"],
                        "password": self.acct["password"],
                        "client": "web",
                    }
                },
            ),
        ]


async def run_vu(
    vu: Vu, deadline: float, samples: list[tuple[str, int, float]], offset: int
) -> None:
    i = offset
    while time.perf_counter() < deadline:
        plan = vu.requests()
        name, method, path, kw = plan[i % len(plan)]
        i += 1
        t0 = time.perf_counter()
        try:
            r = await vu.c.request(method, path, **kw)
            status = r.status_code
        except httpx.HTTPError:
            status = 0
        samples.append((name, status, (time.perf_counter() - t0) * 1000))


def summarize(samples: list[tuple[str, int, float]], seconds: float) -> dict[str, Any]:
    out: dict[str, Any] = {}
    names = sorted({s[0] for s in samples}) + ["toplam"]
    for name in names:
        rows = [s for s in samples if name in ("toplam", s[0])]
        ok = [s[2] for s in rows if 200 <= s[1] < 300]
        limited = sum(1 for s in rows if s[1] == 429)
        errors = sum(1 for s in rows if not (200 <= s[1] < 300) and s[1] != 429)
        errs_by_status: dict[str, int] = {}
        for s in rows:
            if not (200 <= s[1] < 300) and s[1] != 429:
                errs_by_status[str(s[1])] = errs_by_status.get(str(s[1]), 0) + 1
        total = len(rows)
        out[name] = {
            "requests": total,
            "ok": len(ok),
            "rate_limited": limited,
            "errors": errors,
            "error_rate_pct": round(100 * errors / total, 2) if total else 0.0,
            "errors_by_status": errs_by_status,
            "rps": round(total / seconds, 1),
            "latency_ms": {
                "p50": round(pct(ok, 50), 1),
                "p95": round(pct(ok, 95), 1),
                "p99": round(pct(ok, 99), 1),
                "mean": round(statistics.fmean(ok), 1) if ok else 0.0,
                "max": round(max(ok), 1) if ok else 0.0,
            },
        }
    return out


async def run_tier(
    base: str, accounts: list[dict[str, str]], vus: int, seconds: int, ctx: dict
):
    limits = httpx.Limits(max_connections=vus + 10, max_keepalive_connections=vus + 10)
    async with httpx.AsyncClient(
        base_url=base + "/api/v1", timeout=30, limits=limits
    ) as c:
        # Isınma: bağlantılar ve ilk çağrılar ölçüme girmesin.
        for a in accounts:
            await c.get(
                "/courses",
                params={"limit": 1},
                headers={"Authorization": f"Bearer {a['token']}"},
            )
        samples: list[tuple[str, int, float]] = []
        t0 = time.perf_counter()
        deadline = t0 + seconds
        users = [Vu(c, accounts[i % len(accounts)], ctx) for i in range(vus)]
        await asyncio.gather(
            *(run_vu(u, deadline, samples, i) for i, u in enumerate(users))
        )
        elapsed = time.perf_counter() - t0
    return summarize(samples, elapsed), elapsed


def restart_api(compose: list[str], base: str) -> None:
    dc = ["docker", "compose", *[x for f in compose for x in ("-f", f)]]
    subprocess.run([*dc, "restart", "api"], check=True, capture_output=True)
    for _ in range(60):
        try:
            if httpx.get(base + "/api/v1/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise RuntimeError("API yeniden başladıktan sonra /health yanıt vermedi")


def host_info(compose: list[str]) -> dict[str, Any]:
    info: dict[str, Any] = {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "httpx": httpx.__version__,
    }
    p = subprocess.run(
        [
            "docker",
            "info",
            "--format",
            "{{.NCPU}} CPU, {{.MemTotal}} bayt, Docker {{.ServerVersion}}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    info["docker"] = p.stdout.strip()
    p = subprocess.run(
        ["sysctl", "-n", "machdep.cpu.brand_string"],
        capture_output=True,
        text=True,
        check=False,
    )
    info["cpu"] = p.stdout.strip()
    return info


def main() -> int:
    p = argparse.ArgumentParser(description="HiveITU yük testi (#37)")
    p.add_argument("--base-url", required=True)
    p.add_argument(
        "--local-db", required=True, help="Ayrı yerel veritabanı (ör. hiveitu_load)"
    )
    p.add_argument("--compose-file", action="append", default=[])
    p.add_argument("--out", required=True)
    p.add_argument("--duration", type=int, default=60, help="Kademe süresi (sn)")
    p.add_argument(
        "--levels", default="10,25,50", help="Eşzamanlı kullanıcı kademeleri"
    )
    args = p.parse_args()
    if args.local_db.rstrip("_").endswith("hiveitu") or args.local_db == "hiveitu":
        raise SystemExit("DUR: geliştirme veritabanı kullanılamaz.")

    started = datetime.now(UTC)
    rg = prepare(args.base_url, args.local_db, args.compose_file)
    accounts = []
    for key in ("ogrenci-a", "ogrenci-b", "ogrenci-c", "ogrenci-d"):
        u = rg.U(key)
        u.login()
        accounts.append({"email": u.email, "password": u.password, "token": u.access})
    ctx = {"course_id": data()["course"]["id"]}
    health = httpx.get(args.base_url + "/api/v1/health", timeout=5).json()
    counts = {
        "courses": len(rg.U("ogrenci-a").all("/courses")),
        "petitions": len(data()["petition_ids"]),
        "accounts": len(accounts),
    }
    print(f"Hazırlık tamam: {counts}", flush=True)

    tiers = []
    for vus in [int(x) for x in args.levels.split(",")]:
        restart_api(args.compose_file, args.base_url)
        # Yeniden başlatma yalnızca sayaçları sıfırlar; token'lar JWT, geçerli kalır.
        print(f"== {vus} eşzamanlı kullanıcı, {args.duration} sn ==", flush=True)
        res, elapsed = asyncio.run(
            run_tier(args.base_url, accounts, vus, args.duration, ctx)
        )
        for name, m in res.items():
            lm = m["latency_ms"]
            print(
                f"  {name:14} n={m['requests']:6} hata=%{m['error_rate_pct']:<5} 429={m['rate_limited']:<5} "
                f"p50={lm['p50']:>7} p95={lm['p95']:>7} p99={lm['p99']:>7} ms",
                flush=True,
            )
        tiers.append(
            {"concurrent_users": vus, "seconds": round(elapsed, 1), "scenarios": res}
        )

    top = next(
        t
        for t in tiers
        if t["concurrent_users"] == max(t["concurrent_users"] for t in tiers)
    )
    nfr = {
        "id": "NFR-03",
        "target": f"liste/ayrıntı verisinde p95 ≤ {NFR_P95_MS} ms, {NFR_USERS} eşzamanlı kullanıcı",
        "measured_at_users": top["concurrent_users"],
        "scenarios": {
            n: {
                "p95_ms": top["scenarios"][n]["latency_ms"]["p95"],
                "error_rate_pct": top["scenarios"][n]["error_rate_pct"],
                "pass": top["scenarios"][n]["latency_ms"]["p95"] <= NFR_P95_MS
                and top["scenarios"][n]["error_rate_pct"] == 0,
            }
            for n in NFR_SCENARIOS
        },
    }
    nfr["pass"] = top["concurrent_users"] >= NFR_USERS and all(
        v["pass"] for v in nfr["scenarios"].values()
    )
    out = {
        "issue": 37,
        "kind": "load",
        "date": started.strftime("%Y-%m-%d"),
        "started_at": started.isoformat().replace("+00:00", "Z"),
        "environment": {
            "base_url": args.base_url,
            "health": health,
            "local_db": args.local_db,
            "llm": "fake",
            "api": "tek uvicorn süreci (Docker, --workers yok), yük üreticisiyle aynı makinede",
            "host": host_info(args.compose_file),
            "seed": counts,
        },
        "method": {
            "model": "kapalı döngü, bekleme yok; her sanal kullanıcı senaryoları sırayla döner",
            "accounts": "4 öğrenci hesabı, sanal kullanıcılar bu hesapları paylaşır",
            "latency_basis": "yalnızca 2xx yanıtlar; 429 ve hatalar ayrıca sayılır",
            "restart_between_tiers": True,
        },
        "tiers": tiers,
        "nfr": nfr,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"NFR-03: {'GEÇTİ' if nfr['pass'] else 'KALDI'} → {args.out}")
    return 0 if nfr["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
