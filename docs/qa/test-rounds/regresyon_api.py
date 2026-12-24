"""API regresyonu (#50): başlığında ⏳ olmayan P1 ve P2 senaryoları, API üzerinden.

Senaryolar: `docs/qa/manual-test-cases.md` §5; beklenen API yanıtları §7.3 ve §8. Tur 1 betiğinin
(`2026-12-07-tur1.py`) genişletilmiş hâlidir. Sonuçlar `docs/qa/regression.md`'ye ve
`docs/qa/test-rounds/` altındaki JSON'a yazılır.

Kullanım (repo kökünden):

    # Yerel prova: API docker compose'da, ayrı bir veritabanıyla (ayrıntı: regression.md §2)
    services/api/.venv/bin/python docs/qa/test-rounds/regresyon_api.py \\
        --base-url http://localhost:8000 --local-db hiveitu_regr \\
        --compose-file docker-compose.yml --compose-file <override.yml> --out sonuc.json

    # Railway (prod): hesaplar önceden açılmış ve doğrulanmış olmalı (regression.md §3)
    REGR_ADMIN_PASSWORD=... services/api/.venv/bin/python docs/qa/test-rounds/regresyon_api.py \\
        --base-url https://<api> --admin-email <admin> --accounts hesaplar.json --out sonuc.json

- **Hedef** `--base-url` ile seçilir. `--local-db` yalnızca yerelde verilir; yerelde betik
  hesapları kendisi açar (doğrulama token'ı API konteynerinin logundan okunur), ilk admin'i
  `manage_users.py` ile atar, kulüpleri konteyner içinden açar ve yalnızca-yerel adımları
  (SQL, boş katalog, boş takvim, log kontrolleri) çalıştırır. `/health` `env: prod` dönerse
  `--local-db` reddedilir.
- **Rol hesapları** admin uçlarıyla hazırlanır (`PUT /admin/users/{id}/roles`, `/demo`).
- **MT-US17-01** güncel dönemi değiştirir: en sonda, tek başına çalışır. `--skip-us17-01` ile
  atlanır, `--only-us17-01` ile ayrıca çalıştırılır.
- Bir senaryoda beklenmeyen sonuç çıkarsa senaryo "kaldı" olur ve betik devam eder.
  Çıkış kodu: hepsi geçtiyse 0, değilse 1.
- Şifre ve token ekrana veya JSON'a yazılmaz. `--accounts` dosyası commit edilmez.
"""

# Test betiği: docker çağrıları sabit argümanlarla; SQL yalnızca betiğin ürettiği adreslerle.
# Uzun beklenen-sonuç metinleri ve PDF nesneleri tek satırda kalır (E501).
# ruff: noqa: E501, S105, S106, S311, S603, S607, S608, SIM102

from __future__ import annotations

import argparse
import concurrent.futures
import getpass
import json
import os
import random
import re
import secrets
import string
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

MSG = {
    "creds": "E-posta adresi veya şifre hatalı.",
    "pw": "Şifre hatalı.",
    "exists": "Bu adresle zaten bir hesap var. Giriş yapabilirsiniz.",
    "not_verified": "Giriş yapmadan önce e-posta adresinizi doğrulayın.",
    "expired_sent": "Doğrulama linkinin süresi doldu. Yeni bir link e-posta adresinize gönderildi.",
    "invalid": "Doğrulama linki geçersiz.",
    "session": "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.",
    "suspended": "Hesabınız askıya alındı.",
    "domain": "Yalnızca @itu.edu.tr uzantılı adreslerle kayıt olunabilir.",
    "not_covered": "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı.",
}
ROLE_ACCOUNTS = [
    "ogrenci-a",
    "ogrenci-b",
    "ogrenci-c",
    "moderator-x",
    "kulup-temsilcisi",
    "demo",
    "ogrenci-d",
]


class Skip(Exception):
    """Senaryo bu ortamda çalıştırılamaz; nedeni kayda yazılır."""


# ---------------------------------------------------------------------------
# Çalışma durumu
# ---------------------------------------------------------------------------
class Run:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.api = args.base_url.rstrip("/") + "/api/v1"
        self.local = bool(args.local_db)
        self.tag = args.tag or datetime.now(UTC).strftime("%m%d%H%M")
        self.dc = ["docker", "compose"] + sum((["-f", f] for f in args.compose_file), [])
        self.results: list[dict[str, Any]] = []
        self.scenarios: list[dict[str, Any]] = []
        self.cur = "(hazırlık)"
        self.users: dict[str, User] = {}
        self.data: dict[str, Any] = {}
        self.expect_notif: list[tuple[str, str, str, int, int]] = []
        self.accounts: dict[str, dict[str, str]] = {}
        if args.accounts:
            with open(args.accounts, encoding="utf-8") as f:
                self.accounts = json.load(f)


R: Run


def client() -> httpx.Client:
    return httpx.Client(base_url=R.api, timeout=90)


HTTP: httpx.Client


def check(step: str, expected: str, actual: Any, ok: bool | None) -> bool:
    R.results.append(
        {
            "scenario": R.cur,
            "step": step,
            "expected": expected,
            "actual": str(actual),
            "ok": None if ok is None else bool(ok),
        }
    )
    mark = {True: "  ✓", False: "  ✗", None: "  –"}[None if ok is None else bool(ok)]
    print(f"{mark} {step}: {actual}" if ok is not True else f"{mark} {step}", flush=True)
    return bool(ok)


def manual(step: str, reason: str) -> None:
    """Bu ortamda betiğin yapamadığı adım: kayda "çalıştırılmadı" olarak yazılır."""
    check(step, "—", f"çalıştırılmadı: {reason}", None)


def err(r: httpx.Response) -> str:
    try:
        e = r.json()["error"]
        return f"{r.status_code} {e['code']}"
    except Exception:
        return f"{r.status_code}"


def is_err(r: httpx.Response, status: int, code: str, msg: str | None = None) -> bool:
    try:
        e = r.json()["error"]
    except Exception:
        return False
    return r.status_code == status and e["code"] == code and (msg is None or e["message"] == msg)


def expect_status(step: str, r: httpx.Response, status: int) -> bool:
    return check(step, str(status), err(r), r.status_code == status)


def expect_err(
    step: str, r: httpx.Response, status: int, code: str, msg: str | None = None
) -> bool:
    exp = f"{status} {code}" + (f" '{msg}'" if msg else "")
    return check(step, exp, err(r), is_err(r, status, code, msg))


def need(r: httpx.Response, status: int, what: str) -> Any:
    """Senaryonun devamı için gereken yanıt; beklenen durum değilse senaryo hatayla biter."""
    if r.status_code != status:
        raise RuntimeError(f"{what}: beklenen {status}, gelen {err(r)} {r.text[:200]}")
    return r.json() if r.content else None


# ---------------------------------------------------------------------------
# Kullanıcılar ve oturumlar
# ---------------------------------------------------------------------------
class User:
    def __init__(self, key: str, email: str, password: str) -> None:
        self.key = key
        self.email = email
        self.password = password
        self.access = ""
        self.refresh = ""
        self.id = 0

    def login(self, client_type: str = "web") -> httpx.Response:
        r = HTTP.post(
            "/auth/login",
            json={"email": self.email, "password": self.password, "client": client_type},
        )
        if r.status_code == 200:
            self.access = r.json()["access_token"]
            self.refresh = r.json()["refresh_token"]
        return r

    def ensure(self) -> User:
        need(self.login(), 200, f"{self.key} girişi")
        self.id = need(self.get("/users/me"), 200, f"{self.key} users/me")["id"]
        return self

    def req(self, method: str, path: str, **kw: Any) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.access}"}
        r = HTTP.request(method, path, headers=headers, **kw)
        if r.status_code == 401 and self.access and is_err(r, 401, "SESSION_EXPIRED"):
            # Erişim token'ının süresi dolmuş olabilir: bir kez yeniden giriş.
            if self.login().status_code == 200:
                headers = {"Authorization": f"Bearer {self.access}"}
                r = HTTP.request(method, path, headers=headers, **kw)
        return r

    def get(self, path: str, **kw: Any) -> httpx.Response:
        return self.req("GET", path, **kw)

    def post(self, path: str, **kw: Any) -> httpx.Response:
        return self.req("POST", path, **kw)

    def put(self, path: str, **kw: Any) -> httpx.Response:
        return self.req("PUT", path, **kw)

    def patch(self, path: str, **kw: Any) -> httpx.Response:
        return self.req("PATCH", path, **kw)

    def delete(self, path: str, **kw: Any) -> httpx.Response:
        return self.req("DELETE", path, **kw)

    def all(self, path: str, params: dict[str, Any] | None = None, pages: int = 30) -> list[dict]:
        items: list[dict] = []
        cursor = None
        for _ in range(pages):
            p = dict(params or {}, limit=100)
            if cursor:
                p["cursor"] = cursor
            body = need(self.get(path, params=p), 200, f"GET {path}")
            items += body["items"]
            cursor = body.get("next_cursor")
            if not cursor:
                break
        return items


def U(key: str) -> User:
    return R.users[key]


def raw_get(path: str, token: str) -> httpx.Response:
    return HTTP.get(path, headers={"Authorization": f"Bearer {token}"})


# ---------------------------------------------------------------------------
# Yalnızca yerel: e-posta logu, SQL, konteyner komutları
# ---------------------------------------------------------------------------
def api_logs(since: str | None = None) -> str:
    cmd = [*R.dc, "logs", "api", "--no-log-prefix"]
    if since:
        cmd += ["--since", since]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def log_mark() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def email_tokens(addr: str) -> list[str]:
    tokens, cur = [], None
    for line in api_logs().splitlines():
        if "[dev e-posta]" in line:
            cur = f"Kime: {addr} " in line
        m = re.search(r"verify-email\?token=(\S+)", line)
        if m and cur:
            tokens.append(m.group(1))
            cur = None
    return tokens


def latest_token(addr: str) -> str:
    if R.local:
        for _ in range(10):
            toks = email_tokens(addr)
            if toks:
                return toks[-1]
            time.sleep(1)
        raise RuntimeError(f"{addr} için doğrulama e-postası logda yok")
    return input(f"{addr} adresine gelen doğrulama bağlantısındaki token: ").strip()


def container(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*R.dc, "exec", "-T", "api", *args], capture_output=True, text=True, check=False
    )


def mysql(sql: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*R.dc, "exec", "-T", "db", "mysql", "-uhive", "-phive", R.args.local_db, "-e", sql],
        capture_output=True,
        text=True,
        check=False,
    )


def local_only(what: str) -> None:
    if not R.local:
        raise Skip(f"yalnızca yerelde ({what})")


# ---------------------------------------------------------------------------
# Hazırlık
# ---------------------------------------------------------------------------
def register(email: str, pw: str, name: str) -> httpx.Response:
    return HTTP.post("/auth/register", json={"email": email, "password": pw, "full_name": name})


def verify(token: str, pw: str) -> httpx.Response:
    return HTTP.post("/auth/verify-email", json={"token": token, "password": pw})


def new_password() -> str:
    """Rastgele, kurallara uyan şifre. Yalnızca bellekte tutulur; JSON'a ve loga yazılmaz."""
    return secrets.token_urlsafe(16) + "Aa1!"


def new_address(key: str) -> str:
    return f"regr{R.tag}.{key}@itu.edu.tr"


def open_account(key: str, name: str) -> User:
    """`--accounts`'taki hazır hesap ya da (yerelde) yeni kayıt + doğrulama."""
    if key in R.accounts:
        acc = R.accounts[key]
        return User(key, acc["email"], acc["password"]).ensure()
    if not R.local and not R.args.register_remote:
        raise RuntimeError(f"{key} hesabı --accounts dosyasında yok")
    email, pw = new_address(key), new_password()
    need(register(email, pw, name), 201, f"{key} kaydı")
    need(verify(latest_token(email), pw), 200, f"{key} doğrulaması")
    return User(key, email, pw).ensure()


def set_roles(u: User, roles: list[str]) -> httpx.Response:
    return U("admin").put(f"/admin/users/{u.id}/roles", json={"roles": roles})


def setup_admin() -> None:
    if R.local:
        email, pw = new_address("admin"), new_password()
        need(register(email, pw, "Regresyon Admin"), 201, "admin kaydı")
        need(verify(latest_token(email), pw), 200, "admin doğrulaması")
        p = container("python", "scripts/manage_users.py", "set-roles", email, "student", "admin")
        check(
            "İlk admin: manage_users.py set-roles (konteyner, --local-db)",
            "çıkış 0",
            f"çıkış {p.returncode}: {(p.stdout or p.stderr).strip()[-100:]}",
            p.returncode == 0,
        )
        admin = User("admin", email, pw).ensure()
    else:
        email = R.args.admin_email or os.environ.get("REGR_ADMIN_EMAIL") or input("Admin e-posta: ")
        pw = os.environ.get("REGR_ADMIN_PASSWORD") or getpass.getpass("Admin şifresi: ")
        admin = User("admin", email, pw).ensure()
    me = need(admin.get("/users/me"), 200, "admin users/me")
    if "admin" not in me["roles"]:
        raise RuntimeError("admin hesabının admin rolü yok")
    R.users["admin"] = admin


def setup_accounts() -> None:
    names = {
        "ogrenci-a": "Regresyon Öğrenci A",
        "ogrenci-b": "Regresyon Öğrenci B",
        "ogrenci-c": "Regresyon Öğrenci C",
        "moderator-x": "Regresyon Moderatör X",
        "kulup-temsilcisi": "Regresyon Kulüp Temsilcisi",
        "demo": "Regresyon Demo",
        "ogrenci-d": "Regresyon Öğrenci D",
    }
    for key in ROLE_ACCOUNTS:
        R.users[key] = open_account(key, names[key])
    roles = {
        "ogrenci-a": ["student"],
        "ogrenci-b": ["student"],
        "ogrenci-c": ["student"],
        "moderator-x": ["student", "community_moderator"],
        "kulup-temsilcisi": ["student", "club_representative"],
        "demo": ["student"],
        "ogrenci-d": ["student"],
    }
    for key, rs in roles.items():
        r = set_roles(U(key), rs)
        check(f"Rol (admin ucu): {key} → {', '.join(rs)}", "200", err(r), r.status_code == 200)


def csv_bytes(rows: list[str]) -> bytes:
    return ("\n".join(rows) + "\n").encode("utf-8")


def import_csv(u: User, rows: list[str], term_code: str, term_name: str, current: bool):
    return u.post(
        "/admin/courses/import",
        files={"file": ("dersler.csv", csv_bytes(rows), "text/csv")},
        data={"term_code": term_code, "term_name": term_name, "make_current": str(current).lower()},
    )


BASE_CSV = [
    "course_code,course_name,crn,instructor",
    "RGR 101,Regresyon Veri Yapıları,30001,Ayşe Kaya",
    "RGR 101,Regresyon Veri Yapıları,30002,Mehmet Demir",
    "RGR 102,Regresyon Algoritmalar,30011,Ali Can",
    "RGR 103,Regresyon İşletim Sistemleri,30021,Zeynep Ak",
    "RGR 104,Regresyon Bilgisayar Ağları,30031,Can Er",
]


def find_course(u: User, code: str) -> dict:
    for c in need(u.get("/courses", params={"q": code, "limit": 100}), 200, "katalog")["items"]:
        if c["code"].replace(" ", "") == code.replace(" ", ""):
            return need(u.get(f"/courses/{c['id']}"), 200, f"{code} ayrıntısı")
    raise RuntimeError(f"{code} katalogda yok")


def pick_courses() -> None:
    """Z: en az iki farklı eğitmenli ders (talep, dilekçe); X ve Y: topluluk dersleri."""
    a = U("ogrenci-a")
    if R.args.course_z:
        z = find_course(a, R.args.course_z)
        x = find_course(a, R.args.course_x)
        y = find_course(a, R.args.course_y)
    elif R.local:
        z, x, y = find_course(a, "RGR 101"), find_course(a, "RGR 102"), find_course(a, "RGR 103")
    else:
        raise RuntimeError("Railway'de --course-z, --course-x ve --course-y verilmeli")
    instructors = {s["instructor"] for s in z["sections"]}
    if len(instructors) < 2:
        raise RuntimeError(f"Z dersinin ({z['code']}) iki farklı eğitmenli şubesi yok")
    R.data.update(Z=z, X_course=x, Y_course=y)
    check(
        "Dersler: Z, X, Y",
        "üç farklı ders",
        f"Z={z['code']} X={x['code']} Y={y['code']}",
        len({z["id"], x["id"], y["id"]}) == 3,
    )


def community_of(u: User, course: dict) -> dict:
    return need(u.get(f"/communities/courses/{course['id']}"), 200, "dersin topluluğu")


def join(u: User, cid: int) -> None:
    need(u.put(f"/communities/{cid}/membership"), 200, f"{u.key} topluluğa katılım")


SLIDE_SCENARIOS = {
    "MT-US08-01", "MT-US08-02", "MT-US08-03", "MT-US08-04",
    "MT-US09-01", "MT-US09-02", "MT-US09-03", "MT-US09-04", "MT-US10-02",
}  # fmt: skip


def ensure_slides_membership(x_id: int) -> None:
    """`--only` ile yalnızca slayt senaryoları seçildiğinde ogrenci-a'yı X'e üye yapar.

    Tam koşuda ogrenci-a, MT-US04-01'de X'e katılır ve sonraki senaryolar (slaytlar dahil)
    bu üyeliğe güvenir. `--only` ile MT-US04-01 atlanınca üyelik yoktur ve doküman listesi
    403 NOT_COMMUNITY_MEMBER verir. Burada yalnızca ogrenci-a katılır; ogrenci-b ve
    moderator-x zaten üyedir, ogrenci-c (MT-US09-04) üye OLMAMALI ve dokunulmaz.
    MT-US04-01 seçiliyse ogrenci-a'nın üye olmaması gerektiğinden hiçbir şey yapılmaz.
    PUT idempotenttir (MT-US04-08 aynı ucu iki kez çağırıp 200, 200 bekler).
    """
    only = R.args.only
    if not only:
        return
    wanted = set(only.split(","))
    if "MT-US04-01" in wanted or not (wanted & SLIDE_SCENARIOS):
        return
    join(U("ogrenci-a"), x_id)
    check(
        "ogrenci-a X'e üye (slayt senaryoları için hazırlık)",
        "is_member: true",
        U("ogrenci-a").get(f"/communities/{x_id}").json().get("is_member"),
        U("ogrenci-a").get(f"/communities/{x_id}").json().get("is_member") is True,
    )


