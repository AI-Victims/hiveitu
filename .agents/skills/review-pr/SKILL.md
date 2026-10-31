---
name: review-pr
description: Bir pull request'i AI destekli incelemek istendiğinde kullan. Kapsam, modül sınırları, test, güvenlik ve sözleşme kontrollerini yapar ve PR'a yorum bırakır. Asla onaylamaz veya merge etmez.
---

# PR İncelemesi (AI destekli)

AI incelemesi insan incelemesinin **yerine geçmez**. Çıktı bir yorumdur. Onay ve merge yalnızca insandadır. `gh pr review --approve` ve `gh pr merge` **yasak**.

## 1. Bağlamı topla
```bash
gh pr view <pr> --json title,body,headRefName,files,labels
gh pr diff <pr>
gh issue view <bağlı-issue> --comments
```

## 2. Kontrol listesi
**Kapsam**
- [ ] Değişen dosyalar issue'nun Kapsam bölümüyle uyumlu mu? Kapsam dışı değişiklikleri listele.
- [ ] Hot file değişikliği varsa ayrı ve küçük mü?

**Mimari**
- [ ] Modüller arası import yalnızca `public.py` / `index.ts` üzerinden mi?
- [ ] Router ince mi, iş mantığı `service.py`'de mi? Frontend'de veri erişimi shared client + TanStack Query ile mi?
- [ ] ADR'lerle çelişen bir yaklaşım var mı?

**Doğruluk ve test**
- [ ] Kabul kriterlerinin her biri karşılanıyor mu? Karşılanmayanları listele.
- [ ] Testler gerçekten davranışı doğruluyor mu (yalnızca "200 döndü" değil)? 401/403/422 durumları var mı?
- [ ] Silinen veya skip edilen test var mı? (Varsa **kırmızı bayrak**.)

**Güvenlik ve veri (OWASP temel)**
- [ ] Her endpoint'te yetki kontrolü, başkasının kaynağına erişim (IDOR) koruması var mı?
- [ ] Girdi doğrulama, ham SQL yok, sır yok, hassas veri loglanmıyor mu?
- [ ] Konum verisi kapsam kararlarına uygun mu (geçmiş saklanmıyor)?

**Sözleşme ve DB**
- [ ] API değiştiyse `contracts/openapi.json` + generated tipler güncel mi? Kırıcı değişiklik var mı?
- [ ] Migration tek, geri alınabilir ve yalnızca bu modülün tablolarını mı içeriyor?

**UI**
- [ ] Türkçe metin, tema token'ları (hard-coded renk yok), erişilebilirlik etiketleri, 360px / embed uyumu.

**PR şablonu**
- [ ] AI Kullanım Raporu alanları dolu mu?

## 3. Yorum bırak
Bulguları **Kritik / Önemli / Öneri** başlıklarıyla, dosya:satır referansıyla yaz:
```bash
gh pr review <pr> --comment --body-file review.md
```
Başlık: `### 🤖 AI İncelemesi — <araç/model>`. Kritik bulgu yoksa bunu da açıkça belirt.
