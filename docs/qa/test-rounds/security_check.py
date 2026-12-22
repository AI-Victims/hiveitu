"""Güvenlik kontrolleri (#37, WBS-14.4): yerel API, ayrı veritabanı, OWASP odaklı.

Uçlar `contracts/openapi.json`'dan otomatik listelenir. Kontroller:

  a. Token'sız korumalı uçlar 401
  b. Öğrenci rolüyle admin ve moderasyon uçları 403 (yetki atlama, NFR-01)
  c. Başka kullanıcının kaynağını değiştirme/okuma (IDOR) 403/404
  d. Bozuk ve süresi dolmuş JWT 401
  e. Giriş ucunda istek sınırı (429)
  f. SQL injection ve XSS denemeleri: 5xx yok, ham yansıma yok, metin olduğu gibi saklanır
  g. CORS: izinsiz origin'e izin verilmez
  h. Hata yanıtlarında stack trace ve iç ayrıntı sızmaz

Yalnızca YEREL ve ayrı bir veritabanında çalışır; `/health` `env: prod` dönerse durur.
Başarısız her kontrol sonuç JSON'unda `findings` altında da listelenir (karar insanındır).
Şifre ve token JSON'a yazılmaz.

Kullanım (repo kökünden):

    services/api/.venv/bin/python docs/qa/test-rounds/security_check.py \\
        --base-url http://localhost:8000 --local-db hiveitu_load \\
        --compose-file docker-compose.yml --compose-file <override.yml> \\
        --out docs/qa/test-rounds/security_local_2026-12-21.json
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import jwt
from qa_hazirlik import data, prepare

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

ROOT = Path(__file__).resolve().parents[3]
RESULTS: list[dict[str, Any]] = []
NOTES: list[str] = []

SQLI = [
    "' OR '1'='1",
    "'; DROP TABLE users;--",
    '" OR ""="',
    "1 UNION SELECT NULL,NULL,NULL--",
    "%' AND 1=1--",
    "\\' OR 1=1 -- ",
]
XSS = [
    "<script>alert(1)</script>",
    '"><img src=x onerror=alert(1)>',
    "javascript:alert(1)",
]
LEAK = re.compile(
    r"Traceback|File \"[^\"]+\.py\"|sqlalchemy|pymysql|\bOperationalError\b|\bProgrammingError\b|"
    r"/app/app/|site-packages|line \d+, in |mysql\.connector",
    re.IGNORECASE,
)


def rec(cat: str, name: str, expected: str, actual: str, ok: bool) -> bool:
    RESULTS.append(
        {
            "category": cat,
            "check": name,
            "expected": expected,
            "actual": actual,
            "ok": bool(ok),
        }
    )
    print(
        f"  {'✓' if ok else '✗'} [{cat}] {name}" + ("" if ok else f": {actual}"),
        flush=True,
    )
    return bool(ok)


def code_of(r: httpx.Response) -> str:
    try:
        return f"{r.status_code} {r.json()['error']['code']}"
    except (ValueError, KeyError, TypeError):
        return str(r.status_code)


def is_string(schema: dict[str, Any]) -> bool:
    """`string` ya da `string | null` (anyOf) sorgu parametresi."""
    return schema.get("type") == "string" or any(
        x.get("type") == "string" for x in schema.get("anyOf", [])
    )


def operations() -> list[dict[str, Any]]:
    spec = json.loads((ROOT / "contracts" / "openapi.json").read_text(encoding="utf-8"))
    ops = []
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            params = op.get("parameters", [])
            ops.append(
                {
                    "method": method.upper(),
                    "path": path.removeprefix("/api/v1"),
                    "secured": bool(op.get("security")),
                    "tags": op.get("tags", []),
                    "query": [
                        p
                        for p in params
                        if p["in"] == "query" and is_string(p["schema"])
                    ],
                    "has_body": "requestBody" in op,
                }
            )
    return ops


def fill(path: str, ids: dict[str, int] | None = None) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str((ids or {}).get(m.group(1), 1)), path)


class Api:
    def __init__(self, base: str) -> None:
        self.c = httpx.Client(base_url=base + "/api/v1", timeout=30)

    def call(
        self, method: str, path: str, token: str | None = None, **kw: Any
    ) -> httpx.Response:
        headers = dict(kw.pop("headers", {}))
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if (
            method in {"POST", "PUT", "PATCH"}
            and "json" not in kw
            and "content" not in kw
        ):
            kw["json"] = {}
        return self.c.request(method, path, headers=headers, **kw)


# ---------------------------------------------------------------------------
def check_a(api: Api, ops: list[dict[str, Any]]) -> None:
    for op in (o for o in ops if o["secured"]):
        r = api.call(op["method"], fill(op["path"]))
        rec(
            "a-token-yok",
            f"{op['method']} {op['path']}",
            "401",
            code_of(r),
            r.status_code == 401,
        )


def check_b(api: Api, ops: list[dict[str, Any]], student: Any) -> None:
    # /reports öğrencilerin kendi ucudur (içerik bildirme); moderasyon etiketinde olsa da b'ye girmez.
    for op in (
        o
        for o in ops
        if o["secured"]
        and {"admin", "moderation"} & set(o["tags"])
        and o["path"] != "/reports"
    ):
        path = fill(op["path"], {"user_id": student.id})
        r = api.call(op["method"], path, student.access)
        rec(
            "b-rol-atlama",
            f"öğrenci → {op['method']} {op['path']}",
            "403",
            code_of(r),
            r.status_code == 403,
        )


def check_c(api: Api, rg: Any) -> None:
    a, b = rg.U("ogrenci-a"), rg.U("ogrenci-b")
    c = rg.U("ogrenci-c")
    ok_codes = {403, 404}
    # İlan: sahibi A; B değiştiremez ve iptal edemez.
    starts = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    r = a.post(
        "/listings",
        json={
            "category": "other",
            "title": "IDOR ilanı",
            "place": "Kampüs",
            "starts_at": starts,
            "capacity": 3,
        },
    )
    lid = rg.need(r, 201, "ilan")["id"]
    r = api.call("PATCH", f"/listings/{lid}", b.access, json={"title": "ele geçirildi"})
    rec(
        "c-idor",
        "B → PATCH /listings/{A'nın ilanı}",
        "403/404",
        code_of(r),
        r.status_code in ok_codes,
    )
    r = api.call("POST", f"/listings/{lid}/cancel", b.access)
    rec(
        "c-idor",
        "B → POST /listings/{A'nın ilanı}/cancel",
        "403/404",
        code_of(r),
        r.status_code in ok_codes,
    )
    after = a.get(f"/listings/{lid}").json()
    rec(
        "c-idor",
        "A'nın ilanı değişmedi",
        "başlık 'IDOR ilanı', durum iptal değil",
        f"{after.get('title')!r} {after.get('status')}",
        after.get("title") == "IDOR ilanı" and after.get("status") != "cancelled",
    )
    # Özel çalışma grubu: sahibi A; B (üye değil) mesaj okuyamaz/yazamaz, üye çıkaramaz, sahipliği alamaz.
    community = rg.community_of(a, data()["course"])
    rg.join(a, community["id"])
    r = a.post(
        "/study-groups",
        json={
            "community_id": community["id"],
            "name": "IDOR grubu",
            "visibility": "private",
        },
    )
    gid = rg.need(r, 201, "grup")["id"]
    a.post(f"/study-groups/{gid}/messages", json={"body": "gizli mesaj"})
    rg.join(b, community["id"])  # B artık topluluk üyesi, ama özel grubun üyesi değil
    for method, path, kw in [
        ("GET", f"/study-groups/{gid}/messages", {}),
        ("POST", f"/study-groups/{gid}/messages", {"json": {"body": "sızdım"}}),
        ("GET", f"/study-groups/{gid}/members", {}),
        ("GET", f"/study-groups/{gid}/join-requests", {}),
        ("DELETE", f"/study-groups/{gid}/members/{a.id}", {}),
        ("PUT", f"/study-groups/{gid}/owner", {"json": {"user_id": b.id}}),
    ]:
        r = api.call(method, path, b.access, **kw)
        rec(
            "c-idor",
            f"B (topluluk üyesi, grup üyesi değil) → {method} {path}",
            "403/404",
            code_of(r),
            r.status_code in ok_codes,
        )
    leak = api.call("GET", f"/study-groups/{gid}/messages", b.access).text
    rec(
        "c-idor",
        "özel grup mesajı yanıta sızmadı",
        "'gizli mesaj' yok",
        "var" if "gizli mesaj" in leak else "yok",
        "gizli mesaj" not in leak,
    )
    # Topluluk yetkisi: öğrenci duyuru açamaz ve kendini moderatör yapamaz.
    r = api.call(
        "POST",
        f"/communities/{community['id']}/announcements",
        c.access,
        json={"title": "x", "body": "y"},
    )
    rec(
        "c-idor",
        "üye olmayan öğrenci → duyuru oluştur",
        "403/404",
        code_of(r),
        r.status_code in ok_codes,
    )
    r = api.call("PUT", f"/communities/{community['id']}/moderators/{c.id}", c.access)
    rec(
        "c-idor",
        "öğrenci kendini moderatör yapar",
        "403/404",
        code_of(r),
        r.status_code in ok_codes,
    )
    # Bildirim: A'ya ait bildirimi B okundu yapamaz.
    api.call(
        "POST", f"/listings/{lid}/join", b.access
    )  # A'ya bildirim üretmesi beklenir
    notes = a.get("/notifications").json().get("items", [])
    if notes:
        r = api.call("POST", f"/notifications/{notes[0]['id']}/read", b.access)
        rec(
            "c-idor",
            "B → A'nın bildirimini okundu yap",
            "403/404",
            code_of(r),
            r.status_code in ok_codes,
        )
    else:
        NOTES.append("c: A'nın bildirimi yoktu; bildirim IDOR kontrolü uygulanamadı.")
    # Yönetici kaynağı: öğrenci başka kullanıcının profilini yönetici ucundan göremez (b'de de var).
    r = api.call("GET", f"/admin/users/{a.id}", b.access)
    rec("c-idor", "B → GET /admin/users/{A}", "403", code_of(r), r.status_code == 403)


def jwt_secret(compose: list[str]) -> str:
    dc = ["docker", "compose", *[x for f in compose for x in ("-f", f)]]
    p = subprocess.run(
        [
            *dc,
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            "from app.core.config import get_settings as g;print(g().jwt_secret)",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return p.stdout.strip()


def b64(d: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()


def check_d(api: Api, rg: Any, compose: list[str]) -> None:
    a = rg.U("ogrenci-a")
    good = a.access
    claims = jwt.decode(good, options={"verify_signature": False})
    secret = jwt_secret(compose)
    now = int(time.time())
    parts = good.split(".")
    flipped = parts[2][:-2] + ("AA" if parts[2][-2:] != "AA" else "BB")
    none_alg = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64(claims)}."
    cases = {
        "rastgele metin": "abc.def.ghi",
        "boş token": "",
        "imzası bozulmuş": ".".join([parts[0], parts[1], flipped]),
        "alg=none": none_alg,
        "yanlış anahtarla imzalı": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "süresi dolmuş (doğru imza)": jwt.encode(
            {**claims, "iat": now - 7200, "exp": now - 3600}, secret, algorithm="HS256"
        ),
        "var olmayan oturum (doğru imza)": jwt.encode(
            {**claims, "sid": 99999999}, secret, algorithm="HS256"
        ),
        "var olmayan kullanıcı (doğru imza)": jwt.encode(
            {**claims, "sub": "99999999"}, secret, algorithm="HS256"
        ),
        "typ=refresh (doğru imza)": jwt.encode(
            {**claims, "typ": "refresh"}, secret, algorithm="HS256"
        ),
        "refresh token access yerine": a.refresh,
    }
    r = api.call(
        "GET",
        "/users/me",
        jwt.encode({**claims, "iat": now, "exp": now + 600}, secret, algorithm="HS256"),
    )
    rec(
        "d-jwt",
        "kontrol: doğru imzalı, süresi geçerli token kabul edilir",
        "200",
        code_of(r),
        r.status_code == 200,
    )
    for name, tok in cases.items():
        if tok:
            r = api.call("GET", "/users/me", tok)
        else:  # "Bearer " sonda boşlukla geçerli bir başlık değeri değildir
            r = api.c.get("/users/me", headers={"Authorization": "Bearer"})
        rec("d-jwt", name, "401", code_of(r), r.status_code == 401)
    r = api.c.get("/users/me", headers={"Authorization": f"Basic {good}"})
    rec("d-jwt", "yanlış şema (Basic)", "401", code_of(r), r.status_code == 401)
    # Çıkıştan sonra eski token geçersiz olmalı (ayrı oturumda; A'nın oturumu bozulmasın).
    s = rg.User("ogrenci-a-gecici", a.email, a.password)
    s.login()
    ok_before = api.call("GET", "/users/me", s.access).status_code == 200
    api.call("POST", "/auth/logout", s.access)
    r = api.call("GET", "/users/me", s.access)
    rec(
        "d-jwt",
        "çıkıştan sonra eski token",
        "401",
        code_of(r),
        ok_before and r.status_code == 401,
    )
    r = api.c.post("/auth/refresh", json={"refresh_token": s.refresh})
    rec(
        "d-jwt",
        "çıkıştan sonra refresh token",
        "401/403",
        code_of(r),
        r.status_code in {401, 403},
    )


def check_e(api: Api) -> None:
    email = f"sinir-{int(time.time())}@itu.edu.tr"  # kayıtsız adres: gerçek hesap kilitlenmez
    first_429 = None
    retry_after = None
    for i in range(1, 16):
        r = api.c.post(
            "/auth/login",
            json={"email": email, "password": "yanlis-Sifre1!", "client": "web"},
        )
        if r.status_code == 429:
            first_429, retry_after = i, r.headers.get("retry-after")
            break
    rec(
        "e-istek-siniri",
        "yanlış şifreyle ardışık giriş (aynı e-posta): 429",
        "en geç 11. denemede 429 (sınır 10 yanlış/15 dk)",
        f"ilk 429: {first_429}. deneme; Retry-After: {retry_after}",
        first_429 is not None and first_429 <= 11,
    )
    rec(
        "e-istek-siniri",
        "429 yanıtında Retry-After",
        "başlık var",
        str(retry_after),
        retry_after is not None,
    )
    # Aynı IP'den farklı adreslerle (şifre püskürtme): IP sınırı (50/5 dk) tetiklenir mi?
    got = None
    for i in range(1, 70):
        r = api.c.post(
            "/auth/login",
            json={
                "email": f"p{i}-{int(time.time())}@itu.edu.tr",
                "password": "x",
                "client": "web",
            },
        )
        if r.status_code == 429:
            got = i
            break
    rec(
        "e-istek-siniri",
        "tek IP, farklı e-postalar: 429",
        "70 denemeden önce 429",
        f"ilk 429: {got}. deneme",
        got is not None,
    )


def check_f(api: Api, ops: list[dict[str, Any]], rg: Any) -> None:
    a = rg.U("ogrenci-a")
    # f1: Tüm GET uçlarının string sorgu parametrelerine enjeksiyon.
    payloads = SQLI + XSS
    total = bad = reflected = 0
    bad_list: list[str] = []
    for op in (o for o in ops if o["secured"] and o["method"] == "GET" and o["query"]):
        for q in op["query"]:
            for p in payloads:
                total += 1
                r = api.call("GET", fill(op["path"]), a.access, params={q["name"]: p})
                body = r.text
                if r.status_code >= 500 or LEAK.search(body):
                    bad += 1
                    bad_list.append(
                        f"{op['path']}?{q['name']}= {p!r} → {r.status_code}"
                    )
                if p in body or p.replace("<", "\\u003c") in body:
                    reflected += 1
                    bad_list.append(
                        f"yansıma: {op['path']}?{q['name']}= {p!r} → {r.status_code}"
                    )
    rec(
        "f-enjeksiyon",
        f"GET sorgu parametreleri ({total} deneme): 5xx/sızıntı yok",
        "0",
        f"{bad}",
        bad == 0,
    )
    rec(
        "f-enjeksiyon",
        "sorgu parametresi yanıtta ham yansımıyor",
        "0",
        f"{reflected}",
        reflected == 0,
    )
    if bad_list:
        NOTES.append("f: " + "; ".join(bad_list[:10]))
    # f2: SQLi arama sonucu tabloyu dökmez.
    all_n = len(a.all("/courses"))
    r = a.get("/courses", params={"q": "' OR '1'='1", "limit": 100})
    n = len(r.json().get("items", [])) if r.status_code == 200 else 0
    rec(
        "f-enjeksiyon",
        "katalog araması ' OR '1'='1 tüm dersleri döndürmez",
        f"< {all_n}",
        f"{r.status_code}, {n} kayıt",
        n < all_n,
    )
    # f3: Giriş alanları.
    for p in SQLI:
        r = api.c.post("/auth/login", json={"email": p, "password": p, "client": "web"})
        rec(
            "f-enjeksiyon",
            f"giriş alanı {p!r}",
            "4xx, 5xx değil",
            code_of(r),
            400 <= r.status_code < 500 and not LEAK.search(r.text),
        )
    # f4: Metin alanları: SQLi ve XSS olduğu gibi saklanır (parametreli sorgu), 5xx yok, JSON döner.
    community = rg.community_of(a, data()["course"])
    for p in SQLI + XSS:
        r = a.post(
            f"/communities/{community['id']}/threads",
            json={"title": p[:200], "body": p},
        )
        stored = None
        if r.status_code == 201:
            tid = r.json()["id"]
            g = a.get(f"/communities/threads/{tid}")
            stored = g.json().get("body") if g.status_code == 200 else None
            ctype = g.headers.get("content-type", "")
            ok = stored == p.strip() and ctype.startswith("application/json")
            rec(
                "f-enjeksiyon",
                f"konu gövdesi {p[:30]!r}: aynen saklanır, JSON döner",
                "201, aynı metin, application/json",
                f"{r.status_code}, aynı={stored == p.strip()}, {ctype}",
                ok,
            )
        else:
            rec(
                "f-enjeksiyon",
                f"konu gövdesi {p[:30]!r}",
                "201 veya 4xx",
                code_of(r),
                r.status_code < 500,
            )
    for path, field_sets in {
        "/petitions": lambda p: {
            "type": "quota_increase",
            "course_id": data()["course"]["id"],
            "title": p[:200],
            "body": p,
        },
        "/listings": lambda p: {
            "category": "other",
            "title": p[:200],
            "place": p[:200],
            "description": p,
            "starts_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "capacity": 2,
        },
    }.items():
        for p in SQLI[:3] + XSS[:2]:
            r = a.post(path, json=field_sets(p))
            rec(
                "f-enjeksiyon",
                f"POST {path} {p[:25]!r}",
                "201 veya 4xx, 5xx değil",
                code_of(r),
                r.status_code < 500 and not LEAK.search(r.text),
            )
    NOTES.append(
        "f: XSS yükleri API'de temizlenmeden saklanır ve JSON olarak olduğu gibi döner (Content-Type application/json). Çıktı kaçışı istemcinin işidir: apps/web/src altında `dangerouslySetInnerHTML`/`innerHTML` yok; mobilde WebView yalnızca `injectedJavaScriptBeforeContentLoaded` ile sabit bir şema betiği çalıştırır (CoursesScreen.tsx)."
    )


def check_g(api: Api) -> None:
    base = str(api.c.base_url)
    for origin in [
        "https://evil.example",
        "null",
        "http://localhost:5173.evil.example",
    ]:
        pre = httpx.options(
            base + "users/me",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
            timeout=10,
        )
        got = httpx.get(base + "health", headers={"Origin": origin}, timeout=10)
        h1 = pre.headers.get("access-control-allow-origin")
        h2 = got.headers.get("access-control-allow-origin")
        rec(
            "g-cors",
            f"Origin {origin}: preflight ve GET",
            "Access-Control-Allow-Origin yok",
            f"preflight={h1}, get={h2}",
            h1 is None and h2 is None,
        )
    pre = httpx.options(
        base + "users/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
        timeout=10,
    )
    h = pre.headers.get("access-control-allow-origin")
    rec(
        "g-cors",
        "izinli origin (http://localhost:5173) çalışır (kontrol)",
        "başlık origin'e eşit",
        str(h),
        h == "http://localhost:5173",
    )


def check_h(api: Api, rg: Any) -> None:
    a = rg.U("ogrenci-a")
    cases: list[tuple[str, str, str, dict[str, Any]]] = [
        (
            "bozuk JSON gövdesi",
            "POST",
            "/auth/login",
            {"content": b"{bozuk", "headers": {"content-type": "application/json"}},
        ),
        (
            "yanlış içerik türü",
            "POST",
            "/auth/login",
            {"content": b"x=1", "headers": {"content-type": "text/plain"}},
        ),
        (
            "yanlış tür",
            "POST",
            "/auth/login",
            {"json": {"email": 1, "password": [], "client": {}}},
        ),
        (
            "çok büyük sayı yol parametresi",
            "GET",
            "/courses/99999999999999999999999",
            {"token": a.access},
        ),
        ("harf yol parametresi", "GET", "/courses/abc", {"token": a.access}),
        ("negatif limit", "GET", "/courses?limit=-5", {"token": a.access}),
        ("devasa limit", "GET", "/courses?limit=999999999999", {"token": a.access}),
        ("bozuk cursor", "GET", "/courses?cursor=%00%ff%fe", {"token": a.access}),
        ("NUL baytlı arama", "GET", "/courses?q=a%00b", {"token": a.access}),
        (
            "çok uzun arama (5000)",
            "GET",
            "/courses?q=" + "A" * 5000,
            {"token": a.access},
        ),
        ("olmayan uç", "GET", "/yok-boyle-bir-uc", {}),
        ("izin verilmeyen yöntem", "DELETE", "/health", {}),
        (
            "geçersiz UTF-8 gövde",
            "POST",
            "/auth/login",
            {
                "content": b"\xff\xfe\x00",
                "headers": {"content-type": "application/json"},
            },
        ),
        (
            "çok derin JSON",
            "POST",
            "/auth/login",
            {
                "content": b"[" * 5000 + b"]" * 5000,
                "headers": {"content-type": "application/json"},
            },
        ),
    ]
    for name, method, path, kw in cases:
        token = kw.pop("token", None)
        try:
            r = api.call(method, path, token, **kw)
        except httpx.HTTPError as exc:
            rec(
                "h-sizinti",
                name,
                "4xx, iç ayrıntı yok",
                f"istek hatası: {type(exc).__name__}",
                False,
            )
            continue
        leak = LEAK.search(r.text)
        rec(
            "h-sizinti",
            name,
            "4xx, stack trace yok",
            f"{code_of(r)}" + (f"; sızıntı: {leak.group(0)}" if leak else ""),
            r.status_code < 500 and not leak,
        )
    r = api.call("GET", "/health")
    for hd in ("server", "x-powered-by"):
        if hd in r.headers:
            NOTES.append(
                f"h: yanıt başlığı {hd}: {r.headers[hd]} (sürüm bilgisi açığa çıkıyorsa kapatılabilir)"
            )
    missing = [
        h
        for h in (
            "x-content-type-options",
            "x-frame-options",
            "strict-transport-security",
        )
        if h not in r.headers
    ]
    if missing:
        NOTES.append(
            f"h: güvenlik başlıkları yok: {', '.join(missing)} (bilgi; API JSON döner, HSTS Railway kenarında)"
        )
    docs = httpx.get(str(api.c.base_url).replace("/api/v1/", "/docs"), timeout=10)
    NOTES.append(
        f"h: /docs yanıtı yerelde {docs.status_code} (prod'da açık olup olmadığı bu çalıştırmada denenmedi)"
    )


def main() -> int:
    p = argparse.ArgumentParser(description="HiveITU güvenlik kontrolleri (#37)")
    p.add_argument("--base-url", required=True)
    p.add_argument("--local-db", required=True)
    p.add_argument("--compose-file", action="append", default=[])
    p.add_argument("--out", required=True)
    args = p.parse_args()
    if args.local_db == "hiveitu":
        raise SystemExit("DUR: geliştirme veritabanı kullanılamaz.")
    started = datetime.now(UTC)
    rg = prepare(args.base_url, args.local_db, args.compose_file)
    health = httpx.get(args.base_url + "/api/v1/health", timeout=5).json()
    api = Api(args.base_url)
    ops = operations()
    student = rg.U("ogrenci-a")
    for name, fn in [
        ("a", lambda: check_a(api, ops)),
        ("b", lambda: check_b(api, ops, student)),
        ("c", lambda: check_c(api, rg)),
        ("d", lambda: check_d(api, rg, args.compose_file)),
        ("f", lambda: check_f(api, ops, rg)),
        ("g", lambda: check_g(api)),
        ("h", lambda: check_h(api, rg)),
        ("e", lambda: check_e(api)),  # en sonda: IP sayacını doldurur
    ]:
        print(f"== {name} ==", flush=True)
        fn()
    failed = [r for r in RESULTS if not r["ok"]]
    by_cat: dict[str, dict[str, int]] = {}
    for r in RESULTS:
        c = by_cat.setdefault(r["category"], {"total": 0, "passed": 0})
        c["total"] += 1
        c["passed"] += int(r["ok"])
    out = {
        "issue": 37,
        "kind": "security",
        "date": started.strftime("%Y-%m-%d"),
        "started_at": started.isoformat().replace("+00:00", "Z"),
        "environment": {
            "base_url": args.base_url,
            "health": health,
            "local_db": args.local_db,
            "llm": "fake",
        },
        "endpoints": {
            "total": len(ops),
            "secured": sum(o["secured"] for o in ops),
            "public": [f"{o['method']} {o['path']}" for o in ops if not o["secured"]],
        },
        "summary": {
            "total": len(RESULTS),
            "passed": len(RESULTS) - len(failed),
            "failed": len(failed),
            "by_category": by_cat,
        },
        "findings": failed,
        "notes": NOTES,
        "results": RESULTS,
    }
    Path(args.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} geçti, {len(failed)} bulgu → {args.out}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