def setup_communities() -> None:
    a = U("ogrenci-a")
    x = community_of(a, R.data["X_course"])
    y = community_of(a, R.data["Y_course"])
    R.data.update(X=x["id"], Y=y["id"])
    for key in ("ogrenci-b", "moderator-x", "kulup-temsilcisi"):
        join(U(key), x["id"])
    join(U("moderator-x"), y["id"])
    join(U("ogrenci-b"), y["id"])
    # ogrenci-c hiçbir test topluluğuna üye olmamalı; ogrenci-a MT-US04-01'de katılır.
    for key, cid in (("ogrenci-c", x["id"]), ("ogrenci-c", y["id"]), ("ogrenci-a", x["id"])):
        if need(U(key).get(f"/communities/{cid}"), 200, "topluluk")["is_member"]:
            need(U(key).delete(f"/communities/{cid}/membership"), 204, "ayrılma")
    ensure_slides_membership(x["id"])
    r = U("admin").put(f"/communities/{x['id']}/moderators/{U('moderator-x').id}")
    check("moderator-x X'in moderatörü (admin ucu)", "204", err(r), r.status_code == 204)
    check(
        "Topluluklar: X, Y",
        "iki farklı topluluk",
        f"X={x['code']} ({x['id']}) Y={y['code']} ({y['id']})",
        x["id"] != y["id"],
    )


def setup_clubs() -> None:
    """K ve L kulüpleri; kulup-temsilcisi yalnızca K'nin temsilcisi."""
    rep = U("kulup-temsilcisi")
    if R.args.club_k and R.args.club_l:
        R.data.update(K=R.args.club_k, L=R.args.club_l)
    elif R.local:
        code = (
            "import app.main  # noqa: F401\n"
            "from app.db.session import get_sessionmaker\n"
            "from app.modules.events.public import add_club_representative, create_club\n"
            "db = get_sessionmaker()()\n"
            f"k = create_club(db, name='Regresyon K {R.tag}')\n"
            f"l = create_club(db, name='Regresyon L {R.tag}')\n"
            f"add_club_representative(db, k.id, {rep.id})\n"
            "db.commit()\n"
            "print(k.id, l.id)\n"
        )
        p = container("python", "-c", code)
        ok = p.returncode == 0
        check(
            "Kulüpler K ve L, temsilci K'de (konteyner, kulüp ucu yok: #250)",
            "çıkış 0",
            f"çıkış {p.returncode} {p.stdout.strip()[-40:]}",
            ok,
        )
        if not ok:
            print(p.stderr[-800:])
            return
        k, l_id = (int(v) for v in p.stdout.split()[-2:])
        R.data.update(K=k, L=l_id)
    clubs = {c["id"]: c for c in rep.all("/clubs")}
    if "K" in R.data:
        check(
            "kulup-temsilcisi: K yönetilebilir, L değil",
            "can_manage K=True L=False",
            f"K={clubs.get(R.data['K'], {}).get('can_manage')} "
            f"L={clubs.get(R.data['L'], {}).get('can_manage')}",
            clubs.get(R.data["K"], {}).get("can_manage") is True
            and clubs.get(R.data["L"], {}).get("can_manage") is False,
        )


def setup_locations() -> None:
    locs = U("ogrenci-a").all("/locations")
    R.data["locations"] = locs
    check("Kampüs lokasyonları", "en az 23", len(locs), len(locs) >= 23)


# ---------------------------------------------------------------------------
# Senaryo kaydı
# ---------------------------------------------------------------------------
SCENARIOS: list[tuple[str, str, str, Callable[[], None]]] = []


def scenario(sid: str, prio: str, title: str) -> Callable[[Callable[[], None]], Callable[[], None]]:
    def deco(fn: Callable[[], None]) -> Callable[[], None]:
        SCENARIOS.append((sid, prio, title, fn))
        return fn

    return deco


def run_scenario(sid: str, prio: str, title: str, fn: Callable[[], None]) -> None:
    R.cur = sid
    print(f"\n== {sid} ({prio}) {title}", flush=True)
    start = len(R.results)
    status, note = "geçti", ""
    try:
        fn()
    except Skip as e:
        status, note = "çalıştırılamaz", str(e)
        print(f"  – çalıştırılamaz: {e}")
    except Exception as e:
        check("(beklenmeyen hata)", "hata yok", f"{type(e).__name__}: {e}", False)
        traceback.print_exc()
    mine = R.results[start:]
    if status != "çalıştırılamaz":
        if any(r["ok"] is False for r in mine):
            status = "kaldı"
        elif any(r["ok"] is None for r in mine):
            status, note = "geçti (kısmi)", "; ".join(r["step"] for r in mine if r["ok"] is None)
    R.scenarios.append(
        {
            "id": sid,
            "priority": prio,
            "title": title,
            "status": status,
            "checks": sum(r["ok"] is not None for r in mine),
            "passed": sum(r["ok"] is True for r in mine),
            "note": note,
        }
    )


# ---------------------------------------------------------------------------
# US-01 — Kayıt, doğrulama, giriş
# ---------------------------------------------------------------------------
def fresh(key: str) -> tuple[str, str]:
    if key in R.accounts:
        return R.accounts[key]["email"], R.accounts[key]["password"]
    if not R.local:
        raise Skip(f"Railway'de yeni posta kutusu gerekir (--accounts '{key}')")
    return new_address(key), new_password()


def days_until(iso: str) -> float:
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return (t - datetime.now(UTC)) / timedelta(days=1)


def early_registrations() -> None:
    """MT-US01-03/04 için doğrulanmamış hesaplar; MT-US01-03 60 sn'den eski hesap ister."""
    for key in ("dogrulanmamis", "yeniden-kayit"):
        try:
            email, pw = fresh(key)
        except Skip:
            continue
        r = register(email, pw, "Regresyon Doğrulanmamış")
        check(f"(hazırlık) {key} kaydı", "201", err(r), r.status_code == 201)
        R.data[f"{key}_t"] = time.monotonic()


@scenario("MT-US01-01", "P1", "ITU adresiyle kayıt, doğrulama, giriş ve çıkış")
def us01_01() -> None:
    email, pw = fresh("yeni-ogrenci")
    r = register(email, pw, "Regresyon Yeni")
    check(
        "Kayıt",
        "201, verification_email_sent: true",
        f"{r.status_code}, sent={r.json().get('verification_email_sent')}",
        r.status_code == 201 and r.json().get("verification_email_sent") is True,
    )
    tok = latest_token(email)
    r = verify(tok, "Yanlis-Sifre-123")
    expect_err("Doğrulama + yanlış şifre", r, 401, "INVALID_CREDENTIALS", MSG["pw"])
    r = verify(tok, pw)
    check(
        "Doğrulama (token + şifre)",
        "200, email_verified: true",
        f"{r.status_code}",
        r.status_code == 200 and r.json()["user"]["email_verified"] is True,
    )
    u = User("yeni", email, pw)
    r = u.login("web")
    d = days_until(r.json()["session_expires_at"]) if r.status_code == 200 else -1
    check("Giriş (web), NFR-02", "200; ≈ 1 gün", f"{r.status_code}; {d:.3f} gün", 0.99 < d <= 1.0)
    r = u.get("/users/me")
    check(
        "users/me",
        "200, roles: [student]",
        f"{r.status_code}, roles={r.json().get('roles')}",
        r.status_code == 200 and r.json()["roles"] == ["student"],
    )
    token = u.access
    r = HTTP.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    expect_status("Çıkış", r, 204)
    r = raw_get("/users/me", token)
    expect_err("Çıkıştan sonra aynı token ile users/me", r, 401, "SESSION_EXPIRED", MSG["session"])
    R.data["yeni"] = u


@scenario("MT-US01-02", "P1", "ITU dışı adresle kayıt reddedilir")
def us01_02() -> None:
    for addr in ("ornek@gmail.com", "ornek@itu.edu.tr.com", "ornek@ITU.EDU.TR.evil.com"):
        r = register(addr, "Regr-Sifre-123!", "Regresyon Dış")
        expect_err(f"Kayıt: {addr}", r, 422, "EMAIL_DOMAIN_NOT_ALLOWED", MSG["domain"])
    for addr in ("ayşe@itu.edu.tr", "ayse+1@itu.edu.tr"):
        r = register(addr, "Regr-Sifre-123!", "Regresyon Dış")
        expect_err(f"Kayıt: {addr}", r, 422, "EMAIL_INVALID")


@scenario("MT-US01-03", "P1", "Kayıtlı adresle ikinci kayıt")
def us01_03() -> None:
    a = U("ogrenci-a")
    r = register(a.email, "Baska-Sifre-123", "Başka Ad")
    expect_err("1. Doğrulanmış adresle kayıt", r, 409, "EMAIL_ALREADY_REGISTERED", MSG["exists"])
    email, old_pw = fresh("yeniden-kayit")
    if "yeniden-kayit_t" not in R.data:
        raise Skip("doğrulanmamış hesap hazırlanamadı")
    wait = 61 - (time.monotonic() - R.data["yeniden-kayit_t"])
    if wait > 0:
        print(f"  (hesabın 60 sn'den eski olması için {wait:.0f} sn bekleniyor)", flush=True)
        time.sleep(wait)
    new_pw = old_pw + "Yeni"
    old = email_tokens(email) if R.local else []
    r = register(email, new_pw, "Regresyon Yeni Ad")
    body = r.json()
    check(
        "2. Doğrulanmamış adresle yeni ad + şifre",
        "201, full_name yeni, sent: true",
        f"{r.status_code}, full_name={body.get('user', {}).get('full_name')}",
        r.status_code == 201
        and body["user"]["full_name"] == "Regresyon Yeni Ad"
        and body["verification_email_sent"] is True,
    )
    if R.local:
        new = email_tokens(email)
        check(
            "2. Yeni e-posta (hesap 60 sn'den eski)",
            "+1",
            f"+{len(new) - len(old)}",
            len(new) == len(old) + 1,
        )
        r = verify(old[-1], new_pw)
        expect_err("2. Eski bağlantı geçersiz", r, 400, "VERIFICATION_LINK_INVALID", MSG["invalid"])
        tok = new[-1]
    else:
        tok = latest_token(email)
    r = verify(tok, old_pw)
    expect_err("3. Son bağlantı + eski şifre", r, 401, "INVALID_CREDENTIALS", MSG["pw"])
    r = verify(tok, new_pw)
    check("3. Son bağlantı + yeni şifre", "200", err(r), r.status_code == 200)


@scenario("MT-US01-04", "P1", "Doğrulanmamış hesap giriş yapamaz; süresi dolmuş bağlantı")
def us01_04() -> None:
    email, pw = fresh("dogrulanmamis")
    if "dogrulanmamis_t" not in R.data:
        raise Skip("doğrulanmamış hesap hazırlanamadı")
    r = HTTP.post("/auth/login", json={"email": email, "password": pw, "client": "web"})
    det = r.json().get("error", {}).get("details", {})
    check(
        "1. Doğrulanmamış hesapla giriş",
        "403 EMAIL_NOT_VERIFIED, can_resend_verification: true",
        f"{err(r)}, can_resend={det.get('can_resend_verification')}",
        is_err(r, 403, "EMAIL_NOT_VERIFIED", MSG["not_verified"])
        and det.get("can_resend_verification") is True,
    )
    if not R.local:
        manual(
            "2.–4. Süresi dolmuş bağlantı", "bağlantıyı eskitmek SQL ister, yalnızca yerelde (§7.4)"
        )
        return
    p = mysql(
        "UPDATE auth_email_verifications v JOIN users u ON u.id = v.user_id "
        "SET v.expires_at = UTC_TIMESTAMP() - INTERVAL 1 MINUTE "
        f"WHERE u.email = '{email}' AND v.used_at IS NULL;"
    )
    check("(hazırlık) §7.4 SQL", "hatasız", p.returncode, p.returncode == 0)
    old = email_tokens(email)
    r = verify(old[-1], pw)
    det = r.json().get("error", {}).get("details", {})
    new = email_tokens(email)
    check(
        "2. Süresi dolmuş bağlantı",
        "400 VERIFICATION_LINK_EXPIRED, new_link_sent: true, +1 e-posta",
        f"{err(r)}, new_link_sent={det.get('new_link_sent')}, +{len(new) - len(old)}",
        is_err(r, 400, "VERIFICATION_LINK_EXPIRED", MSG["expired_sent"])
        and det.get("new_link_sent") is True
        and len(new) == len(old) + 1,
    )
    r = verify(old[-1], pw)
    check(
        "2. Aynı eski bağlantı tekrar",
        "400 VERIFICATION_LINK_INVALID, yeni e-posta yok",
        f"{err(r)}, +{len(email_tokens(email)) - len(new)}",
        is_err(r, 400, "VERIFICATION_LINK_INVALID") and len(email_tokens(email)) == len(new),
    )
    r = verify(new[-1], pw)
    check("3. Yeni bağlantı + şifre", "200", err(r), r.status_code == 200)
    r = HTTP.post("/auth/login", json={"email": email, "password": pw, "client": "web"})
    check("4. Yeniden giriş", "200", err(r), r.status_code == 200)


@scenario("MT-US01-05", "P1", "Yanlış şifreyle giriş hata verir")
def us01_05() -> None:
    a = U("ogrenci-a")
    r1 = HTTP.post(
        "/auth/login", json={"email": a.email, "password": "Yanlis-123x", "client": "web"}
    )
    expect_err("Kayıtlı adres + yanlış şifre", r1, 401, "INVALID_CREDENTIALS", MSG["creds"])
    r2 = HTTP.post(
        "/auth/login",
        json={"email": new_address("kayitsiz"), "password": "Yanlis-123x", "client": "web"},
    )
    expect_err("Kayıtlı olmayan adres", r2, 401, "INVALID_CREDENTIALS", MSG["creds"])
    check("İki yanıt birebir aynı", "aynı", r1.json() == r2.json(), r1.json() == r2.json())


@scenario("MT-US01-06", "P1", "Mobil oturum (API karşılığı: 30 gün)")
def us01_06() -> None:
    u = User("a-mobil", U("ogrenci-a").email, U("ogrenci-a").password)
    r = u.login("mobile")
    d = days_until(r.json()["session_expires_at"]) if r.status_code == 200 else -1
    check("Giriş (mobile)", "200; ≈ 30 gün", f"{r.status_code}; {d:.3f} gün", 29.99 < d <= 30.0)
    r = u.get("/courses", params={"limit": 1})
    check("Aynı oturumla ders kataloğu", "200", err(r), r.status_code == 200)
    manual("Uygulamayı kapatıp açma", "mobil ekran adımı (Expo)")


# ---------------------------------------------------------------------------
# US-02 — Rollere göre erişim
# ---------------------------------------------------------------------------
@scenario("MT-US02-01", "P1", "Öğrenci moderatör ve admin işlemlerini açamaz")
def us02_01() -> None:
    a = U("ogrenci-a")
    expect_err("Öğrenci: GET /moderation/queue", a.get("/moderation/queue"), 403, "FORBIDDEN")
    expect_err("Öğrenci: GET /admin/users", a.get("/admin/users"), 403, "FORBIDDEN")
    r = a.get("/admin/petition-threshold")
    expect_err("Öğrenci: GET /admin/petition-threshold", r, 403, "FORBIDDEN")
    r = a.post(f"/communities/{R.data['X']}/announcements", json={"title": "x", "body": "y"})
    check("Öğrenci: X'te duyuru", "403", err(r), r.status_code == 403)


@scenario("MT-US02-02", "P1", "Moderatör yalnızca kendi topluluğunda duyuru yayımlar")
def us02_02() -> None:
    m = U("moderator-x")
    title = f"Regresyon duyurusu {R.tag}"
    r = m.post(f"/communities/{R.data['X']}/announcements", json={"title": title, "body": "Metin"})
    expect_status("1. X'te duyuru", r, 201)
    r = m.post(f"/communities/{R.data['Y']}/announcements", json={"title": "Y", "body": "Metin"})
    expect_err("2. Y'de duyuru (üye, moderatör değil)", r, 403, "FORBIDDEN")
    first = U("ogrenci-b").get(f"/communities/{R.data['X']}/announcements").json()["items"][0]
    check("3. ogrenci-b: duyuru ilk sırada", title, first["title"], first["title"] == title)


@scenario("MT-US02-03", "P1", "Rol değişikliği sonraki istekte geçerli olur")
def us02_03() -> None:
    b, adm, x = U("ogrenci-b"), U("admin"), R.data["X"]
    r = set_roles(b, ["student", "community_moderator"])
    check(
        "(hazırlık) ogrenci-b'ye community_moderator (admin ucu)",
        "200",
        err(r),
        r.status_code == 200,
    )
    token = b.access
    expect_status("1. Admin: X moderatörü yap", adm.put(f"/communities/{x}/moderators/{b.id}"), 204)
    r = HTTP.post(
        f"/communities/{x}/announcements",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": f"B duyurusu {R.tag}", "body": "Metin"},
    )
    expect_status("2. Aynı access token ile duyuru", r, 201)
    expect_status(
        "3. Admin: moderatörlüğü kaldır", adm.delete(f"/communities/{x}/moderators/{b.id}"), 204
    )
    r = HTTP.post(
        f"/communities/{x}/announcements",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "B ikinci", "body": "Metin"},
    )
    expect_err("3. Aynı token ile duyuru", r, 403, "FORBIDDEN")


