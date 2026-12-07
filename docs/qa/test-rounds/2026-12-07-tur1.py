"""Manuel Test Turu 1 — Auth API (#65, #79), yerel API'ye karşı (#48).

Senaryolar ve beklenen yanıtlar: `docs/qa/manual-test-cases.md` §7 (#47). Turun madde 2–8'i
(MT-US01-01, -05, -03, §7.3 ek kontroller, refresh token yeniden kullanımı, MT-US01-04 ve
MT-US02-04'ün API karşılığı) sırayla çalışır. Madde 1 (MT-US01-02) elle `curl` ile yapıldı;
sonucu JSON'a eklenmiştir. Madde 8, #95 (`manage_users.py`) merge edildikten sonra eklendi.

Kullanım (repo kökünden, boş bir yerel veritabanıyla):
    docker compose up -d --build
    services/api/.venv/bin/python docs/qa/test-rounds/2026-12-07-tur1.py [çıktı.json]

- Yalnızca yerelde çalıştırılır (`BASE` localhost). E-postalar backend konsolundan okunur.
- Şifreler yalnızca bu turda açılan yerel test hesaplarına aittir; sır değildir.
  Token ve şifre ekrana veya çıktıya yazılmaz.
- Hesaplar yeniden kullanılamaz: ikinci çalıştırma için boş bir veritabanı gerekir. Madde 4, madde 1'de
  açılan `ayse.yilmaz_1-a` hesabına dayanır: boş veritabanında önce madde 1'in kaydını yap
  (`AYSE`, `AYSE_OLD_PW`) ve 60 sn'den fazla bekle.
- Bir maddede beklenmeyen sonuç çıkarsa o maddeden sonra durur (exit 1).
"""

# Yerel test betiği: docker/git çağrıları ve SQL sabit, dışarıdan girdi almaz.
# ruff: noqa: S603, S607, S608

import json
import re
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta

import httpx

BASE = "http://localhost:8000/api/v1"
OUT = sys.argv[1] if len(sys.argv) > 1 else "tur1-sonuclar.json"
REPO = subprocess.run(
    ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
).stdout.strip()

A = "tur1.ogrenci-a@itu.edu.tr"
A_PW = "Tur1-OgrenciA!"
AYSE = "ayse.yilmaz_1-a@itu.edu.tr"
AYSE_OLD_PW = "Tur1-Sifre!"
AYSE_NEW_PW = "Tur1-YeniSifre!"
D = "tur1.dogrulanmamis@itu.edu.tr"
D_PW = "Tur1-Dogrulanmamis!"
B = "tur1.ogrenci-b@itu.edu.tr"
B_PW = "Tur1-OgrenciB!"

MSG = {
    "creds": "E-posta adresi veya şifre hatalı.",
    "pw": "Şifre hatalı.",
    "exists": "Bu adresle zaten bir hesap var. Giriş yapabilirsiniz.",
    "not_verified": "Giriş yapmadan önce e-posta adresinizi doğrulayın.",
    "expired_sent": "Doğrulama linkinin süresi doldu. Yeni bir link e-posta adresinize gönderildi.",
    "invalid": "Doğrulama linki geçersiz.",
    "resend": "Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi.",
    "rotated": "Oturumunuz az önce yenilendi. Lütfen tekrar deneyin.",
    "session": "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.",
    "suspended": "Hesabınız askıya alındı.",
}

c = httpx.Client(base_url=BASE, timeout=15)
results: list[dict] = []
current = ""


def check(step: str, expected: str, actual: str, ok: bool) -> None:
    results.append(
        {"item": current, "step": step, "expected": expected, "actual": actual, "ok": bool(ok)}
    )


def err(r: httpx.Response) -> str:
    try:
        e = r.json()["error"]
        return f"{r.status_code} {e['code']} | {e['message']}"
    except Exception:
        return f"{r.status_code}"


def is_err(r, status, code, msg=None) -> bool:
    try:
        e = r.json()["error"]
    except Exception:
        return False
    return r.status_code == status and e["code"] == code and (msg is None or e["message"] == msg)


