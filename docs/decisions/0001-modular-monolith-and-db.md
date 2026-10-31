# ADR-0001: Otomatik Keşifli Modüler Monolit ve Geri Alınabilir MySQL Migrasyonları

- **Durum:** Kabul Edildi (Bağlayıcı)
- **Bağlam:** 5 ekip üyesi 12 modülü (`T-01`..`T-12`) paralel geliştirecek. Mikroservis mimarisi yerel kurulumu ve Railway Hobby plan dağıtımını gereksiz karmaşıklaştırır; ancak klasik tekil FastAPI yapısında herkesin `main.py` ve `models.py` dosyalarına dokunması sürekli merge conflict üretir.
- **Karar:**
  1. Backend tek bir FastAPI servisi (`services/api`) olarak çalışır ve her iş alanı `app/modules/<modül>/` altında izole edilir.
  2. `app/core/discovery.py`, çalışma anında tüm modüllerin `router.py` ve `models.py` dosyalarını otomatik keşfeder. Yeni modül eklemek için merkezi bir dosyayı düzenlemek gerekmez.
  3. Modüller birbirinin iç dosyalarını (`models.py`, `service.py`) import edemez; yalnızca `app.modules.<hedef>.public` arayüzünü kullanabilir (`tests/test_architecture.py` ile CI'da zorunlu).
  4. Her veritabanı değişikliği Alembic ile **geri alınabilir (`downgrade` fonksiyonu dolu)** olarak yazılır ve CI'da MySQL 8 üzerinde `upgrade head -> downgrade base -> upgrade head` döngüsüyle doğrulanır.