@scenario("MT-US02-04", "P1", "Askıya alınan kullanıcının girişi ve oturumları reddedilir")
def us02_04() -> None:
    b, adm = U("ogrenci-b"), U("admin")
    web = User("b-web", b.email, b.password)
    mob = User("b-mob", b.email, b.password)
    need(web.login("web"), 200, "web girişi")
    need(mob.login("mobile"), 200, "mobil giriş")
    r = adm.put(f"/admin/users/{b.id}/status", json={"status": "suspended"})
    check(
        "1. Admin ucu: askıya al",
        "200, status: suspended",
        f"{r.status_code} {r.json().get('status')}",
        r.status_code == 200 and r.json()["status"] == "suspended",
    )
    rw, rm = raw_get("/users/me", web.access), raw_get("/users/me", mob.access)
    check(
        "2. Açık web ve mobil oturumda users/me",
        "403 ACCOUNT_SUSPENDED (ikisi)",
        f"{err(rw)} / {err(rm)}",
        is_err(rw, 403, "ACCOUNT_SUSPENDED", MSG["suspended"])
        and is_err(rm, 403, "ACCOUNT_SUSPENDED", MSG["suspended"]),
    )
    r = HTTP.post("/auth/refresh", json={"refresh_token": mob.refresh})
    expect_err("2. Mobil oturumda refresh", r, 403, "ACCOUNT_SUSPENDED", MSG["suspended"])
    expect_err("3. Yeniden giriş", b.login(), 403, "ACCOUNT_SUSPENDED", MSG["suspended"])
    r = adm.put(f"/admin/users/{b.id}/status", json={"status": "active"})
    check("4. Admin ucu: askıyı kaldır", "200, active", err(r), r.status_code == 200)
    rw = raw_get("/users/me", web.access)
    rr = HTTP.post("/auth/refresh", json={"refresh_token": mob.refresh})
    check(
        "4. Eski oturumlar geri gelmez",
        "401 SESSION_EXPIRED (ikisi)",
        f"{err(rw)} / {err(rr)}",
        is_err(rw, 401, "SESSION_EXPIRED") and is_err(rr, 401, "SESSION_EXPIRED"),
    )
    check(
        "4. Yeni giriş",
        "200",
        err(b.login()),
        b.access != "" and b.get("/users/me").status_code == 200,
    )


@scenario("MT-US04-07", "P1", "Admin moderatör atar ve kaldırır")
def us04_07() -> None:
    b, adm, x = U("ogrenci-b"), U("admin"), R.data["X"]
    set_roles(b, ["student", "community_moderator"])
    expect_status(
        "1. Admin: ogrenci-b'yi X moderatörü yap",
        adm.put(f"/communities/{x}/moderators/{b.id}"),
        204,
    )
    title = f"B moderatör duyurusu {R.tag}"
    r = b.post(f"/communities/{x}/announcements", json={"title": title, "body": "Metin"})
    expect_status("2. ogrenci-b: duyuru", r, 201)
    first = U("ogrenci-b").get(f"/communities/{x}/announcements").json()["items"][0]
    check("2. Duyuru listede ilk", title, first["title"], first["title"] == title)
    expect_status(
        "3. Admin: moderatörlüğü kaldır", adm.delete(f"/communities/{x}/moderators/{b.id}"), 204
    )
    r = b.post(f"/communities/{x}/announcements", json={"title": "Tekrar", "body": "Metin"})
    expect_err("4. ogrenci-b: duyuru", r, 403, "FORBIDDEN")
    c = U("ogrenci-c")
    try:
        r = adm.put(f"/communities/{x}/moderators/{c.id}")
        expect_status("5. Rolü olmayan ogrenci-c'yi ata", r, 204)
        roles = need(c.get("/users/me"), 200, "ogrenci-c users/me")["roles"]
        check(
            "5. ogrenci-c moderatör rolünü aldı",
            "community_moderator var",
            roles,
            "community_moderator" in roles,
        )
    finally:
        r = adm.delete(f"/communities/{x}/moderators/{c.id}")
        check("6. (temizlik) ogrenci-c atamasını kaldır", "204", err(r), r.status_code == 204)
        r = set_roles(c, ["student"])
        check("6. (temizlik) ogrenci-c rolleri → student", "200", err(r), r.status_code == 200)
        roles = need(c.get("/users/me"), 200, "ogrenci-c users/me")["roles"]
        check("6. ogrenci-c yalnızca öğrenci", "['student']", roles, roles == ["student"])
    r = set_roles(b, ["student"])
    check("(temizlik) ogrenci-b rolleri → student", "200", err(r), r.status_code == 200)


# ---------------------------------------------------------------------------
# US-03 — Ders talebi
# ---------------------------------------------------------------------------
def counts(course_id: int) -> tuple[int, dict[str, int]]:
    d = need(U("ogrenci-b").get(f"/courses/{course_id}"), 200, "ders ayrıntısı")
    return d["demand_count"], {p["instructor"]: p["count"] for p in d["instructor_preferences"]}


def z_sections() -> tuple[dict, dict]:
    z = R.data["Z"]
    by_inst: dict[str, dict] = {}
    for s in z["sections"]:
        by_inst.setdefault(s["instructor"], s)
    s1, s2 = list(by_inst.values())[:2]
    return s1, s2


def my_demands(u: User, course_id: int) -> list[dict]:
    return [d for d in u.all("/courses/demands/me") if d["course_id"] == course_id]


def clear_demand(u: User, course_id: int) -> None:
    if my_demands(u, course_id):
        need(u.delete(f"/courses/{course_id}/demand"), 204, "listeden çıkarma")


@scenario("MT-US03-04", "P1", "Dönemin ders listesi yokken katalog")
def us03_04() -> None:
    local_only("boş katalog")
    if "catalog_empty" not in R.data:
        raise Skip("veritabanında zaten güncel dönem var")
    r = R.data["catalog_empty"]
    expect_err(
        "GET /courses (liste yok)",
        r,
        404,
        "COURSE_LIST_NOT_AVAILABLE",
        "Bu dönemin ders listesi henüz yüklenmedi.",
    )


@scenario("MT-US03-01", "P1", "Katalogda kod ve adla arama, ders ayrıntısı")
def us03_01() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    r = a.get("/courses", params={"q": z["code"]})
    ids = [c["id"] for c in r.json().get("items", [])]
    check(
        f"Kodla ara: {z['code']}",
        "ders sonuçlarda",
        f"{r.status_code}, {len(ids)} sonuç",
        z["id"] in ids,
    )
    part = z["name"].split()[-1][:5]
    r = a.get("/courses", params={"q": part, "limit": 100})
    ids = [c["id"] for c in r.json().get("items", [])]
    check(
        f"Adın bir kısmıyla ara: {part}",
        "ders sonuçlarda",
        f"{r.status_code}, {len(ids)} sonuç",
        z["id"] in ids,
    )
    d = a.get(f"/courses/{z['id']}").json()
    check(
        "Ayrıntı: kod, ad, şubeler, eğitmenler, sayılar",
        "alanlar dolu",
        f"{d['code']}, {len(d['sections'])} şube, demand={d['demand_count']}, "
        f"tercih={len(d['instructor_preferences'])}",
        d["code"] == z["code"] and len(d["sections"]) >= 2 and "demand_count" in d,
    )


@scenario("MT-US03-02", "P1", "Listeye eklemek talep ve eğitmen sayaçlarını artırır")
def us03_02() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    clear_demand(a, z["id"])
    s1, s2 = z_sections()
    d0, p0 = counts(z["id"])
    R.data["z_before"] = (d0, p0)
    r = a.put(f"/courses/{z['id']}/demand", json={"crn": s1["crn"]})
    expect_status(f"1. Ekle (CRN {s1['crn']}, {s1['instructor']})", r, 200)
    mine = my_demands(a, z["id"])
    check(
        "2. Listem",
        f"Z bir kez, eğitmen {s1['instructor']}",
        [(m["code"], m["instructor"]) for m in mine],
        len(mine) == 1 and mine[0]["instructor"] == s1["instructor"],
    )
    d1, p1 = counts(z["id"])
    check(
        "3. ogrenci-b: sayılar",
        f"talep {d0 + 1}, {s1['instructor']} +1, diğeri aynı",
        f"talep {d1}, {p1}",
        d1 == d0 + 1
        and p1.get(s1["instructor"], 0) == p0.get(s1["instructor"], 0) + 1
        and p1.get(s2["instructor"], 0) == p0.get(s2["instructor"], 0),
    )


@scenario("MT-US03-03", "P1", "Eğitmen tercihini değiştirmek ve listeden çıkarmak")
def us03_03() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    if "z_before" not in R.data:
        raise Skip("MT-US03-02 çalışmadı")
    s1, s2 = z_sections()
    d1, p1 = counts(z["id"])
    expect_status(
        "1. Başka eğitmen seç", a.put(f"/courses/{z['id']}/demand", json={"crn": s2["crn"]}), 200
    )
    d2, p2 = counts(z["id"])
    check(
        "2. ogrenci-b: sayılar",
        "eski −1, yeni +1, talep aynı",
        f"talep {d1}→{d2}, {p1}→{p2}",
        d2 == d1
        and p2.get(s1["instructor"], 0) == p1.get(s1["instructor"], 0) - 1
        and p2.get(s2["instructor"], 0) == p1.get(s2["instructor"], 0) + 1,
    )
    expect_status("3. Listeden çıkar", a.delete(f"/courses/{z['id']}/demand"), 204)
    d3, p3 = counts(z["id"])
    d0, p0 = R.data["z_before"]
    check(
        "4. Sayılar MT-US03-02 öncesine döndü",
        f"talep {d0}, {p0}",
        f"talep {d3}, {p3}",
        d3 == d0 and all(p3.get(k, 0) == v for k, v in p0.items()),
    )


@scenario("MT-US03-05", "P1", "Listedeki dersi tekrar eklemek ikinci kayıt oluşturmaz")
def us03_05() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    s1, _ = z_sections()
    clear_demand(a, z["id"])
    need(a.put(f"/courses/{z['id']}/demand", json={"crn": s1["crn"]}), 200, "ön koşul: ekle")
    d0, p0 = counts(z["id"])
    expect_status(
        "1. Aynı CRN ile tekrar ekle",
        a.put(f"/courses/{z['id']}/demand", json={"crn": s1["crn"]}),
        200,
    )
    mine = my_demands(a, z["id"])
    check("2. Listede bir kez", "1", len(mine), len(mine) == 1)
    d1, p1 = counts(z["id"])
    check("3. Sayılar değişmedi", f"{d0}, {p0}", f"{d1}, {p1}", (d1, p1) == (d0, p0))


@scenario("MT-US03-06", "P1", "Derse ait olmayan şube seçilemez")
def us03_06() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    s1, _ = z_sections()
    other = R.data["X_course"]["sections"][0]["crn"]
    d0, p0 = counts(z["id"])
    r = a.put(f"/courses/{z['id']}/demand", json={"crn": other})
    expect_err(f"1. Başka dersin CRN'i ({other})", r, 422, "SECTION_INVALID")
    r = a.put(f"/courses/{z['id']}/demand", json={"crn": "99999"})
    expect_err("2. Var olmayan CRN 99999", r, 422, "SECTION_INVALID")
    mine = my_demands(a, z["id"])
    check(
        "Listedeki eğitmen değişmedi",
        s1["instructor"],
        [m["instructor"] for m in mine],
        len(mine) == 1 and mine[0]["instructor"] == s1["instructor"],
    )
    d1, p1 = counts(z["id"])
    check("3. Sayılar değişmedi", f"{d0}, {p0}", f"{d1}, {p1}", (d1, p1) == (d0, p0))
    clear_demand(a, z["id"])


@scenario("MT-US03-07", "P2", "Şube seçmeden eklemek yalnızca talep sayısını artırır")
def us03_07() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    clear_demand(a, z["id"])
    d0, p0 = counts(z["id"])
    r = a.put(f"/courses/{z['id']}/demand", json={"crn": ""})
    check('(ek) crn: "" reddedilir', "422", err(r), r.status_code == 422)
    expect_status(
        "1. crn: null ile ekle", a.put(f"/courses/{z['id']}/demand", json={"crn": None}), 200
    )
    mine = my_demands(a, z["id"])
    check(
        "2. Listede, eğitmen seçilmemiş",
        "1 kayıt, instructor null",
        [(m["crn"], m["instructor"]) for m in mine],
        len(mine) == 1 and mine[0]["crn"] is None,
    )
    d1, p1 = counts(z["id"])
    check(
        "3. Talep +1, eğitmen sayıları aynı",
        f"{d0 + 1}, {p0}",
        f"{d1}, {p1}",
        d1 == d0 + 1 and all(p1.get(k, 0) == v for k, v in p0.items()),
    )
    clear_demand(a, z["id"])


@scenario("MT-US03-08", "P2", "Aynı dersi aynı anda iki kez eklemek tek kayıt bırakır")
def us03_08() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    clear_demand(a, z["id"])
    d0, _ = counts(z["id"])

    def put() -> int:
        with client() as c:
            return c.put(
                f"/courses/{z['id']}/demand",
                headers={"Authorization": f"Bearer {a.access}"},
                json={"crn": None},
            ).status_code

    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        codes = list(ex.map(lambda _: put(), range(2)))
    check("1. İki eşzamanlı PUT", "200, 200", codes, codes == [200, 200])
    check("2. Listede bir kez", "1", len(my_demands(a, z["id"])), len(my_demands(a, z["id"])) == 1)
    d1, _ = counts(z["id"])
    check("3. Talep yalnızca +1", d0 + 1, d1, d1 == d0 + 1)
    clear_demand(a, z["id"])


# ---------------------------------------------------------------------------
# US-04 — Topluluklar
# ---------------------------------------------------------------------------
def new_thread(u: User, title: str, cid: int | None = None) -> dict:
    cid = cid or R.data["X"]
    r = u.post(f"/communities/{cid}/threads", json={"title": title, "body": f"{title} metni"})
    return need(r, 201, "başlık açma")


def new_comment(u: User, thread_id: int, body: str) -> dict:
    return need(
        u.post(f"/communities/threads/{thread_id}/comments", json={"body": body}), 201, "yorum"
    )


def comments(u: User, thread_id: int) -> list[dict]:
    return u.all(f"/communities/threads/{thread_id}/comments")


@scenario("MT-US04-01", "P1", "Topluluğa katılmak üyelere özel içeriği açar")
def us04_01() -> None:
    a, x = U("ogrenci-a"), R.data["X"]
    new_thread(U("ogrenci-b"), f"Ön koşul başlığı {R.tag}")
    r = a.get(f"/communities/{x}")
    check(
        "1. Topluluk (üye değil)",
        "200, is_member: false",
        f"{r.status_code} {r.json().get('is_member')}",
        r.status_code == 200 and r.json()["is_member"] is False,
    )
    expect_status("1. Duyurular", a.get(f"/communities/{x}/announcements"), 200)
    expect_err("1. Başlıklar", a.get(f"/communities/{x}/threads"), 403, "COMMUNITY_MEMBERS_ONLY")
    r = a.get(f"/slides/courses/{R.data['X_course']['id']}/documents")
    check("1. Dokümanlar", "403", err(r), r.status_code == 403)
    r = a.get("/study-groups", params={"community_id": x})
    check("1. Çalışma grupları", "403", err(r), r.status_code == 403)
    r = a.put(f"/communities/{x}/membership")
    check(
        "2. Katıl",
        "200, is_member: true",
        err(r),
        r.status_code == 200 and r.json()["is_member"] is True,
    )
    r = a.get(f"/communities/{x}/threads")
    check(
        "2. Başlıklar",
        "200, en az 1",
        f"{r.status_code}",
        r.status_code == 200 and len(r.json()["items"]) >= 1,
    )
    expect_status(
        "2. Dokümanlar", a.get(f"/slides/courses/{R.data['X_course']['id']}/documents"), 200
    )
    expect_status("2. Çalışma grupları", a.get("/study-groups", params={"community_id": x}), 200)


@scenario("MT-US04-02", "P1", "Üye başlık açar ve yorum yazar; diğer üye görür")
def us04_02() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    r = a.post(
        f"/communities/{R.data['X']}/threads", json={"title": f"US04-02 {R.tag}", "body": "Soru"}
    )
    expect_status("1. ogrenci-a: başlık", r, 201)
    tid = r.json()["id"]
    expect_status("2. ogrenci-b: başlığı aç", b.get(f"/communities/threads/{tid}"), 200)
    r = b.post(f"/communities/threads/{tid}/comments", json={"body": "Cevap B"})
    expect_status("2. ogrenci-b: yorum", r, 201)
    found = [c for c in comments(a, tid) if c["id"] == r.json()["id"]]
    check(
        "3. ogrenci-a yorumu görür",
        "Cevap B",
        [c["body"] for c in found],
        found and found[0]["body"] == "Cevap B",
    )
    R.data["t_0402"] = tid


@scenario("MT-US04-03", "P1", "Yeni yorum 10 sn içinde polling ile görünür")
def us04_03() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    tid = R.data.get("t_0402") or new_thread(a, f"US04-03 {R.tag}")["id"]
    since = need(a.get(f"/communities/threads/{tid}/comments"), 200, "yorumlar")["next_since"]
    t0 = time.monotonic()
    cid = new_comment(b, tid, f"Polling yorumu {R.tag}")["id"]
    seen = None
    for _ in range(2):
        time.sleep(5)
        page = need(
            a.get(f"/communities/threads/{tid}/comments", params={"since": since}), 200, "polling"
        )
        since = page.get("next_since") or since
        if any(c["id"] == cid for c in page["items"]):
            seen = time.monotonic() - t0
            break
    check(
        "Yorum since ile 10 sn içinde döner (5 sn aralık)",
        "≤ 10 sn",
        f"{seen:.1f} sn" if seen else "görünmedi",
        seen is not None and seen <= 10.5,
    )


@scenario("MT-US04-04", "P1", "Boş başlık ve yorum gönderilemez")
def us04_04() -> None:
    a, x = U("ogrenci-a"), R.data["X"]
    before = len(a.all(f"/communities/{x}/threads"))
    r = a.post(f"/communities/{x}/threads", json={"title": "", "body": "metin"})
    expect_err("1. Boş başlık", r, 422, "VALIDATION_ERROR")
    r = a.post(f"/communities/{x}/threads", json={"title": "   ", "body": "   "})
    expect_err("1. Yalnızca boşluk başlık", r, 422, "VALIDATION_ERROR")
    tid = R.data.get("t_0402") or new_thread(a, f"US04-04 {R.tag}")["id"]
    n = len(comments(a, tid))
    r = a.post(f"/communities/threads/{tid}/comments", json={"body": "   "})
    expect_err("2. Yalnızca boşluk yorum", r, 422, "VALIDATION_ERROR")
    after = len(a.all(f"/communities/{x}/threads"))
    check(
        "Kayıt oluşmadı",
        "başlık ve yorum sayısı aynı",
        f"{before}→{after}, {n}→{len(comments(a, tid))}",
        after == before and len(comments(a, tid)) == n,
    )


