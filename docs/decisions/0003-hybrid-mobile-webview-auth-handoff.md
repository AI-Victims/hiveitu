# ADR-0003: Hibrit Mobil Mimari — Gömülü WebView (`embed mode`) ve Tek Kullanımlık Auth Handoff

- **Durum:** Kabul Edildi (Bağlayıcı)
- **Bağlam:** İlk aşamada kimlik doğrulama (`T-01`), etkinlik haritası (`T-08`), rozet oyunu (`T-09`), sosyal ilanlar (`T-07`), bildirimler ve profil (`T-10`) native Expo ekranları olarak; ders odaklı özellikler (`T-02` katalog, `T-03` topluluklar, `T-04` dilekçeler, `T-05` çalışma grupları, `T-06` slayt asistanı) ise gömülü mobil uyumlu web arayüzü üzerinden sunulacaktır. Kullanıcının WebView içinde ikinci kez giriş yapmaması gerekir.
- **Karar:**
  1. Web uygulaması `/embed/...` rotalarında üst bar ve yan navigasyonu gizleyen **embed mode** düzeninde çalışır.
  2. **Güvenli Auth Handoff (`T-11.1`..`T-11.3`):** JWT access token asla URL query string içinde taşınmaz. Mobil uygulama `POST /api/v1/auth/handoff` ile 60 saniye geçerli, **tek kullanımlık** bir `handoff_code` alır; WebView `/embed/handoff?code=<handoff_code>&next=/embed/courses` adresini açar ve kodu `POST /api/v1/auth/handoff/exchange` ile oturuma dönüştürür.
  3. WebView ile native kabuk arasındaki bildirim/navigasyon olayları yalnızca tipli `postMessage` köprüsü (`embed/bridge.ts`) ile iletilir.
