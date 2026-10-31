# Modül şablonu

Yeni bir backend modülü açarken bu klasörü kopyala (`_template` → `<modül_adı>`, snake_case, çoğul isim tercih et: `listings`, `events`).
`_` ile başlayan klasörler otomatik keşifte atlanır; kopyaladığın modül ise **otomatik** olarak router ve model keşfine dahil olur. `main.py`'yi düzenlemene gerek yok.

| Dosya | Sorumluluk |
|---|---|
| `router.py` | HTTP katmanı. İnce olmalı: doğrulama, yetki bağımlılığı, servisi çağırma. İş mantığı yok. |
| `schemas.py` | Pydantic v2 istek/yanıt şemaları. **API sözleşmesinin kaynağı burası.** |
| `models.py` | SQLAlchemy modelleri. Tablo adları `<modül>_` ön ekli olabilir. |
| `service.py` | İş mantığı ve transaction yönetimi. Router ve `public.py` buradan çağırır. |
| `public.py` | **Diğer modüllerin kullanabileceği TEK dosya.** Yalnızca bilinçli olarak dışa açılan fonksiyonlar/tipler. |

Testler: `services/api/tests/modules/<modül>/` altında.

Kurallar: `services/api/AGENTS.md`.