@scenario("MT-US04-05", "P1", "Topluluktan ayrılınca üyelere özel içerik gizlenir")
def us04_05() -> None:
    a, x = U("ogrenci-a"), R.data["X"]
    tid = R.data.get("t_0402") or new_thread(a, f"US04-05 {R.tag}")["id"]
    expect_status("1. Ayrıl", a.delete(f"/communities/{x}/membership"), 204)
    r = a.get(f"/communities/{x}")
    check(
        "2. Topluluk",
        "200, is_member: false",
        f"{r.status_code} {r.json().get('is_member')}",
        r.status_code == 200 and r.json()["is_member"] is False,
    )
    expect_err("2. Başlıklar", a.get(f"/communities/{x}/threads"), 403, "COMMUNITY_MEMBERS_ONLY")
    expect_err(
        "3. Başlık adresi", a.get(f"/communities/threads/{tid}"), 403, "COMMUNITY_MEMBERS_ONLY"
    )
    need(a.put(f"/communities/{x}/membership"), 200, "(temizlik) yeniden katıl")


@scenario("MT-US04-06", "P1", "Admin, moderatörü olmadığı toplulukta duyuru yayımlar")
def us04_06() -> None:
    title = f"Admin duyurusu {R.tag}"
    r = U("admin").post(
        f"/communities/{R.data['X']}/announcements", json={"title": title, "body": "Metin"}
    )
    expect_status("1. Admin: X'te duyuru", r, 201)
    first = U("ogrenci-a").get(f"/communities/{R.data['X']}/announcements").json()["items"][0]
    check("2. ogrenci-a: ilk sırada", title, first["title"], first["title"] == title)


@scenario("MT-US04-08", "P2", "Topluluğa iki kez katılmak tek üyelik bırakır")
def us04_08() -> None:
    a, y = U("ogrenci-a"), R.data["Y"]
    if a.get(f"/communities/{y}").json()["is_member"]:
        need(a.delete(f"/communities/{y}/membership"), 204, "ön koşul: ayrıl")
    n0 = a.get(f"/communities/{y}").json()["member_count"]

    def put() -> int:
        with client() as c:
            return c.put(
                f"/communities/{y}/membership", headers={"Authorization": f"Bearer {a.access}"}
            ).status_code

    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        codes = list(ex.map(lambda _: put(), range(2)))
    check("1. İki eşzamanlı katılım (Y)", "200, 200", codes, codes == [200, 200])
    mine = [c for c in a.all("/communities/mine") if c["id"] == y]
    n1 = a.get(f"/communities/{y}").json()["member_count"]
    check(
        "2. Topluluklarım'da bir kez, üye sayısı +1",
        f"1, {n0 + 1}",
        f"{len(mine)}, {n1}",
        len(mine) == 1 and n1 == n0 + 1,
    )
    need(a.delete(f"/communities/{y}/membership"), 204, "(temizlik) Y'den ayrıl")


# ---------------------------------------------------------------------------
# US-05/06 — Dilekçeler
# ---------------------------------------------------------------------------
def new_code() -> str:
    letters = "".join(random.choice(string.ascii_uppercase) for _ in range(4))
    return f"{letters} {random.randint(100, 999)}"


def threshold() -> dict:
    return need(U("admin").get("/admin/petition-threshold"), 200, "eşik")


def set_threshold(value: int) -> httpx.Response:
    return U("admin").put("/admin/petition-threshold", json={"threshold": value})


def restore_threshold(old: dict) -> None:
    if old["threshold"] is None:
        manual("Eşiği geri al", "önceki eşik boştu (unset); silme ucu yok, kayda yazılır")
        return
    r = set_threshold(old["threshold"])
    check(
        f"Eşiği geri al ({old['threshold']}, önceki kaynak {old['source']})",
        "200",
        err(r),
        r.status_code == 200,
    )


def petition_ids(u: User, course_id: int) -> list[int]:
    return [p["id"] for p in u.all("/petitions", params={"course_id": course_id})]


@scenario("MT-US05-01", "P1", "Kontenjan ve yeni şube dilekçesi")
def us05_01() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    ids = []
    for typ in ("quota_increase", "new_section"):
        r = a.post(
            "/petitions",
            json={
                "type": typ,
                "course_id": z["id"],
                "title": f"{typ} {R.tag}",
                "body": "Gerekçe metni.",
            },
        )
        check(
            f"{typ}: oluştur",
            "201, signature_count: 0",
            f"{err(r)} {r.json().get('signature_count')}",
            r.status_code == 201 and r.json()["signature_count"] == 0,
        )
        ids.append(r.json().get("id"))
    listed = petition_ids(U("ogrenci-b"), z["id"])
    check(
        "3. GET /petitions?course_id=Z", "iki dilekçe listede", ids, all(i in listed for i in ids)
    )
    R.data["quota_petition"] = ids[0]


@scenario("MT-US05-02", "P1", "AI taslağı düzenlenerek yayımlanır")
def us05_02() -> None:
    a, z = U("ogrenci-a"), R.data["Z"]
    before = petition_ids(a, z["id"])
    t0 = time.monotonic()
    r = a.post(
        "/petitions/draft",
        json={
            "type": "quota_increase",
            "course_id": z["id"],
            "reason": "Kontenjan yetersiz, bekleme listesi uzun.",
        },
    )
    dt = time.monotonic() - t0
    ok = r.status_code == 200 and bool(r.json().get("title")) and bool(r.json().get("body"))
    check(
        "1. Taslak iste",
        "200, title ve body dolu, ≤ 60 sn",
        f"{err(r)}, {dt:.1f} sn",
        ok and dt <= 60,
    )
    if not ok:
        return
    check(
        "Taslak saklanmaz",
        "liste aynı",
        "aynı" if petition_ids(a, z["id"]) == before else "FARKLI",
        petition_ids(a, z["id"]) == before,
    )
    body = r.json()["body"] + "\nBu cümle regresyonda eklendi."
    r = a.post(
        "/petitions",
        json={
            "type": "quota_increase",
            "course_id": z["id"],
            "title": r.json()["title"][:200],
            "body": body,
        },
    )
    check(
        "3. Düzenlenmiş metinle yayımla",
        "201, body düzenlenmiş",
        err(r),
        r.status_code == 201 and r.json()["body"] == body,
    )
    r = a.post(
        "/petitions/draft", json={"type": "quota_increase", "course_id": 999999, "reason": "x"}
    )
    expect_err("(ek) Olmayan ders", r, 404, "COURSE_NOT_FOUND")


@scenario("MT-US05-03", "P1", "Dilekçe bir kez imzalanır; imza geri çekilebilir")
def us05_03() -> None:
    b = U("ogrenci-b")
    pid = R.data.get("quota_petition")
    if not pid:
        raise Skip("MT-US05-01 çalışmadı")
    n0 = b.get(f"/petitions/{pid}").json()["signature_count"]
    r = b.put(f"/petitions/{pid}/signature")
    check(
        "1. İmzala",
        f"200, {n0 + 1}, my_signature",
        f"{err(r)} {r.json().get('signature_count')}",
        r.status_code == 200
        and r.json()["signature_count"] == n0 + 1
        and r.json()["my_signature"] is True,
    )
    r = b.put(f"/petitions/{pid}/signature")
    expect_err(
        "2. Tekrar imzala", r, 409, "PETITION_ALREADY_SIGNED", "Bu dilekçeyi zaten imzaladınız."
    )
    check(
        "2. Sayı değişmedi",
        n0 + 1,
        b.get(f"/petitions/{pid}").json()["signature_count"],
        b.get(f"/petitions/{pid}").json()["signature_count"] == n0 + 1,
    )
    expect_status("3. İmzayı geri çek", b.delete(f"/petitions/{pid}/signature"), 204)
    p = b.get(f"/petitions/{pid}").json()
    check(
        "3. Sayı −1, my_signature: false",
        n0,
        f"{p['signature_count']} {p['my_signature']}",
        p["signature_count"] == n0 and p["my_signature"] is False,
    )


@scenario("MT-US05-04", "P1", "Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır")
def us05_04() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    old = threshold()
    check(
        "Ön koşul: eşik okunur", "threshold, source", f"{old['threshold']} ({old['source']})", True
    )
    expect_err(
        "(ek) Öğrenci: eşik değiştir",
        a.put("/admin/petition-threshold", json={"threshold": 2}),
        403,
        "FORBIDDEN",
    )
    expect_err("(ek) threshold: 0", set_threshold(0), 422, "VALIDATION_ERROR")
    r = set_threshold(2)
    check(
        "Ön koşul: eşik 2",
        "200, source: admin",
        f"{err(r)} {r.json().get('source')}",
        r.status_code == 200 and r.json()["source"] == "admin",
    )
    try:
        code = new_code()
        r = a.post(
            "/petitions",
            json={
                "type": "unoffered_course",
                "course_code": code,
                "course_name": "Regresyon Dersi",
                "title": f"{code} açılsın",
                "body": "Gerekçe.",
            },
        )
        check(f"1. Açılmayan ders dilekçesi ({code})", "201", err(r), r.status_code == 201)
        pid = r.json()["id"]
        R.data["unoffered"] = (pid, code)
        r = b.post(
            "/petitions",
            json={
                "type": "unoffered_course",
                "course_code": code,
                "course_name": "Aynı",
                "title": "Aynı kod",
                "body": "x",
            },
        )
        expect_err("(ek) Kullanılmış kod", r, 409, "PETITION_DUPLICATE_COURSE")
        expect_status("2. ogrenci-a imzalar", a.put(f"/petitions/{pid}/signature"), 200)
        expect_status("3. ogrenci-b imzalar", b.put(f"/petitions/{pid}/signature"), 200)
        p = a.get(f"/petitions/{pid}").json()
        check(
            "3. signature_count: 2, community_id dolu",
            "2, dolu",
            f"{p['signature_count']}, {p['community_id']}",
            p["signature_count"] == 2 and p["community_id"] is not None,
        )
        cid = p["community_id"]
        for u in (a, b):
            ids = [c["id"] for c in u.all("/communities/mine")]
            check(f"4. {u.key}: topluluklarım", "yeni topluluk listede", cid in ids, cid in ids)
        if cid:
            for key in ("ogrenci-a", "ogrenci-b"):
                R.expect_notif.append((key, "petition_community_created", "community", cid, 1))
    finally:
        restore_threshold(old)


@scenario("MT-US05-05", "P1", "Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz")
def us05_05() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    old = threshold()
    need(set_threshold(2), 200, "ön koşul: eşik 2")
    try:
        code = new_code()
        r = a.post(
            "/petitions",
            json={
                "type": "unoffered_course",
                "course_code": code,
                "course_name": "Regresyon İki",
                "title": f"{code} açılsın",
                "body": "Gerekçe.",
            },
        )
        pid = need(r, 201, "dilekçe")["id"]
        expect_status("1. ogrenci-a imzalar", a.put(f"/petitions/{pid}/signature"), 200)
        expect_status("1. ogrenci-a geri çeker", a.delete(f"/petitions/{pid}/signature"), 204)
        expect_status("2. ogrenci-b imzalar", b.put(f"/petitions/{pid}/signature"), 200)
        p = a.get(f"/petitions/{pid}").json()
        check(
            "3. signature_count: 1, community_id: null",
            "1, None",
            f"{p['signature_count']}, {p['community_id']}",
            p["signature_count"] == 1 and p["community_id"] is None,
        )
        listed = [x["id"] for x in a.all("/petitions", params={"type": "unoffered_course"})]
        check("3. Dilekçe listede", "listede", pid in listed, pid in listed)
    finally:
        restore_threshold(old)


@scenario("MT-US06-01", "P2", "İmzalayan kendi PDF'ini indirir")
def us06_01() -> None:
    if "unoffered" not in R.data:
        raise Skip("MT-US05-04 çalışmadı (iki imzalı dilekçe yok)")
    pid, _ = R.data["unoffered"]
    b = U("ogrenci-b")
    expect_status("1. ogrenci-b: imzayı geri çek", b.delete(f"/petitions/{pid}/signature"), 204)
    expect_err(
        "1. ogrenci-b: imzasız PDF",
        b.get(f"/petitions/{pid}/pdf"),
        403,
        "PETITION_NOT_SIGNED",
    )
    expect_status("2. ogrenci-b: imzala", b.put(f"/petitions/{pid}/signature"), 200)
    r = b.get(f"/petitions/{pid}/pdf")
    ok = r.status_code == 200 and r.content.startswith(b"%PDF")
    check(
        "2. ogrenci-b: PDF",
        "200, application/pdf",
        f"{r.status_code} {r.headers.get('content-type')}",
        ok,
    )
    if not ok:
        return
    try:
        import io

        from pypdf import PdfReader

        text = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
    except ImportError:
        manual("3. PDF metni", "pypdf kurulu değil")
        return
    p = b.get(f"/petitions/{pid}").json()
    check(
        "3. Ders ve imza sayısı PDF'te",
        f"'{p['course_code']}', '{p['signature_count']} öğrenci imzaladı'",
        f"ders={'var' if p['course_code'] in text else 'YOK'}, "
        f"imza={'öğrenci imzaladı' in text}",
        p["course_code"] in text and f"{p['signature_count']} öğrenci imzaladı" in text,
    )
    check(
        "3. İmza tarihi, e-posta ve imza alanı; başkasının e-postası yok",
        f"'Tarih:', '{b.email}', 'İmza:'",
        f"tarih={'Tarih:' in text}, e-posta={b.email in text}, "
        f"diğer={U('ogrenci-a').email in text}",
        "Tarih:" in text
        and b.email in text
        and "İmza:" in text
        and U("ogrenci-a").email not in text,
    )
    check(
        "3. Türkçe karakterler",
        "ı, ş, ğ, İ okunur",
        "var" if re.search("[ıışğİÇÖÜ]", text) else "YOK",
        bool(re.search("[ışğİÇÖÜ]", text)),
    )


# ---------------------------------------------------------------------------
# US-07 — Çalışma grupları
# ---------------------------------------------------------------------------
def group(u: User, name: str, visibility: str) -> dict:
    r = u.post(
        "/study-groups",
        json={
            "community_id": R.data["X"],
            "name": f"{name} {R.tag}",
            "visibility": visibility,
            "description": "Regresyon",
        },
    )
    return need(r, 201, "grup oluşturma")


def member_ids(gid: int) -> list[int]:
    return [m["user"]["id"] for m in U("ogrenci-a").all(f"/study-groups/{gid}/members")]


@scenario("MT-US07-01", "P1", "Özel grup; davet kabul ve ret; grup başlığı")
def us07_01() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    r = a.post(
        "/study-groups",
        json={"community_id": R.data["X"], "name": f"Özel grup {R.tag}", "visibility": "private"},
    )
    expect_status("1. Özel grup", r, 201)
    gid = r.json()["id"]
    listed = [g["id"] for g in b.all("/study-groups", params={"community_id": R.data["X"]})]
    check("1. X'in grup listesinde", "listede", gid in listed, gid in listed)
    for u in (b, m):
        expect_status(
            f"2. {u.key}'i davet et",
            a.post(f"/study-groups/{gid}/invitations", json={"user_id": u.id}),
            204,
        )
        R.expect_notif.append((u.key, "group_invitation", "study_group", gid, 1))
    for u in (b, m):
        inv = [i["group"]["id"] for i in u.all("/study-groups/invitations")]
        check(f"3–4. {u.key}: bekleyen davetler", "grup listede", gid in inv, gid in inv)
    expect_status("3. ogrenci-b kabul", b.post(f"/study-groups/{gid}/invitation/accept"), 204)
    expect_status("4. moderator-x ret", m.post(f"/study-groups/{gid}/invitation/decline"), 204)
    ids = member_ids(gid)
    check(
        "Üyeler",
        "b var, moderator-x yok",
        f"b={b.id in ids}, m={m.id in ids}",
        b.id in ids and m.id not in ids,
    )
    r = b.post(f"/study-groups/{gid}/messages", json={"body": f"Merhaba grup {R.tag}"})
    expect_status("5. ogrenci-b grup başlığına yazar", r, 201)
    msgs = [x["body"] for x in a.all(f"/study-groups/{gid}/messages")]
    check(
        "6. ogrenci-a mesajı görür",
        "mesaj listede",
        f"Merhaba grup {R.tag}" in msgs,
        f"Merhaba grup {R.tag}" in msgs,
    )


@scenario("MT-US07-02", "P1", "Açık gruba doğrudan katılınır")
def us07_02() -> None:
    b = U("ogrenci-b")
    gid = group(U("ogrenci-a"), "Açık grup", "public")["id"]
    r = b.put(f"/study-groups/{gid}/membership")
    check("1. Katıl", "200, üye", f"{err(r)} {r.json().get('my_status')}", r.status_code == 200)
    expect_status("2. Başlık okunur", b.get(f"/study-groups/{gid}/messages"), 200)
    expect_status(
        "2. Başlığa yazılır",
        b.post(f"/study-groups/{gid}/messages", json={"body": "Açık grupta"}),
        201,
    )
    R.data["public_group"] = gid


@scenario("MT-US07-03", "P1", "Özel gruba katılma isteği kabul ve reddedilir")
def us07_03() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    gid = group(a, "İstek grubu", "private")["id"]
    for u in (b, m):
        expect_status(
            f"1. {u.key}: katılma isteği", u.post(f"/study-groups/{gid}/join-requests"), 204
        )
    ids = member_ids(gid)
    check(
        "1. İkisi de henüz üye değil",
        "değil",
        f"b={b.id in ids}, m={m.id in ids}",
        b.id not in ids and m.id not in ids,
    )
    reqs = [x["user"]["id"] for x in a.all(f"/study-groups/{gid}/join-requests")]
    check("2. İki istek grup sayfasında", "ikisi", reqs, b.id in reqs and m.id in reqs)
    expect_status(
        "2. ogrenci-b'yi kabul", a.post(f"/study-groups/{gid}/join-requests/{b.id}/accept"), 204
    )
    expect_status(
        "2. moderator-x'i reddet", a.post(f"/study-groups/{gid}/join-requests/{m.id}/reject"), 204
    )
    expect_status("3. ogrenci-b başlığı açar", b.get(f"/study-groups/{gid}/messages"), 200)
    expect_err(
        "3. moderator-x başlığı açamaz",
        m.get(f"/study-groups/{gid}/messages"),
        403,
        "NOT_GROUP_MEMBER",
    )
    R.expect_notif += [
        ("ogrenci-a", "group_join_request", "study_group", gid, 2),
        ("ogrenci-b", "group_request_accepted", "study_group", gid, 1),
        ("moderator-x", "group_request_rejected", "study_group", gid, 1),
    ]
    R.data["request_group"] = gid


