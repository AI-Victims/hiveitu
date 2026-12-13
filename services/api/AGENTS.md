# services/api — Backend Kuralları (FastAPI · SQLAlchemy 2 · Alembic · MySQL 8)

Kök `AGENTS.md` geçerlidir. Bu dosya backend'e özel ek kurallardır.

## Kurulum
```bash
docker compose up -d db                      # repo kökünden
cd services/api
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"                      # AI işleri için: pip install -e ".[dev,ai]"
alembic upgrade head
uvicorn app.main:app --reload                # http://localhost:8000/docs
```

## Modül Yapısı
Her özellik `app/modules/<modül>/` altındadır. Yeni modül için `app/modules/_template/` klasörünü kopyala. Router ve modeller **otomatik keşfedilir** (`app/core/discovery.py`), yani `main.py`'ye dokunma.

| Modül | Issue | Modül | Issue |
|---|---|---|---|
| `users`, `auth` | T-01, T-11.1 | `listings` | T-07 |
| `courses` | T-02 | `locations`, `events` | T-08 |
| `communities` | T-03 | `badges` | T-09 |
| `petitions` | T-04 | `notifications`, `profile` | T-10 |
| `study_groups` | T-05 | `moderation`, `admin` | T-12 |
| `slides` | T-06 | `health` | — |

**Katmanlar:** `router.py` (ince, HTTP) → `service.py` (iş mantığı, transaction) → `models.py`. Şemalar `schemas.py` içinde.
**Modüller arası:** Yalnızca `from app.modules.<x>.public import ...`. `tests/test_architecture.py` bunu zorunlu kılar. Başka bir modülden bir şey lazımsa, o modülün sahibinden `public.py`'ye eklemesini iste (veya issue kapsamındaysa sen ekle, CODEOWNERS onaylar).
**Ortak servisler (F-09):** Bildirim için `notifications.public.notify(...)`, içerik kontrolü için `moderation.public.check_text(...)`, LLM için `app.core.llm`. Bunları kendin yeniden yazma.

## API Kuralları
- Yol: `/api/v1/<çoğul-kaynak>` (prefix otomatik). `tags=["<modül>"]` zorunlu (operationId = `<tag>_<fonksiyon>`).
- **Fonksiyon adını veya şema alanını yeniden adlandırmak kırıcı değişikliktir.** `api-contract-change` skill'ini uygula.
- JSON alanları `snake_case`. Tarihler ISO-8601 UTC (`datetime` + `timezone=True`).
- Her endpoint `response_model` belirtir. ORM nesnesi doğrudan döndürülmez.
- Hata formatı (F-03): `{"error": {"code": "...", "message": "...", "details": {...}}}`. `app/core/errors.py` yardımcılarını kullan.
- Liste endpoint'leri cursor sayfalama kullanır (`?cursor=&limit=`). Polling endpoint'leri sunucunun verdiği `since` token'ını kullanır: yanıt `next_since` döner, istemci bir sonraki çağrıda onu `?since=` olarak gönderir. İstemci saati kullanılmaz (ADR-0009, ilk örnek T-03 yorumları).
- Polling tablolarında her değişiklikte güncellenen `updated_at` ve `(parent_id, updated_at, id)` index'i olur. `next_since`, yalnızca 2 saniyeden eski satırları kapsayacak şekilde ilerletilir (ADR-0009 §1.5); bu pencereden yeni satırlar bir sonraki çağrıda tekrar gelir, istemci kayıtları `id` ile günceller.
- **Yetki her endpoint'te zorunlu:** `Depends(get_current_user)` / `Depends(require_roles(...))`. Public endpoint istisnadır ve PR'da gerekçelendirilir.

