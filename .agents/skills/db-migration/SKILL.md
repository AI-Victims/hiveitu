---
name: db-migration
description: SQLAlchemy modeli eklerken veya değiştirirken, Alembic migration oluştururken, migration'ı test ederken ya da rebase sonrası "multiple heads" hatasını çözerken kullan.
---

# Veritabanı Migration'ı (MySQL 8 · Alembic)

Kurallar: **PR başına en fazla bir migration · downgrade zorunlu · merge edilmiş migration düzenlenmez · tek head.**

## 1. Oluştur
```bash
docker compose up -d db
cd services/api
alembic upgrade head                                   # önce yerel DB'yi güncelle
alembic revision --autogenerate -m "add listings table"
```
Dosya `alembic/versions/YYYYMMDD_HHMM_<rev>_<slug>.py` olarak oluşur.

## 2. Üretilen dosyayı gözden geçir (autogenerate kör değildir)
- [ ] Yalnızca **senin modülünün** tabloları mı var? Başka tablolar görünüyorsa yerel DB'n eski/kirli olabilir. `alembic downgrade base && alembic upgrade head` ile sıfırla ve tekrar üret.
- [ ] `String` uzunlukları, `nullable`, `server_default`, `Enum` değerleri doğru mu?
- [ ] FK'ler ve index'ler var mı (sorgulanan kolonlar)? İsimler naming convention'dan geliyor mu?
- [ ] `downgrade()` dolu mu ve `upgrade()`'in tam tersini **ters sırayla** mı yapıyor?
- [ ] Veri dönüştürme (data migration) gerekiyorsa şema değişikliğinden ayrı düşünüldü mü ve geri alınabilir mi?

## 3. Test et
```bash
alembic upgrade head && alembic downgrade -1 && alembic upgrade head
python ../../scripts/verify.py --area backend --db
```

## 4. Rebase sonrası "multiple heads"
Başka biri senden önce migration merge ettiyse:
```bash
alembic heads            # iki head görürsün: biri main'den, biri seninki
```
Çözüm (yalnızca **kendi**, henüz merge edilmemiş migration'ında):
1. `main`'den gelen head'in revision id'sini al.
2. Kendi dosyanda `down_revision = "<main_head_id>"` yap ve docstring'deki `Revises:` satırını güncelle.
3. Model çakışması var mı kontrol et (aynı tabloya ikiniz de kolon eklediyseniz sıralama önemli olabilir).
4. Yerel DB: `alembic downgrade base && alembic upgrade head` ve 3. adımdaki testi tekrar çalıştır.

`alembic merge` **kullanma** (tek doğrusal geçmiş tercih edilir). Merge edilmiş bir migration'ı **asla** değiştirme.

## 5. Seed verisi
Seed'ler (kampüs lokasyonları, örnek dersler, rol başına dev kullanıcıları) migration'a değil, idempotent seed script'lerine (`services/api/app/modules/<modül>/seed.py`) yazılır.