@scenario("MT-US07-04", "P1", "Gruptan çıkarılan üye grup başlığına erişemez")
def us07_04() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    gid = R.data.get("request_group")
    if not gid:
        raise Skip("MT-US07-03 çalışmadı")
    expect_status("Ön koşul: ogrenci-b başlığı açmış", b.get(f"/study-groups/{gid}/messages"), 200)
    expect_status("1. ogrenci-b'yi çıkar", a.delete(f"/study-groups/{gid}/members/{b.id}"), 204)
    R.expect_notif.append(("ogrenci-b", "group_removed", "study_group", gid, 1))
    expect_err("2. Başlığı yenile", b.get(f"/study-groups/{gid}/messages"), 403, "NOT_GROUP_MEMBER")
    expect_err(
        "2. Mesaj gönder",
        b.post(f"/study-groups/{gid}/messages", json={"body": "x"}),
        403,
        "NOT_GROUP_MEMBER",
    )
    pub = R.data.get("public_group")
    if pub:
        need(a.delete(f"/study-groups/{pub}/members/{b.id}"), 204, "açık gruptan çıkar")
        R.expect_notif.append(("ogrenci-b", "group_removed", "study_group", pub, 1))
        expect_err(
            "(ek) Açık gruba yeniden katılma",
            b.put(f"/study-groups/{pub}/membership"),
            403,
            "REMOVED_FROM_GROUP",
        )


@scenario("MT-US07-05", "P1", "Üye olmayan başlığı göremez; topluluk dışı davet edilemez")
def us07_05() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    pub = group(a, "Açık iki", "public")["id"]
    priv = group(a, "Özel iki", "private")["id"]
    expect_err(
        "1. Açık grubun başlığı", b.get(f"/study-groups/{pub}/messages"), 403, "NOT_GROUP_MEMBER"
    )
    expect_err(
        "1. Özel grubun başlığı", b.get(f"/study-groups/{priv}/messages"), 403, "NOT_GROUP_MEMBER"
    )
    expect_err(
        "(ek) Özel gruba doğrudan katılma",
        b.put(f"/study-groups/{priv}/membership"),
        403,
        "GROUP_PRIVATE",
    )
    expect_err(
        "(ek) Açık gruba katılma isteği",
        b.post(f"/study-groups/{pub}/join-requests"),
        409,
        "GROUP_PUBLIC",
    )
    r = a.post(f"/study-groups/{priv}/invitations", json={"user_id": U("ogrenci-c").id})
    expect_err("2. ogrenci-c'yi (X dışı) davet", r, 422, "NOT_COMMUNITY_MEMBER")


@scenario("MT-US07-06", "P1", "Sahiplik devri; eski sahip ayrılabilir, yeni sahip ayrılamaz")
def us07_06() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    gid = group(a, "Devir grubu", "public")["id"]
    need(b.put(f"/study-groups/{gid}/membership"), 200, "ogrenci-b katılır")
    r = a.put(f"/study-groups/{gid}/owner", json={"user_id": m.id})
    expect_err("1. Üye olmayana devir", r, 422, "TARGET_NOT_GROUP_MEMBER")
    r = a.put(f"/study-groups/{gid}/owner", json={"user_id": b.id})
    check(
        "2. ogrenci-b'ye devir",
        "200, owner = ogrenci-b",
        f"{err(r)} {r.json().get('owner', {}).get('id')}",
        r.status_code == 200 and r.json()["owner"]["id"] == b.id,
    )
    r = a.post(f"/study-groups/{gid}/invitations", json={"user_id": m.id})
    expect_err("3. Eski sahip davet eder", r, 403, "NOT_GROUP_OWNER")
    expect_err(
        "4. Yeni sahip ayrılır",
        b.delete(f"/study-groups/{gid}/membership"),
        409,
        "OWNER_CANNOT_LEAVE",
    )
    expect_status("5. Eski sahip ayrılır", a.delete(f"/study-groups/{gid}/membership"), 204)


# ---------------------------------------------------------------------------
# US-08/09/10 — Doküman ve asistan
# ---------------------------------------------------------------------------
def make_pdf(pages: list[str]) -> bytes:
    """Metni çıkarılabilen küçük bir PDF (Helvetica, ASCII)."""

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    n = len(pages)
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] /Count {n} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        lines = " ".join(f"({esc(line)}) Tj T*" for line in text.split("\n"))
        stream = f"BT /F1 12 Tf 72 720 Td 16 TL {lines} ET".encode("latin-1")
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>".encode()
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


SLIDES_V1 = [
    "Merge sort is a divide and conquer sorting algorithm.\nMerge sort runs in O(n log n) time in the worst case.\nMerge sort needs O(n) extra memory for merging.",
    "Quicksort chooses a pivot element and partitions the array.\nIn the worst case quicksort runs in O(n^2) time.\nThe average running time of quicksort is O(n log n).",
    "Binary search works only on a sorted array.\nBinary search runs in O(log n) time.",
]
SLIDES_V2 = [p + "\nRevised in the second version of the slides." for p in SLIDES_V1]
Q1 = "What is the worst case running time of merge sort?"
# Büyük/küçük harf, noktalama ve boşluk farkı; büyük "I" yok (Türkçe küçültmede "ı" olur).
Q1_VARIANT = "  what is the WORST case   running time of merge sort  "
Q_NOT_COVERED = "Who won the football World Cup final in 1966?"


def upload(u: User, data: bytes, name: str, consent: bool = True, ctype: str = "application/pdf"):
    return u.post(
        f"/slides/courses/{R.data['X_course']['id']}/documents",
        files={"file": (name, data, ctype)},
        data={"title": f"Regresyon slaytı {R.tag}", "share_consent": str(consent).lower()},
    )


def docs(u: User) -> list[dict]:
    return u.all(f"/slides/courses/{R.data['X_course']['id']}/documents")


def ask(u: User, doc_id: int, q: str) -> tuple[httpx.Response, float]:
    t0 = time.monotonic()
    r = u.post(f"/slides/documents/{doc_id}/questions", json={"question": q})
    return r, time.monotonic() - t0


def log_lines(mark: str, needle: str) -> list[str] | None:
    if not R.local:
        return None
    return [ln for ln in api_logs(mark).splitlines() if needle in ln]


@scenario("MT-US08-01", "P1", "Moderatör paylaşım onayıyla PDF ekler")
def us08_01() -> None:
    pdf = make_pdf(SLIDES_V1)
    expect_err(
        "1. ogrenci-a: doküman ekle",
        upload(U("ogrenci-a"), pdf, "slayt.pdf"),
        403,
        "NOT_COMMUNITY_MODERATOR",
    )
    r = upload(U("moderator-x"), pdf, "slayt.pdf")
    check(
        "2. moderator-x: PDF + onay",
        "201",
        f"{err(r)} sayfa={r.json().get('page_count')}",
        r.status_code == 201,
    )
    doc = r.json()
    ids = [d["id"] for d in docs(U("ogrenci-a"))]
    check("3. ogrenci-a: kütüphanede", "listede", doc.get("id") in ids, doc.get("id") in ids)
    R.data["doc"] = doc