## Veritabanı ve Migration
- **PR başına en fazla bir migration.** Downgrade dolu olmalı. CI `upgrade → downgrade base → upgrade` çalıştırır.
- Merge edilmiş migration dosyalarını asla düzenleme. Ayrıntı için `db-migration` skill'ine bak.
- MySQL: `String(n)` uzunluğu zorunlu, metin için `Text`, para/oran için `Numeric`. Index isimleri naming convention'dan gelir, elle verme.
- **Eşzamanlı yazma: ADR-0014'e uy** ([`docs/decisions/0014-concurrency-control-and-race-tests.md`](../../docs/decisions/0014-concurrency-control-and-race-tests.md)). Başka bir istekle yarışabilen her yazma yolu §2'deki desenlerden birini seçer:
  - **Koşullu `UPDATE`/`DELETE` + `rowcount`:** tek kullanımlık işler ve durum değişiklikleri. `rowcount == 0` ise öbür istek kazanmıştır.
  - **Önce üst satırı kilitle, sonra kontrol et ve yaz:** `with_for_update()` + `populate_existing=True`. Kontrol birden fazla satıra bakıyorsa veya üst satırdaki bir sayaç değişiyorsa. Değişiklik sırasında çalışmaması gereken okumalar aynı satırı `FOR SHARE` ile okur.
  - **Unique key son koruma:** satır `begin_nested()` içinde eklenir, **yalnızca `1062`** yakalanıp 409'a çevrilir; diğer bütünlük hataları 500 olarak kalır. Kaybedilen insert'ten sonra kazananın satırı `FOR SHARE` ile okunur, asla `FOR UPDATE` değil.
  - **Tek atomik upsert** (`INSERT … ON DUPLICATE KEY UPDATE`): "yoksa ekle, varsa değiştir". Upsert satırı bu transaction'ın özel kilidinde bırakır; ardından `FOR UPDATE` ile okumak serbesttir (yukarıdaki "asla `FOR UPDATE`" kuralı yalnızca kaybedilen insert'ten sonrası içindir, ADR-0014 §2.4).
- Kurallar (§3): kilit sırası önce üst satır; yavaş iş (AI, PDF, e-posta) başkalarının beklediği bir kilit tutulurken yapılmaz (istisna: kilit yalnızca aynı yavaş işin ikinci kopyasını sıraya sokuyorsa ve başka hiçbir şey onu beklemiyorsa tutulabilir, ör. `slides.replace_document`; ADR-0014 §3.2); bildirim ve e-posta commit'ten sonra; yarışı kaybeden istek sıralı bir isteğin alacağı hatayı alır, asla 500 değil; `1213`/`1205` için otomatik tekrar deneme yok, kilit sırası düzeltilir. İzolasyon REPEATABLE READ kalır; uygulama düzeyinde kilit (Redis, `GET_LOCK`, Python lock) yok.

## Test
- Konum: `tests/modules/<modül>/test_*.py`. Hedef coverage ≥ %70 (CI'da zorunlu).
- Her endpoint için en az: başarılı yol, kimliksiz (401), yanlış rol (403), geçersiz girdi (422).
- **Testlerde ağ yok:** LLM için `fake` sağlayıcı, e-posta için konsol/fake gönderici, embedding için sahte vektörleyici.
- **Yarış testi (ADR-0014 §4):** Yeni her kilit, koşullu `UPDATE`, unique koruma veya upsert için gerçek MySQL'de, ayrı bağlantılı iki `Session` ve thread'le (`db_engine`) bir yarış testi yazılır ve düzeltmeden önce kırmızı commit'lenir.
  - Kilit beklemesinde ikinci işlemin **hâlâ çalıştığı** (`thread.is_alive()`) doğrulanır; şans eseri sonra çalışmadığı böyle kanıtlanır.
  - Join'den sonra thread'lerin **bittiği** doğrulanır: `assert not thread.is_alive(), outcomes`.
  - Son olarak sonuç kontrol edilir: tek kazanan, sayaçlar satır sayısına eşit, kaybedenin hata kodu.
  - Test kendi satırlarını siler. İnceleyen, kilidi veya koşulu kaldırıp testin kırmızıya döndüğünü dener. Örnekler: `tests/modules/courses/test_courses_term_race.py` (kilit beklemesi), `tests/modules/auth/test_auth_refresh_reuse.py` (araya girme, `rowcount`).

## AI Servisleri (T-04, T-06, T-12 · ADR-0004, ADR-0005)
- LLM çağrıları **yalnızca** `app.core.llm` üzerinden yapılır (Claude Haiku birincil, Gemini yedek, timeout, token loglama). SDK'ları modül içinde doğrudan çağırma.
- Prompt'lar `app/modules/<modül>/prompts/*.md` dosyalarında, versiyonlu tutulur (`v1`, `v2`...). Prompt'u koda gömme.
- Slayt asistanı yalnızca slayt içeriğinden yanıt verir. Kaynak (slayt/sayfa) döner. Eşik altında `"yanıt bulunamadı"` döner.
- `ai` extra'sı ağırdır. AI dışı modüller bu paketleri import etmez.

## Gizlilik ve Güvenlik (kapsam kararları)
- Konum geçmişi **saklanmaz**. Check-in kaydında yalnızca `location_id` + zaman tutulur, ham koordinat tutulmaz.
- Kayıt yalnızca `@{ALLOWED_EMAIL_DOMAIN}`. Bu kontrol sunucu tarafında yapılır.
- Ham SQL string birleştirme yasak. Kullanıcı girdisi loglanmaz (e-posta/şifre/token).