def emails(addr: str) -> list[str]:
    logs = subprocess.run(
        ["docker", "compose", "logs", "api", "--no-log-prefix"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    tokens, cur = [], None
    for line in logs.splitlines():
        if "[dev e-posta]" in line:
            cur = f"Kime: {addr} " in line
        m = re.search(r"verify-email\?token=(\S+)", line)
        if m and cur:
            tokens.append(m.group(1))
            cur = None
    return tokens


def register(email, pw, name="Tur Bir"):
    return c.post("/auth/register", json={"email": email, "password": pw, "full_name": name})


def verify(token, pw):
    return c.post("/auth/verify-email", json={"token": token, "password": pw})


def login(email, pw, client="web"):
    return c.post("/auth/login", json={"email": email, "password": pw, "client": client})


def me(access):
    return c.get("/users/me", headers={"Authorization": f"Bearer {access}"})


def refresh(rt):
    return c.post("/auth/refresh", json={"refresh_token": rt})


def manage_users(*args: str) -> subprocess.CompletedProcess[str]:
    """#95'in komut satırı aracı, API konteynerinde (yerel veritabanı)."""
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "python", "scripts/manage_users.py", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
    )


def days_until(iso: str) -> float:
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return (t - datetime.now(UTC)) / timedelta(days=1)


def finish_item() -> None:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    bad = [r for r in results if r["item"] == current and not r["ok"]]
    if bad:
        print(f"DURDU: {current} — {len(bad)} beklenmeyen sonuç")
        sys.exit(1)
    print(f"OK: {current}")


# --- Madde 2: MT-US01-01 -------------------------------------------------------------
current = "2 MT-US01-01"
r = register(A, A_PW, "Öğrenci A")
check(
    "Kayıt",
    "201, verification_email_sent: true",
    f"{r.status_code}, sent={r.json().get('verification_email_sent')}",
    r.status_code == 201 and r.json().get("verification_email_sent") is True,
)
tok_a = emails(A)[-1]
r = verify(tok_a, A_PW)
check(
    "Doğrulama",
    "200, email_verified: true",
    f"{r.status_code}, email_verified={r.json().get('user', {}).get('email_verified')}",
    r.status_code == 200 and r.json()["user"]["email_verified"] is True,
)
r = login(A, A_PW)
tw = r.json()
d = days_until(tw["session_expires_at"]) if r.status_code == 200 else -1
check(
    "Giriş (web)",
    "200; session_expires_at ≈ 1 gün",
    f"{r.status_code}; {d:.3f} gün",
    r.status_code == 200 and 0.99 < d <= 1.0,
)
r = me(tw["access_token"])
check(
    "users/me",
    "200, roles: [student], email_verified: true",
    f"{r.status_code}, roles={r.json().get('roles')}, verified={r.json().get('email_verified')}",
    r.status_code == 200 and r.json()["roles"] == ["student"] and r.json()["email_verified"],
)
r = c.post("/auth/logout", headers={"Authorization": f"Bearer {tw['access_token']}"})
check("Çıkış", "204", str(r.status_code), r.status_code == 204)
r = me(tw["access_token"])
check(
    "Çıkıştan sonra aynı access token ile users/me",
    "401 SESSION_EXPIRED",
    err(r),
    is_err(r, 401, "SESSION_EXPIRED", MSG["session"]),
)
r = refresh(tw["refresh_token"])
check(
    "Çıkıştan sonra refresh (ek)", "401 SESSION_EXPIRED", err(r), is_err(r, 401, "SESSION_EXPIRED")
)
r = login(A, A_PW, "mobile")
tm = r.json()
d = days_until(tm["session_expires_at"]) if r.status_code == 200 else -1
check(
    "Giriş (mobile) — NFR-02",
    "200; session_expires_at ≈ 30 gün",
    f"{r.status_code}; {d:.3f} gün",
    r.status_code == 200 and 29.99 < d <= 30.0,
)
c.post("/auth/logout", headers={"Authorization": f"Bearer {tm['access_token']}"})
finish_item()

# --- Madde 3: MT-US01-05 -------------------------------------------------------------
current = "3 MT-US01-05"
r1 = login(A, "Yanlis-Sifre-123")
check(
    "Kayıtlı adres + yanlış şifre",
    "401 INVALID_CREDENTIALS, ortak mesaj",
    err(r1),
    is_err(r1, 401, "INVALID_CREDENTIALS", MSG["creds"]),
)
r2 = login("tur1.kayitsiz@itu.edu.tr", "Yanlis-Sifre-123")
check(
    "Kayıtlı olmayan adres",
    "401 INVALID_CREDENTIALS, ortak mesaj",
    err(r2),
    is_err(r2, 401, "INVALID_CREDENTIALS", MSG["creds"]),
)
check(
    "İki yanıt aynı (adres sızdırılmaz)",
    "gövdeler birebir aynı",
    "aynı" if r1.json() == r2.json() else "FARKLI",
    r1.json() == r2.json(),
)
finish_item()

# --- Madde 4: MT-US01-03 -------------------------------------------------------------
current = "4 MT-US01-03"
r = register(A, "Baska-Sifre-123", "Başka Ad")
check(
    "1. Doğrulanmış adresle kayıt",
    "409 EMAIL_ALREADY_REGISTERED",
    err(r),
    is_err(r, 409, "EMAIL_ALREADY_REGISTERED", MSG["exists"]),
)
old = emails(AYSE)
r = register(AYSE, AYSE_NEW_PW, "Ayşe Yeni")
new = emails(AYSE)
body = r.json()
check(
    "2. Doğrulanmamış adresle yeni ad+şifre",
    "201, full_name yeni, sent: true",
    f"{r.status_code}, full_name={body.get('user', {}).get('full_name')}, "
    f"sent={body.get('verification_email_sent')}",
    r.status_code == 201
    and body["user"]["full_name"] == "Ayşe Yeni"
    and body["verification_email_sent"] is True,
)
check(
    "2. Yeni e-posta (hesap 60 sn'den eski)",
    "konsola +1 e-posta",
    f"+{len(new) - len(old)}",
    len(new) - len(old) == 1,
)
r = verify(old[-1], AYSE_NEW_PW)
check(
    "2. Eski bağlantı geçersiz",
    "400 VERIFICATION_LINK_INVALID",
    err(r),
    is_err(r, 400, "VERIFICATION_LINK_INVALID", MSG["invalid"]),
)
r = verify(new[-1], AYSE_OLD_PW)
check(
    "3. Son bağlantı + eski şifre",
    "401 INVALID_CREDENTIALS 'Şifre hatalı.'",
    err(r),
    is_err(r, 401, "INVALID_CREDENTIALS", MSG["pw"]),
)
r = verify(new[-1], AYSE_NEW_PW)
check(
    "3. Son bağlantı + yeni şifre",
    "200, email_verified: true",
    str(r.status_code),
    r.status_code == 200 and r.json()["user"]["email_verified"] is True,
)
r = login(AYSE, AYSE_OLD_PW)
check(
    "3. Eski şifreyle giriş (ek)",
    "401 INVALID_CREDENTIALS",
    err(r),
    is_err(r, 401, "INVALID_CREDENTIALS"),
)
r = login(AYSE, AYSE_NEW_PW)
check("3. Yeni şifreyle giriş (ek)", "200", str(r.status_code), r.status_code == 200)
finish_item()

# --- Madde 5: §7.3 ek kontroller -----------------------------------------------------
current = "5 §7.3 ek kontroller"
r = verify(tok_a, "Yanlis-Sifre-123")
check(
    "Doğrulama bağlantısı + yanlış şifre",
    "401 INVALID_CREDENTIALS 'Şifre hatalı.'",
    err(r),
    is_err(r, 401, "INVALID_CREDENTIALS", MSG["pw"]),
)
r = verify("bu-token-yok-" + "x" * 20, A_PW)
check(
    "Geçersiz token",
    "400 VERIFICATION_LINK_INVALID",
    err(r),
    is_err(r, 400, "VERIFICATION_LINK_INVALID", MSG["invalid"]),
)
r = verify(tok_a, A_PW)
check("Aynı bağlantı süresi içinde ikinci kez", "200", str(r.status_code), r.status_code == 200)
r = register(D, D_PW, "Doğrulanmamış")
check("(hazırlık) dogrulanmamis kaydı", "201", str(r.status_code), r.status_code == 201)
before = len(emails(D))
answers = {}
for label, addr in [
    ("kayıtsız", "tur1.yok@itu.edu.tr"),
    ("doğrulanmış", A),
    ("İTÜ dışı", "ornek@gmail.com"),
    ("doğrulanmamış, 60 sn içinde", D),
]:
    r = c.post("/auth/resend-verification", json={"email": addr})
    answers[label] = (r.status_code, r.text)
    check(
        f"resend-verification: {label}",
        "202, ortak mesaj",
        f"{r.status_code} | {r.json().get('message', r.text)[:70]}",
        r.status_code == 202 and r.json().get("message") == MSG["resend"],
    )
check(
    "resend: dört yanıt birebir aynı",
    "aynı",
    "aynı" if len(set(answers.values())) == 1 else "FARKLI",
    len(set(answers.values())) == 1,
)
check(
    "resend: 60 sn içinde yeni e-posta yok",
    "+0 e-posta",
    f"+{len(emails(D)) - before}",
    len(emails(D)) == before,
)
finish_item()

# --- Madde 6: refresh token yeniden kullanımı ----------------------------------------
current = "6 Refresh reuse (#79)"
t = login(A, A_PW).json()
R1 = t["refresh_token"]
r = refresh(R1)
check("Hazırlık: R1 ile refresh", "200", str(r.status_code), r.status_code == 200)
R2, A2 = r.json()["refresh_token"], r.json()["access_token"]
r = refresh(R1)
check(
    "1. R1 30 sn içinde tekrar",
    "401 REFRESH_TOKEN_ROTATED",
    err(r),
    is_err(r, 401, "REFRESH_TOKEN_ROTATED", MSG["rotated"]),
)
r = me(A2)
check("1. A2 ile users/me (oturum açık)", "200", str(r.status_code), r.status_code == 200)
r = refresh(R2)
check("1. R2 ile refresh (oturum açık)", "200", str(r.status_code), r.status_code == 200)
R3_keep = r.json()["refresh_token"]

t = login(A, A_PW).json()
Q1 = t["refresh_token"]
r = refresh(Q1)
Q2, B2 = r.json()["refresh_token"], r.json()["access_token"]
log_mark = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
print("30 sn+ bekleniyor (sleep 31)...", flush=True)
time.sleep(31)
r = refresh(Q1)
check(
    "2. R1 30 sn'den sonra tekrar",
    "401 SESSION_EXPIRED",
    err(r),
    is_err(r, 401, "SESSION_EXPIRED", MSG["session"]),
)
r = refresh(Q2)
check(
    "2. R2 ile refresh (oturum kapandı)",
    "401 SESSION_EXPIRED",
    err(r),
    is_err(r, 401, "SESSION_EXPIRED"),
)
r = me(B2)
check(
    "2. A2 ile users/me (oturum kapandı)",
    "401 SESSION_EXPIRED",
    err(r),
    is_err(r, 401, "SESSION_EXPIRED"),
)
r = login(A, A_PW)
check("2. Yeniden giriş", "200", str(r.status_code), r.status_code == 200)
logs = subprocess.run(
    ["docker", "compose", "logs", "api", "--no-log-prefix", "--since", log_mark + "Z"],
    cwd=REPO,
    capture_output=True,
    text=True,
).stdout
warn = [ln for ln in logs.splitlines() if "Refresh token yeniden kullanıldı" in ln]
leak = any(tok in logs for tok in (Q1, Q2))
check(
    "2. Uyarı logu (isteğe bağlı), token içermez",
    "1 uyarı, token yok",
    f"{len(warn)} uyarı, token {'VAR' if leak else 'yok'}"
    + (f" — {warn[0][:110]}" if warn else ""),
    len(warn) >= 1 and not leak,
)
r = refresh("uydurma-" + "y" * 40)
check("3. Uydurma refresh token", "401 SESSION_EXPIRED", err(r), is_err(r, 401, "SESSION_EXPIRED"))
r = refresh(R3_keep)
check(
    "3. Diğer oturum etkilenmez (1. adımın oturumu)",
    "200",
    str(r.status_code),
    r.status_code == 200,
)
finish_item()

# --- Madde 7: MT-US01-04 -------------------------------------------------------------
current = "7 MT-US01-04"
r = login(D, D_PW)
det = r.json().get("error", {}).get("details", {})
check(
    "1. Doğrulanmamış hesapla giriş",
    "403 EMAIL_NOT_VERIFIED, can_resend_verification: true",
    f"{err(r)}, can_resend={det.get('can_resend_verification')}",
    is_err(r, 403, "EMAIL_NOT_VERIFIED", MSG["not_verified"])
    and det.get("can_resend_verification") is True,
)
sql = (
    f"UPDATE auth_email_verifications v JOIN users u ON u.id = v.user_id "
    f"SET v.expires_at = UTC_TIMESTAMP() - INTERVAL 1 MINUTE "
    f"WHERE u.email = '{D}' AND v.used_at IS NULL;"
)
p = subprocess.run(
    ["docker", "compose", "exec", "-T", "db", "mysql", "-uhive", "-phive", "hiveitu", "-e", sql],
    cwd=REPO,
    capture_output=True,
    text=True,
)
check(
    "(hazırlık) §7.4 SQL ile bağlantıyı süresi dolmuş yap",
    "SQL hatasız",
    "hatasız" if p.returncode == 0 else p.stderr[-120:],
    p.returncode == 0,
)
old = emails(D)
r = verify(old[-1], D_PW)
det = r.json().get("error", {}).get("details", {})
new = emails(D)
check(
    "2. Süresi dolmuş bağlantı",
    "400 VERIFICATION_LINK_EXPIRED, new_link_sent: true",
    f"{err(r)}, new_link_sent={det.get('new_link_sent')}",
    is_err(r, 400, "VERIFICATION_LINK_EXPIRED", MSG["expired_sent"])
    and det.get("new_link_sent") is True,
)
check(
    "2. Kendiliğinden yeni e-posta",
    "+1 e-posta",
    f"+{len(new) - len(old)}",
    len(new) - len(old) == 1,
)
r = verify(old[-1], D_PW)
check(
    "2. Aynı eski bağlantı tekrar",
    "400 VERIFICATION_LINK_INVALID, yeni e-posta yok",
    f"{err(r)}, +{len(emails(D)) - len(new)} e-posta",
    is_err(r, 400, "VERIFICATION_LINK_INVALID", MSG["invalid"]) and len(emails(D)) == len(new),
)
r = verify(new[-1], D_PW)
check(
    "3. Yeni bağlantı + şifre",
    "200, email_verified: true",
    str(r.status_code),
    r.status_code == 200 and r.json()["user"]["email_verified"] is True,
)
r = login(D, D_PW)
check("4. Yeniden giriş", "200", str(r.status_code), r.status_code == 200)
finish_item()

# --- Madde 8: MT-US02-04 (API karşılığı, #95) ----------------------------------------
# Admin ekranı yok: askıya alma `manage_users.py set-status` ile yapılır (§7.4). Web ve mobil
# oturumlar iki ayrı girişle temsil edilir; "sayfayı yenile" = `users/me` ve refresh.
current = "8 MT-US02-04"
r = register(B, B_PW, "Tur Bir B")
check("(hazırlık) ogrenci-b kaydı", "201", str(r.status_code), r.status_code == 201)
r = verify(emails(B)[-1], B_PW)
check("(hazırlık) ogrenci-b doğrulama", "200", str(r.status_code), r.status_code == 200)
web = login(B, B_PW, "web").json()
mob = login(B, B_PW, "mobile").json()
check(
    "Ön koşul: web ve mobil oturum açık",
    "users/me 200 / 200",
    f"{me(web['access_token']).status_code} / {me(mob['access_token']).status_code}",
    me(web["access_token"]).status_code == 200 and me(mob["access_token"]).status_code == 200,
)
p = manage_users("set-status", B, "suspended")
check(
    "1. Askıya al (manage_users.py set-status suspended)",
    "çıkış 0",
    f"çıkış {p.returncode}: {(p.stdout or p.stderr).strip()[-120:]}",
    p.returncode == 0,
)
rw, rm = me(web["access_token"]), me(mob["access_token"])
check(
    "2. Açık web ve mobil oturumda users/me",
    "403 ACCOUNT_SUSPENDED (ikisi de)",
    f"{err(rw)} / {err(rm)}",
    is_err(rw, 403, "ACCOUNT_SUSPENDED", MSG["suspended"])
    and is_err(rm, 403, "ACCOUNT_SUSPENDED", MSG["suspended"]),
)
r = refresh(mob["refresh_token"])
check(
    "2. Mobil oturumda refresh",
    "403 ACCOUNT_SUSPENDED",
    err(r),
    is_err(r, 403, "ACCOUNT_SUSPENDED", MSG["suspended"]),
)
r = login(B, B_PW)
check(
    "3. Yeniden giriş",
    "403 ACCOUNT_SUSPENDED",
    err(r),
    is_err(r, 403, "ACCOUNT_SUSPENDED", MSG["suspended"]),
)
p = manage_users("set-status", B, "active")
check(
    "4. Askıyı kaldır (set-status active)",
    "çıkış 0",
    f"çıkış {p.returncode}: {(p.stdout or p.stderr).strip()[-120:]}",
    p.returncode == 0,
)
rw, rr = me(web["access_token"]), refresh(mob["refresh_token"])
check(
    "4. Eski oturumlar geri gelmez (users/me, refresh)",
    "401 SESSION_EXPIRED (ikisi de)",
    f"{err(rw)} / {err(rr)}",
    is_err(rw, 401, "SESSION_EXPIRED", MSG["session"])
    and is_err(rr, 401, "SESSION_EXPIRED", MSG["session"]),
)
r = login(B, B_PW)
ok = r.status_code == 200 and me(r.json()["access_token"]).status_code == 200
check("4. Yeni giriş ve users/me", "200 / 200", str(r.status_code), ok)
p = manage_users("show", B)
check(
    "(son durum) manage_users.py show",
    "durum active, roller student",
    (p.stdout or p.stderr).strip()[-120:],
    p.returncode == 0 and "active" in p.stdout and "student" in p.stdout,
)
finish_item()
print("TÜMÜ BİTTİ")