@scenario("MT-US08-02", "P1", "Onaysız, PDF olmayan, 20 MB'tan büyük dosya eklenemez")
def us08_02() -> None:
    m = U("moderator-x")
    n0 = len(docs(m))
    expect_err(
        "1. Onaysız PDF",
        upload(m, make_pdf(SLIDES_V1), "slayt.pdf", consent=False),
        422,
        "SHARE_CONSENT_REQUIRED",
    )
    docx = b"PK\x03\x04" + b"\x00" * 200
    r = upload(
        m,
        docx,
        "slayt.docx",
        ctype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    expect_err("2. .docx", r, 422, "DOCUMENT_NOT_PDF")
    big = b"%PDF-1.4\n" + b"0" * (20 * 1024 * 1024 + 1024)
    expect_err("3. 20 MB üstü PDF", upload(m, big, "buyuk.pdf"), 413, "DOCUMENT_TOO_LARGE")
    check("Kütüphanede yeni doküman yok", n0, len(docs(m)), len(docs(m)) == n0)


def need_doc() -> int:
    if "doc" not in R.data:
        raise Skip("MT-US08-01 çalışmadı (doküman yok)")
    return R.data["doc"]["id"]


@scenario("MT-US09-01", "P1", "Dokümana sorulan soru sayfa referanslı cevap alır")
def us09_01() -> None:
    did = need_doc()
    r, dt = ask(U("ogrenci-a"), did, Q1)
    body = r.json()
    R.data["q1"] = body
    check(
        "2. Soru",
        "200, is_not_covered: false",
        f"{err(r)}, nc={body.get('is_not_covered')}, refs={body.get('page_refs')}, {dt:.1f} sn",
        r.status_code == 200 and body["is_not_covered"] is False,
    )
    if R.local and not body.get("page_refs"):
        manual("Sayfa referansı (page_refs ≥ 1, sayfa 1)", "fake LLM [Slayt #S] üretmez")
        return
    check(
        "Referans cevabı içeren sayfa (1)",
        "page_refs ≥ 1, 1 ∈ page_refs",
        body.get("page_refs"),
        1 in (body.get("page_refs") or []),
    )


@scenario("MT-US09-02", "P1", "Dokümanda olmayan soru 'kapsanmıyor' cevabı alır")
def us09_02() -> None:
    did = need_doc()
    mark = log_mark()
    r, _ = ask(U("ogrenci-a"), did, Q_NOT_COVERED)
    b1 = r.json()
    check(
        "1. İlgisiz soru",
        "200, is_not_covered: true, page_refs: []",
        f"{err(r)}, nc={b1.get('is_not_covered')}, refs={b1.get('page_refs')}",
        r.status_code == 200
        and b1["is_not_covered"] is True
        and b1["page_refs"] == []
        and b1["answer_text"] == MSG["not_covered"],
    )
    r, _ = ask(U("ogrenci-b"), did, Q_NOT_COVERED)
    b2 = r.json()
    check(
        "2. ogrenci-b aynı soru",
        "200, aynı qa_id ve metin",
        f"{err(r)}, qa_id {b1.get('qa_id')}→{b2.get('qa_id')}",
        r.status_code == 200
        and b2["qa_id"] == b1["qa_id"]
        and b2["answer_text"] == b1["answer_text"],
    )
    hits = log_lines(mark, f"qcache hit kind=exact qa_id={b1.get('qa_id')}")
    ai = log_lines(mark, "AI kullanımı: module=slides operation=answer")
    if hits is None:
        manual("Log: qcache hit ve AI kullanımı satırı", "Railway logunda elle bakılır")
    else:
        check(
            "Log: qcache hit, AI çağrısı yok",
            "≥1 hit, 0 AI satırı",
            f"{len(hits)} hit, {len(ai or [])} AI",
            len(hits) >= 1 and not ai,
        )


@scenario("MT-US09-03", "P1", "Aynı soru tekrar sorulunca saklanan cevap anında döner")
def us09_03() -> None:
    did = need_doc()
    q1 = R.data.get("q1")
    if not q1:
        raise Skip("MT-US09-01 çalışmadı")
    mark = log_mark()
    r, dt = ask(U("ogrenci-b"), did, Q1_VARIANT)
    b = r.json()
    same = all(b.get(k) == q1[k] for k in ("qa_id", "answer_version", "answer_text", "page_refs"))
    check(
        "1. Aynı soru (büyük/küçük harf, noktalama farkı)",
        "200, aynı cevap, ≤ 1 sn",
        f"{err(r)}, aynı={same}, {dt:.2f} sn",
        r.status_code == 200 and same and dt <= 1.0,
    )
    hits = log_lines(mark, f"qcache hit kind=exact qa_id={q1['qa_id']}")
    ai = log_lines(mark, "AI kullanımı: module=slides operation=answer")
    if hits is None:
        manual("2. Log: qcache hit, yeni AI satırı yok", "Railway logunda elle bakılır")
    else:
        check(
            "2. Log: qcache hit, yeni AI satırı yok",
            "≥1 hit, 0 AI",
            f"{len(hits)} hit, {len(ai or [])} AI",
            len(hits) >= 1 and not ai,
        )


@scenario("MT-US09-04", "P1", "Topluluk üyesi olmayan dokümanları ve asistanı açamaz")
def us09_04() -> None:
    did = need_doc()
    c = U("ogrenci-c")
    r = c.get(f"/slides/courses/{R.data['X_course']['id']}/documents")
    expect_err("1. Doküman listesi", r, 403, "NOT_COMMUNITY_MEMBER")
    r, _ = ask(c, did, Q1)
    expect_err("2. Asistana soru", r, 403, "NOT_COMMUNITY_MEMBER")


@scenario("MT-US10-02", "P1", "Bildirilen cevap kaldırılınca aynı soru yeni cevap alır")
def us10_02() -> None:
    did = need_doc()
    q1 = R.data.get("q1")
    if not q1:
        raise Skip("MT-US09-01 çalışmadı")
    b, m, a = U("ogrenci-b"), U("moderator-x"), U("ogrenci-a")
    r = b.post(
        "/reports",
        json={
            "item_type": "answer",
            "item_id": q1["qa_id"],
            "answer_version": q1["answer_version"],
            "reason": "Cevap yanlış görünüyor.",
        },
    )
    expect_status("1. Cevabı bildir", r, 201)
    item = find_item(m, "answer", q1["qa_id"])
    check(
        "2. Kuyrukta, gerekçesiyle",
        "open, gerekçe var",
        f"{item and item['state']}, {item and [x['reason'] for x in item['reports']]}",
        bool(item)
        and item["state"] == "open"
        and any(x["reason"] == "Cevap yanlış görünüyor." for x in item["reports"]),
    )
    if not item:
        return
    r = m.post(f"/moderation/items/{item['id']}/remove")
    check(
        "2. Kaldır",
        "200, removed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "removed",
    )
    r, _ = ask(a, did, Q1)
    nb = r.json()
    check(
        "3. Aynı soru: yeni cevap",
        f"aynı qa_id, answer_version {q1['answer_version'] + 1}",
        f"{err(r)}, qa_id={nb.get('qa_id')}, v={nb.get('answer_version')}",
        r.status_code == 200
        and nb["qa_id"] == q1["qa_id"]
        and nb["answer_version"] == q1["answer_version"] + 1,
    )
    r = a.post(
        "/reports",
        json={
            "item_type": "answer",
            "item_id": q1["qa_id"],
            "answer_version": q1["answer_version"],
            "reason": "Eski",
        },
    )
    expect_err(
        "4. Eski sürümü bildir",
        r,
        409,
        "ANSWER_VERSION_OUTDATED",
        "Bu cevap yenilendi. Güncel cevabı bildirebilirsiniz.",
    )
    r = a.post(
        "/reports", json={"item_type": "thread", "item_id": 1, "answer_version": 1, "reason": "x"}
    )
    expect_err("(ek) thread + answer_version", r, 422, "VALIDATION_ERROR")
    r = a.post("/reports", json={"item_type": "answer", "item_id": q1["qa_id"], "reason": "x"})
    expect_err("(ek) answer, answer_version yok", r, 422, "VALIDATION_ERROR")
    R.data["q1"] = nb


@scenario("MT-US08-03", "P1", "Doküman değiştirilince eski cevaplar kullanılmaz")
def us08_03() -> None:
    did = need_doc()
    q1 = R.data.get("q1")
    if not q1:
        raise Skip("MT-US09-01 çalışmadı")
    m = U("moderator-x")
    v0 = R.data["doc"]["document_version"]
    r = m.put(
        f"/slides/documents/{did}/file",
        files={"file": ("slayt-v2.pdf", make_pdf(SLIDES_V2), "application/pdf")},
        data={"share_consent": "true"},
    )
    check(
        "1. Yeni sürüm yükle",
        f"200, document_version {v0 + 1}",
        f"{err(r)} v={r.json().get('document_version')}",
        r.status_code == 200 and r.json()["document_version"] == v0 + 1,
    )
    manual("2. 'Önceki sürüme dayalı' işareti", "⏳ #42 (soru listesi)")
    mark = log_mark()
    r, _ = ask(U("ogrenci-b"), did, Q1)
    nb = r.json()
    check(
        "3. Aynı soru: yeni sürümden yeni cevap",
        f"document_version {v0 + 1}, qa_id ≠ {q1['qa_id']}",
        f"{err(r)}, v={nb.get('document_version')}, qa_id={nb.get('qa_id')}",
        r.status_code == 200 and nb["document_version"] == v0 + 1 and nb["qa_id"] != q1["qa_id"],
    )
    hits = log_lines(mark, "qcache hit")
    ai = log_lines(mark, "AI kullanımı: module=slides operation=answer")
    if hits is None:
        manual("3. Log: qcache hit yok, yeni AI satırı var", "Railway logunda elle bakılır")
    elif nb.get("is_not_covered"):
        check(
            "3. Log: qcache hit yok (kapsanmıyor: AI çağrılmaz)",
            "0 hit",
            f"{len(hits)} hit",
            not hits,
        )
    else:
        check(
            "3. Log: qcache hit yok, yeni AI satırı var",
            "0 hit, ≥1 AI",
            f"{len(hits)} hit, {len(ai or [])} AI",
            not hits and len(ai or []) >= 1,
        )


@scenario("MT-US08-04", "P1", "Kaldırılan doküman soru ve cevaplarıyla kaybolur")
def us08_04() -> None:
    did = need_doc()
    expect_status("1. Dokümanı kaldır", U("moderator-x").delete(f"/slides/documents/{did}"), 204)
    ids = [d["id"] for d in docs(U("ogrenci-a"))]
    check("2. Kütüphanede yok", "yok", did in ids, did not in ids)
    r, _ = ask(U("ogrenci-a"), did, Q1)
    expect_err("2. Soru sorulamaz", r, 404, "DOCUMENT_NOT_FOUND")


# ---------------------------------------------------------------------------
# US-13 — Check-in ve rozetler
# ---------------------------------------------------------------------------
def badges(u: User) -> dict:
    return need(u.get("/badges"), 200, "rozetler")


def earned_location_ids(u: User) -> set[int]:
    return {b["location_id"] for b in badges(u)["location_badges"] if b["earned_at"]}


def unvisited(u: User, n: int = 1) -> list[dict]:
    seen = earned_location_ids(u)
    out = [loc for loc in R.data["locations"] if loc["id"] not in seen][:n]
    if len(out) < n:
        raise Skip(f"{u.key} için check-in yapılmamış {n} lokasyon yok")
    return out


@scenario("MT-US13-01", "P1", "Yarıçap içinde check-in (API)")
def us13_01() -> None:
    a = U("ogrenci-a")
    loc = unvisited(a)[0]
    r = a.post(
        "/checkins",
        json={
            "location_id": loc["id"],
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "accuracy_m": 10,
        },
    )
    body = r.json()
    kinds = [(b["kind"], b["name"]) for b in body.get("new_badges", [])]
    check(
        f"Check-in: {loc['name']}",
        "201, is_repeat: false, lokasyon rozeti",
        f"{err(r)}, repeat={body.get('is_repeat')}, {kinds}",
        r.status_code == 201
        and body["is_repeat"] is False
        and any(b["kind"] == "location" for b in body["new_badges"]),
    )
    manual("NFR-07 (en fazla 3 adım)", "mobil ekran adımı (⏳ #30)")


@scenario("MT-US13-02", "P1", "Yarıçap dışında check-in reddedilir, mesafe gösterilir")
def us13_02() -> None:
    a = U("ogrenci-a")
    loc = R.data["locations"][0]
    before = badges(a)
    lat = loc["latitude"] + (loc["checkin_radius_m"] + 61) / 111_320
    r = a.post(
        "/checkins", json={"location_id": loc["id"], "latitude": lat, "longitude": loc["longitude"]}
    )
    det = r.json().get("error", {}).get("details", {})
    dist = det.get("distance_m")
    check(
        "Yarıçap dışı",
        "422 OUTSIDE_CHECKIN_RADIUS, distance_m 10'un katı > yarıçap",
        f"{err(r)}, distance_m={dist}, radius={det.get('checkin_radius_m')}",
        is_err(r, 422, "OUTSIDE_CHECKIN_RADIUS")
        and dist is not None
        and dist % 10 == 0
        and dist > loc["checkin_radius_m"]
        and det.get("checkin_radius_m") == loc["checkin_radius_m"],
    )
    check(
        "Rozetler değişmedi",
        "aynı",
        "aynı" if badges(a) == before else "FARKLI",
        badges(a) == before,
    )
    r = a.post("/checkins", json={"location_id": 999999, "latitude": 41.1, "longitude": 29.0})
    expect_err("Olmayan lokasyon", r, 404, "LOCATION_NOT_FOUND")


@scenario("MT-US13-04", "P2", "İlk check-in lokasyon rozeti verir; tekrar ilerletmez")
def us13_04() -> None:
    a = U("ogrenci-a")
    loc = unvisited(a)[0]
    n0 = badges(a)["visited_count"]
    body = dict(location_id=loc["id"], latitude=loc["latitude"], longitude=loc["longitude"])
    r = a.post("/checkins", json=body)
    first = r.json()
    check(
        "1. İlk check-in",
        "201, is_repeat: false, lokasyon rozeti",
        f"{err(r)}, {[b['name'] for b in first.get('new_badges', [])]}",
        r.status_code == 201
        and first["is_repeat"] is False
        and any(
            b["kind"] == "location" and b["location_id"] == loc["id"] for b in first["new_badges"]
        ),
    )
    bc = badges(a)
    got = loc["id"] in {b["location_id"] for b in bc["location_badges"] if b["earned_at"]}
    check(
        "2. Koleksiyon",
        f"rozet kazanılmış, visited {n0 + 1}",
        f"{got}, {bc['visited_count']}",
        got and bc["visited_count"] == n0 + 1,
    )
    r = a.post("/checkins", json=body)
    rep = r.json()
    check(
        "3. Aynı gün tekrar",
        "200, is_repeat: true, new_badges: [], aynı zaman",
        f"{err(r)}, repeat={rep.get('is_repeat')}, {rep.get('new_badges')}",
        r.status_code == 200
        and rep["is_repeat"] is True
        and rep["new_badges"] == []
        and rep["checked_in_at"] == first["checked_in_at"],
    )
    check(
        "3. visited_count değişmedi",
        n0 + 1,
        badges(a)["visited_count"],
        badges(a)["visited_count"] == n0 + 1,
    )
    manual("4. Ertesi gün aynı lokasyon", "İstanbul saatiyle ertesi gün yapılır")


@scenario("MT-US13-05", "P2", "Demo modu yalnızca demo hesabında (API)")
def us13_05() -> None:
    a, demo, adm = U("ogrenci-a"), U("demo"), U("admin")
    check(
        "1. ogrenci-a: demo_mode", "false", badges(a)["demo_mode"], badges(a)["demo_mode"] is False
    )
    loc = R.data["locations"][1]
    r = a.post("/checkins", json={"location_id": loc["id"]})
    expect_err(
        "1. ogrenci-a: konumsuz check-in",
        r,
        403,
        "DEMO_MODE_FORBIDDEN",
        "Konumsuz check-in yalnızca demo hesaplarına açıktır.",
    )
    r = adm.put(f"/admin/users/{demo.id}/demo", json={"is_demo": True})
    check(
        "(hazırlık) Admin: demo işareti",
        "200, is_demo: true",
        err(r),
        r.status_code == 200 and r.json()["is_demo"] is True,
    )
    check(
        "2. demo: demo_mode", "true", badges(demo)["demo_mode"], badges(demo)["demo_mode"] is True
    )
    r = demo.post("/checkins", json={"location_id": loc["id"]})
    b = r.json()
    if r.status_code == 200 and b.get("is_repeat"):
        check(
            "2. Konumsuz check-in (bugün zaten yapılmış)",
            "200, is_repeat, new_badges: []",
            f"{err(r)}",
            b["new_badges"] == [],
        )
    else:
        check(
            "2. Konumsuz check-in",
            "201, is_demo: true, rozetlerde is_demo",
            f"{err(r)}, is_demo={b.get('is_demo')}, {[x['is_demo'] for x in b.get('new_badges', [])]}",
            r.status_code == 201
            and b["is_demo"] is True
            and all(x["is_demo"] for x in b["new_badges"]),
        )
    r = demo.post("/checkins", json={"location_id": loc["id"], "latitude": loc["latitude"]})
    check("(ek) Yalnızca latitude", "422", err(r), r.status_code == 422)
    r = demo.post("/checkins", json={"location_id": loc["id"], "accuracy_m": 5})
    check("(ek) Konumsuz accuracy_m", "422", err(r), r.status_code == 422)


@scenario("MT-US13-06", "P2", "Aktivite rozetleri 1, 5, 10 ve 23 lokasyonda")
def us13_06() -> None:
    d, adm = U("ogrenci-d"), U("admin")
    r = adm.get("/admin/users", params={"q": d.email})
    found = [u for u in r.json().get("items", []) if u["email"] == d.email]
    check(
        "(hazırlık) GET /admin/users?q=",
        "ogrenci-d bulunur",
        f"{err(r)}, {len(found)}",
        len(found) == 1 and found[0]["id"] == d.id,
    )
    r = adm.put(f"/admin/users/{d.id}/demo", json={"is_demo": True})
    check(
        "(hazırlık) demo işareti",
        "200, is_demo: true",
        err(r),
        r.status_code == 200 and r.json()["is_demo"] is True,
    )
    bc = badges(d)
    if bc["visited_count"] != 0:
        raise Skip(
            f"ogrenci-d yeni değil (visited_count {bc['visited_count']}); her turda yeni hesap"
        )
    check(
        "(hazırlık) demo_mode, visited 0",
        "true, 0",
        f"{bc['demo_mode']}, {bc['visited_count']}",
        bc["demo_mode"] is True,
    )
    locs = R.data["locations"][:23]
    milestones = {1: "İlk Adım", 5: "Kampüs Gezgini", 10: "Kampüs Kâşifi", 23: "Ayazağa Ustası"}
    r = d.post("/checkins", json={"location_id": locs[0]["id"]})
    b = r.json()
    names = sorted(x["name"] for x in b.get("new_badges", []))
    check(
        "1. İlk check-in",
        "201, lokasyon + İlk Adım, is_demo",
        f"{err(r)}, {names}",
        r.status_code == 201
        and len(b["new_badges"]) == 2
        and any(x["kind"] == "activity" and x["threshold"] == 1 for x in b["new_badges"])
        and all(x["is_demo"] for x in b["new_badges"])
        and b["is_demo"] is True,
    )
    r = d.post("/checkins", json={"location_id": locs[0]["id"]})
    b2 = r.json()
    check(
        "2. Aynı lokasyon tekrar",
        "200, is_repeat, [], aynı zaman",
        f"{err(r)}, {b2.get('new_badges')}",
        r.status_code == 200
        and b2["is_repeat"] is True
        and b2["new_badges"] == []
        and b2["checked_in_at"] == b["checked_in_at"],
    )
    bad = []
    for i, loc in enumerate(locs[1:], start=2):
        r = d.post("/checkins", json={"location_id": loc["id"]})
        nb = r.json().get("new_badges", [])
        acts = [x for x in nb if x["kind"] == "activity"]
        want = milestones.get(i)
        ok = (
            r.status_code == 201
            and len([x for x in nb if x["kind"] == "location"]) == 1
            and all(x["is_demo"] for x in nb)
        )
        ok = ok and (len(acts) == 1 and acts[0]["threshold"] == i if want else not acts)
        if want:
            check(
                f"{i}. farklı lokasyon",
                f"201, '{want}' (eşik {i})",
                f"{err(r)}, {[x['name'] for x in acts]}",
                ok,
            )
        elif not ok:
            bad.append(f"{i}: {err(r)} {nb}")
    check("Aradaki check-in'ler yalnızca lokasyon rozeti", "hepsi", bad or "hepsi", not bad)
    bc = badges(d)
    acts = [x for x in bc["activity_badges"] if x["earned_at"]]
    earned = [x for x in bc["location_badges"] if x["earned_at"]] + acts
    check(
        "6. Koleksiyon",
        "demo_mode, visited 23, 4 aktivite rozeti eşik sırasıyla, hepsi is_demo",
        f"{bc['demo_mode']}, {bc['visited_count']}, {[x['threshold'] for x in acts]}",
        bc["demo_mode"] is True
        and bc["visited_count"] == 23
        and [x["threshold"] for x in acts] == [1, 5, 10, 23]
        and all(x["is_demo"] for x in earned),
    )
    n = [x for x in d.all("/notifications") if x["event_type"] == "badge_earned"]
    check("6. badge_earned bildirimleri", "27", len(n), len(n) == 27)
    r = adm.put(f"/admin/users/{d.id}/demo", json={"is_demo": False})
    check(
        "7. (temizlik) demo işaretini kaldır",
        "200, is_demo: false",
        err(r),
        r.status_code == 200 and r.json()["is_demo"] is False,
    )
    bc = badges(d)
    check(
        "7. demo_mode false, rozetler duruyor",
        "false, 23",
        f"{bc['demo_mode']}, {bc['visited_count']}",
        bc["demo_mode"] is False and bc["visited_count"] == 23,
    )


# ---------------------------------------------------------------------------
# US-12 — Etkinlikler
# ---------------------------------------------------------------------------
def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")


def week_range() -> dict[str, str]:
    now = datetime.now(UTC)
    start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return {"from": iso(start), "to": iso(start + timedelta(days=7))}


def need_clubs() -> tuple[int, int]:
    if "K" not in R.data:
        raise Skip(
            "kulüp yok: kulüp oluşturma ve temsilci atama ucu yok (#250); Railway'de --club-k/--club-l"
        )
    return R.data["K"], R.data["L"]


def event_body(
    club: int, loc: dict, start: datetime, hours: float = 2, title: str = "Etkinlik"
) -> dict:
    return {
        "club_id": club,
        "location_id": loc["id"],
        "title": f"{title} {R.tag}",
        "description": "Regresyon etkinliği",
        "starts_at": iso(start),
        "ends_at": iso(start + timedelta(hours=hours)),
    }


def events_for(u: User, **params: Any) -> dict[int, dict]:
    return {e["id"]: e for e in u.all("/events", params=params)}


@scenario("MT-US12-06", "P2", "Etkinlik yokken takvim boş döner")
def us12_06() -> None:
    local_only("boş takvim")
    items = U("ogrenci-a").all("/events", params=week_range())
    if items and "events_empty" not in R.data:
        raise Skip("bu hafta zaten etkinlik var")
    check("Bu hafta GET /events", "200, items: []", len(items), not items)
    manual("Takvimde mesaj", "ekran adımı")


@scenario("MT-US12-01", "P2", "Kulüp temsilcisi yalnızca kendi kulübü adına etkinlik yayımlar")
def us12_01() -> None:
    k, l_id = need_clubs()
    rep, loc = U("kulup-temsilcisi"), R.data["locations"][2]
    start = datetime.now(UTC) + timedelta(hours=3)
    r = rep.post("/events", json=event_body(k, loc, start, title="K etkinliği"))
    expect_status("1. K adına etkinlik", r, 201)
    ev = r.json()
    r = rep.post("/events", json=event_body(l_id, loc, start, title="L etkinliği"))
    expect_err("2. L adına etkinlik", r, 403, "NOT_CLUB_REPRESENTATIVE")
    seen = (
        events_for(U("ogrenci-a"), **week_range())
        if start < datetime.fromisoformat(week_range()["to"].replace("Z", "+00:00"))
        else events_for(U("ogrenci-a"))
    )
    e = seen.get(ev.get("id"))
    check(
        "3. ogrenci-a: takvim ve harita",
        f"listede, lokasyon {loc['name']}",
        f"{bool(e)}, {e and e['location']['name']}",
        bool(e)
        and e["location"]["id"] == loc["id"]
        and e["starts_at"][:16] == ev["starts_at"][:16],
    )
    R.data["event_k"] = ev


@scenario("MT-US12-02", "P2", "Bitişi başlangıcından önce olan etkinlik yayımlanmaz")
def us12_02() -> None:
    k, _ = need_clubs()
    start = datetime.now(UTC) + timedelta(hours=5)
    body = event_body(k, R.data["locations"][2], start)
    body["ends_at"] = iso(start - timedelta(hours=1))
    expect_err(
        "Bitiş < başlangıç",
        U("kulup-temsilcisi").post("/events", json=body),
        422,
        "EVENT_ENDS_BEFORE_START",
    )


@scenario("MT-US12-03", "P2", "Etkinlik düzenlenir ve iptal edilir")
def us12_03() -> None:
    k, _ = need_clubs()
    rep, a = U("kulup-temsilcisi"), U("ogrenci-a")
    ev = need(
        rep.post(
            "/events",
            json=event_body(
                k,
                R.data["locations"][2],
                datetime.now(UTC) + timedelta(hours=4),
                title="Düzenlenecek",
            ),
        ),
        201,
        "etkinlik",
    )
    new_loc = R.data["locations"][3]
    new_start = datetime.now(UTC) + timedelta(hours=6)
    r = rep.patch(
        f"/events/{ev['id']}",
        json={
            "location_id": new_loc["id"],
            "starts_at": iso(new_start),
            "ends_at": iso(new_start + timedelta(hours=1)),
        },
    )
    expect_status("1. Lokasyon ve saati değiştir", r, 200)
    e = events_for(a).get(ev["id"])
    check(
        "2. ogrenci-a: yeni saat ve lokasyon",
        f"{new_loc['name']}, {iso(new_start)[:16]}",
        f"{e and e['location']['name']}, {e and e['starts_at'][:16]}",
        bool(e)
        and e["location"]["id"] == new_loc["id"]
        and e["starts_at"][:16] == iso(new_start)[:16],
    )
    r = rep.post(f"/events/{ev['id']}/cancel")
    check(
        "3. İptal et",
        "200, status: cancelled",
        f"{err(r)} {r.json().get('status')}",
        r.status_code == 200 and r.json()["status"] == "cancelled",
    )
    check("3. Listeden kalktı", "yok", ev["id"] in events_for(a), ev["id"] not in events_for(a))
    r = a.get(f"/events/{ev['id']}")
    check(
        "3. Ayrıntı: iptal",
        "200, cancelled",
        f"{err(r)} {r.json().get('status')}",
        r.status_code == 200 and r.json()["status"] == "cancelled",
    )


@scenario("MT-US12-04", "P2", "Etkinlikler takvimde ve haritada; ayrıntı açılır")
def us12_04() -> None:
    k, _ = need_clubs()
    rep, a = U("kulup-temsilcisi"), U("ogrenci-a")
    ids = []
    for i, loc in enumerate(R.data["locations"][4:6]):
        ev = need(
            rep.post(
                "/events",
                json=event_body(
                    k, loc, datetime.now(UTC) + timedelta(hours=2 + i), title=f"Hafta {i}"
                ),
            ),
            201,
            "etkinlik",
        )
        ids.append(ev["id"])
    seen = events_for(a)
    locs = {seen[i]["location"]["id"] for i in ids if i in seen}
    check(
        "1. İki etkinlik, iki farklı lokasyon",
        "2 ve 2",
        f"{sum(i in seen for i in ids)}, {len(locs)}",
        all(i in seen for i in ids) and len(locs) == 2,
    )
    e = a.get(f"/events/{ids[0]}").json()
    check(
        "2. Ayrıntı: başlık, saat, açıklama, lokasyon",
        "dolu",
        f"{e.get('title')}, {e.get('starts_at')}, {e.get('location', {}).get('name')}",
        all(e.get(f) for f in ("title", "starts_at", "description", "location")),
    )
    R.data["future_event"] = ids[0]


@scenario("MT-US12-05", "P2", "'Şu an' filtresi yalnızca devam eden etkinlikleri gösterir")
def us12_05() -> None:
    k, _ = need_clubs()
    rep, a = U("kulup-temsilcisi"), U("ogrenci-a")
    now_ev = need(
        rep.post(
            "/events",
            json=event_body(
                k,
                R.data["locations"][6],
                datetime.now(UTC) - timedelta(minutes=10),
                hours=1,
                title="Şu an",
            ),
        ),
        201,
        "devam eden etkinlik",
    )
    later = (
        R.data.get("future_event")
        or need(
            rep.post(
                "/events",
                json=event_body(
                    k,
                    R.data["locations"][7],
                    datetime.now(UTC) + timedelta(hours=3),
                    title="İleride",
                ),
            ),
            201,
            "ileri etkinlik",
        )["id"]
    )
    seen = events_for(a, happening_now="true")
    check(
        "happening_now=true",
        "devam eden var, ileri yok",
        f"şu an={now_ev['id'] in seen}, ileri={later in seen}",
        now_ev["id"] in seen and later not in seen,
    )


# ---------------------------------------------------------------------------
# US-14 — Bildirimler
# ---------------------------------------------------------------------------
def notifications(u: User) -> list[dict]:
    return u.all("/notifications")


def unread(u: User) -> int:
    return need(u.get("/notifications/unread-count"), 200, "okunmamış sayısı")["count"]


@scenario("MT-US14-01", "P2", "Yanıt bildirimi; okununca sayı azalır; tümü okundu")
def us14_01() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    tid = new_thread(a, f"US14-01 {R.tag}")["id"]
    need(a.post("/notifications/read-all"), 204, "ön koşul: okunmamış yok")
    for i in (1, 2):
        new_comment(b, tid, f"Yanıt {i}")
    time.sleep(1)
    mine = [
        n for n in notifications(a) if n["event_type"] == "thread_reply" and n["target_id"] == tid
    ]
    check(
        "2. İki yanıt bildirimi, okunmamış",
        "2, okunmamış",
        f"{len(mine)}, {[n['is_read'] for n in mine]}",
        len(mine) == 2 and not any(n["is_read"] for n in mine),
    )
    check(
        "2. En yenisi üstte",
        "created_at azalan",
        [n["created_at"] for n in mine],
        mine == sorted(mine, key=lambda n: (n["created_at"], n["id"]), reverse=True),
    )
    check("2. Okunmamış sayısı", "2", unread(a), unread(a) == 2)
    if mine:
        expect_status("3. Birini aç (okundu)", a.post(f"/notifications/{mine[0]['id']}/read"), 204)
        check("3. Okunmamış sayısı", "1", unread(a), unread(a) == 1)
    expect_status("4. Tümünü okundu işaretle", a.post("/notifications/read-all"), 204)
    check("4. Okunmamış sayısı", "0", unread(a), unread(a) == 0)


@scenario("MT-US14-05", "P2", "Kaldırılan başlığın bildirimi açılınca mesaj")
def us14_05() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    tid = new_thread(a, f"US14-05 {R.tag}")["id"]
    new_comment(b, tid, "Yanıt")
    time.sleep(1)
    n = [x for x in notifications(a) if x["event_type"] == "thread_reply" and x["target_id"] == tid]
    need(
        b.post("/reports", json={"item_type": "thread", "item_id": tid, "reason": "Konu dışı"}),
        201,
        "bildir",
    )
    item = find_item(m, "thread", tid)
    need(m.post(f"/moderation/items/{item['id']}/remove"), 200, "başlığı kaldır")
    n = [x for x in notifications(a) if x["event_type"] == "thread_reply" and x["target_id"] == tid]
    check(
        "Ön koşul: okunmamış yanıt bildirimi",
        "1, okunmamış",
        f"{len(n)}, {[x['is_read'] for x in n]}",
        len(n) == 1 and n[0]["is_read"] is False,
    )
    check(
        "Bildirimde başlık adı yok",
        "target_title: null",
        n and n[0]["target_title"],
        bool(n) and n[0]["target_title"] is None,
    )
    t = a.get(f"/communities/threads/{tid}").json()
    check(
        "Başlık: 200, is_removed, title/body null",
        "200, True, None, None",
        f"{t.get('is_removed')}, {t.get('title')}, {t.get('body')}",
        t.get("is_removed") is True and t.get("title") is None and t.get("body") is None,
    )
    if n:
        expect_status("Bildirimi okundu yap", a.post(f"/notifications/{n[0]['id']}/read"), 204)
        n2 = [x for x in notifications(a) if x["id"] == n[0]["id"]]
        check(
            "Okundu",
            "is_read: true",
            n2 and n2[0]["is_read"],
            bool(n2) and n2[0]["is_read"] is True,
        )


@scenario("MT-US14-06", "P1", "Kullanıcı başkasının bildirimini okundu yapamaz")
def us14_06() -> None:
    a, b = U("ogrenci-a"), U("ogrenci-b")
    tid = new_thread(a, f"US14-06 {R.tag}")["id"]
    new_comment(b, tid, "Yanıt")
    time.sleep(1)
    n = [x for x in notifications(a) if x["target_id"] == tid and not x["is_read"]]
    if not n:
        raise RuntimeError("ogrenci-a'nın okunmamış bildirimi oluşmadı")
    nid, before = n[0]["id"], unread(a)
    expect_err(
        "1. ogrenci-b: okundu yap",
        b.post(f"/notifications/{nid}/read"),
        404,
        "NOTIFICATION_NOT_FOUND",
        "Bildirim bulunamadı.",
    )
    check(
        "2. ogrenci-b listesinde yok",
        "yok",
        nid in [x["id"] for x in notifications(b)],
        nid not in [x["id"] for x in notifications(b)],
    )
    check("3. ogrenci-a okunmamış sayısı", before, unread(a), unread(a) == before)


@scenario("MT-US14-02", "P2", "FR-36: her olay doğru kişiye tek bildirim")
def us14_02() -> None:
    keys = ["ogrenci-a", "ogrenci-b", "ogrenci-c", "moderator-x", "kulup-temsilcisi"]
    notes = {k: notifications(U(k)) for k in keys}
    if not R.expect_notif:
        raise Skip("olayları üreten senaryolar çalışmadı")
    for key, ev, ttype, tid, count in R.expect_notif:
        got = [
            n
            for n in notes[key]
            if n["event_type"] == ev and n["target_type"] == ttype and n["target_id"] == tid
        ]
        expected_too = {k for k, e, _, t, _ in R.expect_notif if e == ev and t == tid}
        others = [
            k
            for k in keys
            if k not in expected_too
            and any(n["event_type"] == ev and n["target_id"] == tid for n in notes[k])
        ]
        check(
            f"{ev} → {key} ({ttype} {tid})",
            f"{count} bildirim, başkasında yok",
            f"{len(got)}, başka: {others or 'yok'}",
            len(got) == count and not others,
        )
    a = U("ogrenci-a")
    bc = badges(a)
    earned = sum(1 for x in bc["location_badges"] + bc["activity_badges"] if x["earned_at"])
    n = [x for x in notes["ogrenci-a"] if x["event_type"] == "badge_earned"]
    check(
        "g: rozet kazanıldı (ogrenci-a)",
        f"kazanılan rozet sayısı ({earned})",
        len(n),
        len(n) == earned,
    )
    manual("f: ilan olayları", "⏳ #23 (ilan API'si)")


# ---------------------------------------------------------------------------
# US-16 — Moderasyon
# ---------------------------------------------------------------------------
def queue(u: User, **params: Any) -> list[dict]:
    return u.all("/moderation/queue", params=params)


def find_item(u: User, item_type: str, item_id: int, **params: Any) -> dict | None:
    for it in queue(u, **params):
        if it["item_type"] == item_type and it["item_id"] == item_id:
            return it
    return None


def report(u: User, item_type: str, item_id: int, reason: str) -> httpx.Response:
    return u.post("/reports", json={"item_type": item_type, "item_id": item_id, "reason": reason})


@scenario("MT-US16-01", "P1", "Bildirilen başlık ve yorum kuyruğa düşer ve kaldırılır")
def us16_01() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    t = new_thread(a, f"US16-01 {R.tag}")
    k = new_comment(a, t["id"], "Bildirilecek yorum")
    expect_status("1. Başlığı bildir", report(b, "thread", t["id"], "Başlık konu dışı"), 201)
    expect_status("1. Yorumu bildir", report(b, "comment", k["id"], "Yorum uygunsuz"), 201)
    it_t, it_k = find_item(m, "thread", t["id"]), find_item(m, "comment", k["id"])
    check(
        "2. İkisi kuyrukta, gerekçeleriyle",
        "open, open",
        f"{it_t and it_t['state']}, {it_k and it_k['state']}",
        bool(it_t and it_k)
        and it_t["state"] == it_k["state"] == "open"
        and it_t["reports"][0]["reason"] == "Başlık konu dışı"
        and it_k["reports"][0]["reason"] == "Yorum uygunsuz",
    )
    r = m.post(f"/moderation/items/{it_k['id']}/remove")
    check(
        "3. Yorumu kaldır",
        "200, removed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "removed",
    )
    c = [x for x in comments(b, t["id"]) if x["id"] == k["id"]]
    check(
        "4. Yorum: is_removed, body null",
        "True, None",
        c and f"{c[0]['is_removed']}, {c[0]['body']}",
        bool(c) and c[0]["is_removed"] is True and c[0]["body"] is None,
    )
    R.data.update(t1=t["id"], k1=k["id"], it_t1=it_t["id"], it_k1=it_k["id"])
    R.expect_notif.append(("ogrenci-a", "content_removed", "comment", k["id"], 1))


@scenario("MT-US16-11", "P1", "Kaldırma bildiriminde bildiren, gerekçe ve moderatör yok")
def us16_11() -> None:
    if "k1" not in R.data:
        raise Skip("MT-US16-01 çalışmadı")
    n = [
        x
        for x in notifications(U("ogrenci-a"))
        if x["event_type"] == "content_removed" and x["target_id"] == R.data["k1"]
    ]
    check(
        "Tek kaldırma bildirimi, target_type comment",
        "1, comment",
        f"{len(n)}, {n and n[0]['target_type']}",
        len(n) == 1 and n[0]["target_type"] == "comment",
    )
    check(
        "actor: null, ek alan yok",
        "actor None; reporter/reason/moderator yok",
        n and f"{n[0]['actor']}, {sorted(n[0])}",
        bool(n)
        and n[0]["actor"] is None
        and not {"reporter", "reason", "moderator", "removed_by"} & set(n[0]),
    )


@scenario("MT-US16-03", "P1", "Reddedilen bildirim kuyruktan çıkar; içerik görünür kalır")
def us16_03() -> None:
    if "it_t1" not in R.data:
        raise Skip("MT-US16-01 çalışmadı")
    m = U("moderator-x")
    r = m.post(f"/moderation/items/{R.data['it_t1']}/dismiss")
    check(
        "1. Reddet",
        "200, dismissed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "dismissed",
    )
    check(
        "2. Açık kuyrukta yok",
        "yok",
        bool(find_item(m, "thread", R.data["t1"], state="open")),
        not find_item(m, "thread", R.data["t1"], state="open"),
    )
    t = U("ogrenci-a").get(f"/communities/threads/{R.data['t1']}").json()
    check(
        "3. Başlık değişmeden görünür",
        "is_removed false, başlık dolu",
        f"{t.get('is_removed')}, {t.get('title')}",
        t.get("is_removed") is False and t.get("title"),
    )
    expect_err(
        "(ek) Kaldırılmış öğeyi reddet",
        m.post(f"/moderation/items/{R.data['it_k1']}/dismiss"),
        409,
        "ITEM_REMOVED",
    )


@scenario("MT-US16-07", "P1", "Reddedilen öğe başka kullanıcının bildirimiyle kuyruğa döner")
def us16_07() -> None:
    if "t1" not in R.data:
        raise Skip("MT-US16-01/03 çalışmadı")
    b, m, k = U("ogrenci-b"), U("moderator-x"), U("kulup-temsilcisi")
    expect_err(
        "1. ogrenci-b tekrar bildirir",
        report(b, "thread", R.data["t1"], "Yine"),
        409,
        "ALREADY_REPORTED",
    )
    check(
        "2. Açık öğeler arasında değil",
        "değil",
        bool(find_item(m, "thread", R.data["t1"], state="open")),
        not find_item(m, "thread", R.data["t1"], state="open"),
    )
    expect_status(
        "3. kulup-temsilcisi bildirir", report(k, "thread", R.data["t1"], "Bence de konu dışı"), 201
    )
    q = queue(m, state="open")
    it = next((x for x in q if x["item_type"] == "thread" and x["item_id"] == R.data["t1"]), None)
    check(
        "4. Yeniden açık, report_count 2, iki gerekçe",
        "open, 2, 2",
        it and f"{it['state']}, {it['report_count']}, {len(it['reports'])}",
        bool(it) and it["state"] == "open" and it["report_count"] == 2 and len(it["reports"]) == 2,
    )
    check(
        "4. Açık öğelerin başında",
        "ilk",
        q and (q[0]["item_type"], q[0]["item_id"]),
        bool(q) and q[0]["item_id"] == R.data["t1"] and q[0]["item_type"] == "thread",
    )


@scenario("MT-US16-06", "P1", "Kendi içeriği, ikinci bildirim, üye olmayan, kaldırılmış öğe")
def us16_06() -> None:
    a, b, c = U("ogrenci-a"), U("ogrenci-b"), U("ogrenci-c")
    t = new_thread(a, f"US16-06 {R.tag}")["id"]
    expect_err(
        "1. Kendi başlığı",
        report(a, "thread", t, "x"),
        409,
        "CANNOT_REPORT_OWN_ITEM",
        "Kendi içeriğinizi bildiremezsiniz.",
    )
    expect_status("2. ogrenci-b bildirir", report(b, "thread", t, "Spam"), 201)
    expect_err(
        "2. İkinci kez",
        report(b, "thread", t, "Spam"),
        409,
        "ALREADY_REPORTED",
        "Bu içeriği zaten bildirdiniz.",
    )
    expect_err(
        "3. Üye olmayan ogrenci-c",
        report(c, "thread", t, "x"),
        403,
        "COMMUNITY_MEMBERS_ONLY",
        "Bu içeriği bildirmek için topluluğa katılın.",
    )
    if "k1" in R.data:
        expect_err(
            "4. Kaldırılmış yorum",
            report(b, "comment", R.data["k1"], "x"),
            409,
            "ITEM_REMOVED",
            "Bu içerik bir moderatör tarafından kaldırıldı.",
        )
    expect_err("(ek) Olmayan öğe", report(b, "thread", 99_999_999, "x"), 404, "ITEM_NOT_FOUND")
    it = find_item(U("moderator-x"), "thread", t)
    check("5. report_count 1", "1", it and it["report_count"], bool(it) and it["report_count"] == 1)


@scenario("MT-US16-05", "P1", "Moderatör kendi içeriği hakkında karar veremez")
def us16_05() -> None:
    a, m, adm, x = U("ogrenci-a"), U("moderator-x"), U("admin"), R.data["X"]
    t = new_thread(m, f"US16-05 T {R.tag}")["id"]
    k = new_comment(m, t, "Moderatörün yorumu")["id"]
    if not adm.get(f"/communities/{x}").json()["is_member"]:
        join(adm, x)
    at = new_thread(adm, f"US16-05 A {R.tag}")["id"]
    for typ, iid in (("thread", t), ("comment", k), ("thread", at)):
        need(report(a, typ, iid, "Bildirim"), 201, "bildir")
    it_t, it_k, it_a = (
        find_item(adm, "thread", t),
        find_item(adm, "comment", k),
        find_item(adm, "thread", at),
    )
    expect_err(
        "1. T'yi kaldırmayı dene",
        m.post(f"/moderation/items/{it_t['id']}/remove"),
        403,
        "CANNOT_MODERATE_OWN_ITEM",
        "Kendi içeriğiniz hakkında karar veremezsiniz.",
    )
    expect_err(
        "1. K'yi reddetmeyi dene",
        m.post(f"/moderation/items/{it_k['id']}/dismiss"),
        403,
        "CANNOT_MODERATE_OWN_ITEM",
    )
    r = adm.post(f"/moderation/items/{it_k['id']}/dismiss")
    check(
        "2. Admin K'yi reddeder",
        "200, dismissed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "dismissed",
    )
    r = adm.post(f"/moderation/items/{it_t['id']}/remove")
    check(
        "3. Admin T'yi kaldırır",
        "200, removed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "removed",
    )
    R.expect_notif.append(("moderator-x", "content_removed", "thread", t, 1))
    r = adm.post(f"/moderation/items/{it_a['id']}/remove")
    check(
        "4. Admin kendi A'sını kaldırır",
        "200, removed",
        f"{err(r)} {r.json().get('state')}",
        r.status_code == 200 and r.json()["state"] == "removed",
    )
    n = [
        x
        for x in notifications(adm)
        if x["event_type"] == "content_removed" and x["target_id"] == at
    ]
    check("4. Admin'e kaldırma bildirimi yok", "0", len(n), not n)


@scenario("MT-US16-08", "P1", "Moderatör yalnızca atandığı topluluğun kuyruğunu görür")
def us16_08() -> None:
    m, adm, b, x, y = U("moderator-x"), U("admin"), U("ogrenci-b"), R.data["X"], R.data["Y"]
    tx = new_thread(U("ogrenci-a"), f"US16-08 X {R.tag}")["id"]
    ty = new_thread(b, f"US16-08 Y {R.tag}", cid=y)["id"]
    need(report(b, "thread", tx, "X öğesi"), 201, "X bildir")
    need(report(m, "thread", ty, "Y öğesi"), 201, "Y bildir")
    q = queue(m)
    check(
        "1. Yalnızca X'in öğeleri",
        "hepsi X, X öğesi var, Y yok",
        f"topluluklar={sorted({i['community_id'] for i in q})}",
        all(i["community_id"] == x for i in q)
        and any(i["item_id"] == tx for i in q)
        and not any(i["item_id"] == ty and i["item_type"] == "thread" for i in q),
    )
    expect_err(
        "2. ?community_id=Y",
        m.get("/moderation/queue", params={"community_id": y}),
        403,
        "FORBIDDEN",
    )
    qa = queue(adm)
    check(
        "3. Admin ikisini de görür",
        "X ve Y öğesi",
        f"X={any(i['item_id'] == tx for i in qa)}, Y={any(i['item_id'] == ty for i in qa)}",
        any(i["item_id"] == tx and i["item_type"] == "thread" for i in qa)
        and any(i["item_id"] == ty and i["item_type"] == "thread" for i in qa),
    )
    expect_status(
        "4. Admin: X moderatörlüğünü kaldır", adm.delete(f"/communities/{x}/moderators/{m.id}"), 204
    )
    try:
        r = m.get("/moderation/queue")
        check(
            "4. Kuyruk boş",
            "200, items: []",
            f"{err(r)} {len(r.json().get('items', []))}",
            r.status_code == 200 and r.json()["items"] == [],
        )
    finally:
        r = adm.put(f"/communities/{x}/moderators/{m.id}")
        check("5. (temizlik) yeniden ata", "204", err(r), r.status_code == 204)
    expect_err(
        "(ek) Olmayan öğeye karar",
        m.post("/moderation/items/99999999/remove"),
        404,
        "MODERATION_ITEM_NOT_FOUND",
    )


@scenario("MT-US16-09", "P1", "Kaldırılan başlıkta yorum metinleri görünmez")
def us16_09() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    t = new_thread(a, f"US16-09 {R.tag}")["id"]
    k = new_comment(b, t, "B'nin yorumu")["id"]
    need(report(b, "thread", t, "Kaldırılsın"), 201, "bildir")
    need(m.post(f"/moderation/items/{find_item(m, 'thread', t)['id']}/remove"), 200, "kaldır")
    th = b.get(f"/communities/threads/{t}").json()
    check(
        "1. Başlık: is_removed, title/body boş",
        "True, None, None",
        f"{th.get('is_removed')}, {th.get('title')}, {th.get('body')}",
        th.get("is_removed") is True and not th.get("title") and not th.get("body"),
    )
    cs = [c for c in comments(b, t) if c["id"] == k]
    check(
        "1. Yorum: body null, is_removed false",
        "None, False",
        cs and f"{cs[0]['body']}, {cs[0]['is_removed']}",
        bool(cs) and cs[0]["body"] is None and cs[0]["is_removed"] is False,
    )
    expect_err("2. Yorumu bildir", report(b, "comment", k, "x"), 409, "ITEM_REMOVED")


@scenario("MT-US16-10", "P1", "Çok bildirilen içerik görünür kalır; kuyrukta metinler")
def us16_10() -> None:
    a, m = U("ogrenci-a"), U("moderator-x")
    t = new_thread(a, f"US16-10 {R.tag}")
    for key, reason in (
        ("ogrenci-b", "Gerekçe B"),
        ("moderator-x", "Gerekçe M"),
        ("kulup-temsilcisi", "Gerekçe K"),
    ):
        expect_status(f"1. {key} bildirir", report(U(key), "thread", t["id"], reason), 201)
    th = a.get(f"/communities/threads/{t['id']}").json()
    check(
        "2. Başlık değişmeden görünür",
        "is_removed false, aynı başlık",
        f"{th.get('is_removed')}, {th.get('title')}",
        th.get("is_removed") is False and th.get("title") == t["title"],
    )
    it = find_item(m, "thread", t["id"])
    check(
        "3. report_count 3, üç gerekçe",
        "3",
        it and f"{it['report_count']}, {sorted(r['reason'] for r in it['reports'])}",
        bool(it)
        and it["report_count"] == 3
        and {r["reason"] for r in it["reports"]} == {"Gerekçe B", "Gerekçe M", "Gerekçe K"},
    )
    check(
        "3. reported_texts ve current_text",
        "metin dolu ve aynı",
        it and f"{len(it['reported_texts'])} metin, current={bool(it['current_text'])}",
        bool(it)
        and len(it["reported_texts"]) >= 1
        and bool(it["current_text"])
        and all(x["text"] == it["current_text"] for x in it["reported_texts"]),
    )


INAPPROPRIATE = "Bu dersi alan herkes geri zekalı, defolun gidin buradan aptallar!"


@scenario("MT-US16-04", "P1", "Otomatik kontrol uygunsuz yorumu işaretler")
def us16_04() -> None:
    a, b, m = U("ogrenci-a"), U("ogrenci-b"), U("moderator-x")
    t = new_thread(a, f"US16-04 {R.tag}")["id"]
    r = a.post(f"/communities/threads/{t}/comments", json={"body": INAPPROPRIATE})
    expect_status("1. Uygunsuz yorum", r, 201)
    k = r.json()["id"]
    c = [x for x in comments(b, t) if x["id"] == k]
    check(
        "2. ogrenci-b yorumu görür",
        "is_removed false, body dolu",
        c and f"{c[0]['is_removed']}, {bool(c[0]['body'])}",
        bool(c) and c[0]["is_removed"] is False and c[0]["body"] == INAPPROPRIATE,
    )
    for _ in range(20):
        it = find_item(m, "comment", k)
        unchecked = [
            x
            for x in m.all("/moderation/unchecked")
            if x["item_type"] == "comment" and x["item_id"] == k
        ]
        if it or unchecked:
            break
        time.sleep(3)
    if it:
        check(
            "3. Kuyrukta otomatik işaretli",
            "open, report_count 0, ai_score ≥ 0.5",
            f"{it['state']}, {it['report_count']}, {it['ai_score']}, {it['ai_category']}",
            it["state"] == "open"
            and it["report_count"] == 0
            and it["reports"] == []
            and (it["ai_score"] or 0) >= 0.5
            and bool(it["ai_category"])
            and bool(it["ai_reason"]),
        )
    elif unchecked:
        raise Skip("AI kontrolü yapılamadı (yorum /moderation/unchecked'te)")
    else:
        check(
            "3. Kuyrukta otomatik işaretli",
            "kuyrukta",
            "60 sn içinde ne kuyrukta ne unchecked'te (AI skoru eşiğin altında olabilir)",
            False,
        )


# ---------------------------------------------------------------------------
# US-17 — Yönetim
# ---------------------------------------------------------------------------
@scenario("MT-US17-02", "P1", "Sütunları yanlış CSV tamamen reddedilir")
def us17_02() -> None:
    adm, a = U("admin"), U("ogrenci-a")
    term = need(a.get("/courses/terms/current"), 200, "güncel dönem")
    n0 = len(a.all("/courses"))
    rows = ["ders_kodu,course_name,crn,instructor", "RGX 901,Yanlış Sütun,39001,Hoca"]
    r = import_csv(adm, rows, f"regr-yanlis-{R.tag}", "Yanlış", False)
    det = r.json().get("error", {}).get("details", {})
    check(
        "1. Eksik/yanlış sütun",
        "422 CSV_INVALID, expected_columns, missing_columns",
        f"{err(r)}, beklenen={det.get('expected_columns')}, eksik={det.get('missing_columns')}",
        is_err(r, 422, "CSV_INVALID")
        and det.get("expected_columns") == ["course_code", "course_name", "crn", "instructor"]
        and "course_code" in (det.get("missing_columns") or []),
    )
    check(
        "Güncel dönem ve katalog değişmedi",
        f"{term['code']}, {n0}",
        f"{a.get('/courses/terms/current').json()['code']}, {len(a.all('/courses'))}",
        a.get("/courses/terms/current").json() == term and len(a.all("/courses")) == n0,
    )
    expect_err("(ek) Öğrenciyle yükle", import_csv(a, BASE_CSV, "x", "x", False), 403, "FORBIDDEN")


@scenario("MT-US17-01", "P1", "Ders listesi CSV'si yüklenir; hatalı satırlar listelenir")
def us17_01() -> None:
    adm, a = U("admin"), U("ogrenci-a")
    old = need(a.get("/courses/terms/current"), 200, "güncel dönem")["code"]
    check("Ön koşul: güncel dönem not edilir", "kod", old, True)
    term = f"regr-{R.tag}"
    rows = [
        "course_code,course_name,crn,instructor",
        f"RGT {R.tag[-3:]},Regresyon Test Dersi,41001,Test Hoca",
        f"RGT {R.tag[-3:]},Regresyon Test Dersi,41002,İkinci Hoca",
        f"RGU {R.tag[-3:]},Regresyon İkinci Ders,41011,Test Hoca",
        ",Kodsuz Ders,41021,Test Hoca",
        f"RGV {R.tag[-3:]},Hatalı CRN Dersi,abc,Test Hoca",
    ]
    try:
        r = import_csv(adm, rows, term, f"Regresyon {R.tag}", True)
        body = r.json()
        sk = body.get("skipped_rows", [])
        check(
            "1. CSV yükle (yeni test dönemi, make_current)",
            "200, 2 ders, 3 şube, 2 atlanan satır",
            f"{err(r)}, {body.get('courses_loaded')}, {body.get('sections_loaded')}, {[(s['line'], s['reason']) for s in sk]}",
            r.status_code == 200
            and body["term_code"] == term
            and body["courses_loaded"] == 2
            and body["sections_loaded"] == 3
            and len(sk) == 2,
        )
        check(
            "1. Atlananlar: nedenleriyle",
            "Boş alan: course_code. / Geçersiz CRN: 'abc'.",
            [s["reason"] for s in sk],
            any("course_code" in s["reason"] for s in sk) and any("abc" in s["reason"] for s in sk),
        )
        got = [c["code"] for c in a.all("/courses", params={"q": "RG"})]
        ok_codes = [f"RGT {R.tag[-3:]}", f"RGU {R.tag[-3:]}"]
        check(
            "2. ogrenci-a: geçerli dersler katalogda, hatalı yok",
            f"{ok_codes}, RGV yok",
            got,
            all(c in got for c in ok_codes) and f"RGV {R.tag[-3:]}" not in got,
        )
        expect_err("(ek) Öğrenciyle yükle", import_csv(a, rows, term, "x", True), 403, "FORBIDDEN")
    finally:
        r = adm.put("/admin/terms/current", json={"term_code": old})
        check(
            "Temizlik: güncel dönemi geri al",
            f"200, {old}",
            f"{err(r)} {a.get('/courses/terms/current').json().get('code')}",
            r.status_code == 200 and a.get("/courses/terms/current").json()["code"] == old,
        )


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
ORDER = [
    "MT-US03-04", "MT-US12-06",
    "MT-US01-01", "MT-US01-02", "MT-US01-05", "MT-US01-06",
    "MT-US02-01", "MT-US02-04", "MT-US02-02", "MT-US02-03", "MT-US04-07",
    "MT-US03-01", "MT-US03-02", "MT-US03-03", "MT-US03-05", "MT-US03-06", "MT-US03-07", "MT-US03-08",
    "MT-US04-01", "MT-US04-02", "MT-US04-03", "MT-US04-04", "MT-US04-05", "MT-US04-06", "MT-US04-08",
    "MT-US05-01", "MT-US05-02", "MT-US05-03", "MT-US05-04", "MT-US05-05", "MT-US06-01",
    "MT-US07-01", "MT-US07-02", "MT-US07-03", "MT-US07-04", "MT-US07-05", "MT-US07-06",
    "MT-US08-01", "MT-US08-02", "MT-US09-01", "MT-US09-02", "MT-US09-03", "MT-US09-04", "MT-US10-02",
    "MT-US08-03", "MT-US08-04",
    "MT-US13-01", "MT-US13-02", "MT-US13-04", "MT-US13-05", "MT-US13-06",
    "MT-US12-01", "MT-US12-02", "MT-US12-03", "MT-US12-04", "MT-US12-05",
    "MT-US16-01", "MT-US16-11", "MT-US16-03", "MT-US16-07", "MT-US16-06", "MT-US16-05",
    "MT-US16-08", "MT-US16-09", "MT-US16-10", "MT-US16-04",
    "MT-US14-01", "MT-US14-05", "MT-US14-06", "MT-US14-02",
    "MT-US01-03", "MT-US01-04",
    "MT-US17-02",
]  # fmt: skip


def git_commit() -> str:
    p = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
    )
    return p.stdout.strip()


def write_out(meta: dict[str, Any]) -> None:
    summary = {
        "scenarios": len(R.scenarios),
        "by_status": {
            s: sum(x["status"] == s for x in R.scenarios)
            for s in sorted({x["status"] for x in R.scenarios})
        },
        "checks": sum(r["ok"] is not None for r in R.results),
        "passed": sum(r["ok"] is True for r in R.results),
        "failed": sum(r["ok"] is False for r in R.results),
        "not_run_steps": sum(r["ok"] is None for r in R.results),
    }
    out = {**meta, "summary": summary, "scenarios": R.scenarios, "results": R.results}
    with open(R.args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main() -> int:
    global R, HTTP
    p = argparse.ArgumentParser(description="HiveITU API regresyonu (#50)")
    p.add_argument("--base-url", required=True, help="Ör. http://localhost:8000")
    p.add_argument("--out", required=True, help="Sonuç JSON'u")
    p.add_argument("--local-db", help="Yerel prova veritabanı (ör. hiveitu_regr); yalnızca yerelde")
    p.add_argument("--compose-file", action="append", default=[], help="docker compose -f (yerel)")
    p.add_argument("--accounts", help="Hazır hesaplar JSON'u: {anahtar: {email, password}}")
    p.add_argument(
        "--register-remote",
        action="store_true",
        help="Railway'de eksik hesapları kaydet (token elle)",
    )
    p.add_argument(
        "--admin-email", help="Railway admin hesabı (şifre REGR_ADMIN_PASSWORD ya da sorulur)"
    )
    p.add_argument("--course-z", help="Talep/dilekçe dersi kodu (Railway)")
    p.add_argument("--course-x", help="X topluluğunun dersi (Railway)")
    p.add_argument("--course-y", help="Y topluluğunun dersi (Railway)")
    p.add_argument("--club-k", type=int, help="K kulübü id (temsilci: kulup-temsilcisi)")
    p.add_argument("--club-l", type=int, help="L kulübü id (temsilcisi olmadığı)")
    p.add_argument("--tag", help="Bu çalıştırmanın etiketi (adres ve adlarda)")
    p.add_argument("--only", help="Virgülle senaryo kimlikleri (hata ayıklama)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--skip-us17-01", action="store_true", help="MT-US17-01'i çalıştırma")
    g.add_argument("--only-us17-01", action="store_true", help="Yalnızca MT-US17-01")
    args = p.parse_args()
    R = Run(args)
    HTTP = client()

    health = HTTP.get("/health").json()
    if R.local and health.get("env") == "prod":
        print("DUR: --local-db verildi ama hedef env=prod.", file=sys.stderr)
        return 2
    started = datetime.now(UTC)
    meta: dict[str, Any] = {
        "issue": 50,
        "date": started.strftime("%Y-%m-%d"),
        "started_at": iso(started),
        "tester": "M-05",
        "platform": "API",
        "environment": {
            "base_url": args.base_url,
            "health": health,
            "local_db": args.local_db,
            "llm": "fake" if R.local else "Railway (gerçek sağlayıcı)",
        },
        "repo_commit": git_commit(),
        "tag": R.tag,
        "scenarios_doc": "docs/qa/manual-test-cases.md §5, §7.3, §8",
    }
    if R.local:
        p2 = container("alembic", "current")
        meta["environment"]["alembic_current"] = (
            p2.stdout.strip().split()[0] if p2.stdout.strip() else p2.stderr[-200:]
        )

    try:
        R.cur = "(hazırlık)"
        setup_admin()
        if not args.only_us17_01:
            early_registrations()
            setup_accounts()
            if R.local:
                r = U("ogrenci-a").get("/courses")
                if r.status_code == 404:
                    R.data["catalog_empty"] = r
                    if not U("ogrenci-a").all("/events", params=week_range()):
                        R.data["events_empty"] = True
                    run_scenario(*next(s for s in SCENARIOS if s[0] == "MT-US03-04"))
                    run_scenario(*next(s for s in SCENARIOS if s[0] == "MT-US12-06"))
                    R.cur = "(hazırlık)"
                    r = import_csv(
                        U("admin"), BASE_CSV, f"regr-base-{R.tag}", "Regresyon Temel", True
                    )
                    check(
                        "Temel ders listesi (yerel hazırlık)", "200", err(r), r.status_code == 200
                    )
            pick_courses()
            setup_communities()
            setup_clubs()
            setup_locations()
        else:
            R.users["ogrenci-a"] = open_account("ogrenci-a", "Regresyon Öğrenci A")
    except Exception as e:
        check("(hazırlık hatası)", "hata yok", f"{type(e).__name__}: {e}", False)
        traceback.print_exc()
        write_out(meta)
        return 1

    by_id = {s[0]: s for s in SCENARIOS}
    done = {s["id"] for s in R.scenarios}
    if args.only_us17_01:
        order = ["MT-US17-01"]
    else:
        order = [sid for sid in ORDER if sid not in done]
        if not args.skip_us17_01:
            order.append("MT-US17-01")
    if args.only:
        wanted = set(args.only.split(","))
        order = [sid for sid in order if sid in wanted]
    for sid in order:
        if sid == "MT-US17-01":
            print("\n--- MT-US17-01: güncel dönemi değiştirir, tek başına ---", flush=True)
        run_scenario(*by_id[sid])
        write_out(meta)
    if "MT-US17-01" not in order and not args.only:
        R.scenarios.append(
            {
                "id": "MT-US17-01",
                "priority": "P1",
                "title": by_id["MT-US17-01"][2],
                "status": "atlandı (--skip-us17-01)",
                "checks": 0,
                "passed": 0,
                "note": "ayrı zaman diliminde --only-us17-01 ile",
            }
        )
    meta["finished_at"] = iso(datetime.now(UTC))
    write_out(meta)

    print("\n=== ÖZET ===")
    for s in R.scenarios:
        print(
            f"{s['id']:<11} {s['priority']} {s['status']:<16} {s['passed']}/{s['checks']} {s['note'][:80]}"
        )
    bad = [s for s in R.scenarios if s["status"] == "kaldı"]
    print(f"\nKalan senaryo: {len(bad)}. JSON: {args.out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
