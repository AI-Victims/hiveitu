# AI Kullanım Özeti: v1.0.0

> **Issue:** #39 (Q-04) · **WBS:** WBS-13.4 (Project Plan v1.2) · **Hazırlayan:** Hamza Can (M-03)
>
> **Kapsam:** 2026-12-24 23:07 (TSİ) itibarıyla birleşmiş 275 PR ve `docs/ai-sessions.json`'daki 21 PR'sız kayıt. Bu belgenin kendi PR'ı ve sonra birleşenler dahil değildir.

## 1. Toplam

| | Kayıt | Token | İnceleme (dk) |
|---|---:|---:|---:|
| Birleşmiş PR'lar | 275 | 2.950.922.207 | 5.622 |
| PR'sız kullanım (inceleme, araştırma) | 21 | 120.478.071 | 219 |
| **Toplam** | **296** | **3.071.400.278** | **5.841** (yaklaşık 97 saat) |

## 2. Hedef AI / İnsan oranına göre (PR'lar)

| Oran | PR | Token | İnceleme (dk) |
|---|---:|---:|---:|
| 80/20 | 218 | 2.368.661.771 | 4.073 |
| 50/50 | 49 | 471.047.671 | 1.399 |
| 25/75 | 6 | 111.212.765 | 130 |
| 0/100 | 2 | 0 | 20 |

Oranlar issue'larda belirlenen hedeflerdir, ölçülmüş paylar değildir.

## 3. AI aracına göre (PR'lar)

| Araç | PR | Token | İnceleme (dk) |
|---|---:|---:|---:|
| Claude Code (AI-01) | 243 | 2.653.858.519 | 4.607 |
| opencode | 16 | 217.733.283 | 295 |
| Birden çok araç (karma) | 4 | 77.387.712 | 440 |
| Antigravity / Gemini (AI-02) | 9 | 1.942.693 | 250 |
| claude.ai sohbeti (ölçülemedi) | 3 | 0 | 30 |

## 4. Sayılar nasıl okunmalı?

- **Yöntem:** Sayılar PR açıklamalarındaki AI Kullanım Raporu tablolarından, `scripts/ai_usage_report.py`'nin `build_summary` işleviyle toplandı. Ayrıntılı liste §5'tedir.
- **Token, girdi, önbellek ve çıktıyı birlikte içerir.** Aynı bağlam her adımda önbellekten yeniden okunduğu için toplam, üretilen metin ya da kod miktarını göstermez.
- **18 PR'da token 0 yazılıdır.** Bu, AI kullanılmadığı anlamına gelmez: işlerin bir kısmının token'ı aynı oturumdaki başka bir PR'da sayıldı ya da ölçülemedi. #486, #494 ve #498 claude.ai sohbetinde hazırlandı ve ölçülemedi.
- **Toplam eksiktir.** claude.ai sohbetleri ccusage'da görünmez. PR'sız kayıtlar 2026-12-06 ile 2026-12-11 arasındadır; sonraki PR'sız kullanım kaydedilmedi.
- **İnceleme süresi** üyelerin kendi beyanıdır; 4 PR'da 0 yazılıdır.

## 5. Ayrıntılı liste (`--summary` çıktısı)

### 5.1 PR'lar

| PR | Başlık | Geliştirici | AI Aracı | Kaynak | Oran | Token | İnceleme (dk) |
|---|---|---|---|---|---|---:|---:|
| #506 | docs(release): add v1.0.0 Railway checklist (#39) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL) | 25/75 | 80,955,940 | 30 |
| #505 | feat(petitions): show the PDF in a browser tab on Android (#499) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 2,120,490 | 10 |
| #504 | chore(web): add pdfjs-dist (#503) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 1,988,921 | 15 |
| #500 | feat(petitions): give every signer a PDF copy ready for a wet signature (#499) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 17,011,105 | 15 |
| #498 | docs(release): add v1.0.0 release notes (#39) | @itu-itis23-canha22 | Claude (AI-01), claude.ai sohbeti | Yok (claude.ai sohbeti, ccusage'da görünmez) | 25/75 | 0 | 10 |
| #497 | fix(mobile): add communities and petitions to the quick access menu (#491) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL); iki küçük iş (#491, #492) aynı oturumda yapıldı, toplam ikiye bölündü | 80/20 | 5,599,278 | 2 |
| #496 | fix(mobile): draw the date picker with the app theme and close the keyboard (#492) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL); iki küçük iş (#491, #492) aynı oturumda yapıldı, toplam ikiye bölündü | 80/20 | 5,599,278 | 3 |
| #495 | fix(mobile): accept petition PDF requests from the WebView on Android (#493) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 1,687,071 | 15 |
| #494 | docs(qa): add usability test results (#49) | @itu-itis23-canha22 | Claude (AI-01), claude.ai sohbeti | Yok (claude.ai sohbeti, ccusage'da görünmez) | 0/100 | 0 | 10 |
| #487 | test(mobile): use a real route in the profile refresh test (#485) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 1,590,131 | 5 |
| #486 | docs(qa): add campus field test results (#38) | @itu-itis23-canha22 | Claude (AI-01), claude.ai sohbeti | Yok (claude.ai sohbeti, ccusage'da görünmez) | 0/100 | 0 | 10 |
| #483 | chore: set the version to 1.0.0 (#481) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL); yalnızca bu işin süresi sayıldı | 80/20 | 3,050,223 | 5 |
| #482 | feat(web): show course code badges in community and slide lists (#466) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL). Kodun yazıldığı süre #478'in raporunda; burada yalnızca ondan sonrası sayıldı | 80/20 | 2,374,981 | 0 |
| #480 | docs(adr): keep the production database before v1.0.0 (#479) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #479'un istekleri | 80/20 | 3,167,199 | 5 |
| #478 | feat(web): add a shared course code badge (#466) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #466'nın istekleri. İkinci PR'ın kodu da bu sürede yazıldı; o PR yalnızca bundan sonrasını sayacak | 80/20 | 8,992,466 | 10 |
| #477 | feat(events): show club color and initials in event rows (#465) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #465'in istekleri | 80/20 | 16,813,717 | 10 |
| #476 | feat(ui): use illustrated empty states on list screens (#464) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #464'ün istekleri | 80/20 | 9,339,951 | 10 |
| #475 | fix(ui): announce empty states to screen readers (#464) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #464'ün istekleri | 80/20 | 13,722,399 | 10 |
| #474 | fix(mobile): keep the course section selection in sync with the web page (#472) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #472'nin istekleri | 80/20 | 11,081,846 | 10 |
| #473 | feat(ui): add a shared illustrated empty state for web and mobile (#464) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca #464'ün istekleri | 80/20 | 15,305,088 | 10 |
| #471 | docs(adr): correct the WBS-17.4 design review record (#470) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 50/50 (rapor/UI/değerlendirme) | 11,407,050 | 5 |
| #469 | feat(listings): show category images on listing cards and detail (#462) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 14,214,563 | 10 |
| #468 | fix(petitions): reject unoffered-course petitions for catalog courses (#159) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 (kod) | 5,162,912 | 15 |
| #467 | feat(badges): show badges as medals with next badge and celebration (#463) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 20,794,571 | 10 |
| #461 | fix(slides): do not park joining a community while offline (#460) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage (Claude Code oturum kullanım dökümü, PR sahibi iletti) | 80/20 | 3,390,173 | 10 |
| #459 | fix(petitions): enlarge the title tap target and align wrapped filters (#18) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 8,681,284 | 10 |
| #458 | fix(web): fail web actions right away while offline (#457) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 5,626,275 | 10 |
| #456 | feat(petitions): download the petition PDF in the mobile app (#452) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 27,707,606 | 10 |
| #455 | chore(mobile): add expo-file-system and expo-sharing (#452) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu PR'ın istekleri | 80/20 | 561,199 | 0 |
| #454 | test(mobile): add Maestro UI flows for auth, explore, listings and check-in (#37) | @itu-itis24-ozturkf23 | opencode-go (OMP) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 5,110,141 | 10 |
| #453 | feat(mobile): show communities and petitions in the courses tab (#451) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 11,787,143 | 10 |
| #450 | docs(qa): test raporunda teslim öncesi eksikler (#237) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage@latest session); oturumlar: 821cbc88, 7f3c2d53, 9f76c879, 87790027 | 50/50 (rapor/UI/değerlendirme) | 30,811,258 | 25 |
| #449 | docs(adr): record moderation queue and pin locking notes (#448) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 2,643,837 | 2 |
| #447 | test(web): cover register, listings and badges E2E flows (#37) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 5,627,317 | 10 |
| #446 | [contract] feat(petitions): search and flag unoffered course petitions (#444) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 8,120,893 | 10 |
| #443 | fix(qa): MT-US04-07 moderatör atama beklentisi 204 (#442) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 2,636,296 | 15 |
| #441 | feat(web): point to the existing petition in the new petition form (#440) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 5,192,767 | 10 |
| #439 | feat(web): load more petitions and find them by course (#437) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 6,400,389 | 10 |
| #438 | feat(web): older comments and more than 50 threads/announcements in communities (#434) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 4,625,303 | 20 |
| #436 | feat(web): put the course search above my courses in the slide assistant (#435) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 1,292,133 | 5 |
| #433 | feat(web): show signature progress on the petition list cards (#432) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 5,486,740 | 10 |
| #431 | fix(tooling): say that task.py start opens no PR and correct the docs (#94) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 3,910,392 | 10 |
| #430 | feat(web): show signature progress towards the community threshold (#429) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 6,177,434 | 10 |
| #428 | [contract] feat(petitions): return the signature threshold with the petition (#341) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 7,910,539 | 10 |
| #427 | fix(auth): redirect signed-in users from login to account (#426) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 3,612,940 | 10 |
| #425 | [contract] feat(communities): pin announcements and threads (#424) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 11,723,538 | 30 |
| #423 | [contract] feat(moderation): sort and filter the moderation queue (#422) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 13,692,660 | 30 |
| #421 | [contract] feat(communities): list members and let admins assign moderators (#407) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 10,297,579 | 25 |
| #420 | test(mobile): raise app.test.tsx timeout to 15s (#418) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 2,809,405 | 15 |
| #419 | fix(locations): spell Merkezi Derslik with a plain i (#368) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 7,843,880 | 10 |
| #417 | fix(catalog): stop the courses page overflowing at 360px (#410) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 9,256,475 | 10 |
| #416 | docs(adr): update ADR-0013 note 16.7 (#414) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `2ba8c1ee-6368-41d0-9e85-8526c38d37b8`; tokenlar PR #415'te) | 80/20 (kod) | 0 | 4 |
| #415 | [contract] fix(petitions): show draft without waiting for quota, document 429 (#414) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `2ba8c1ee-6368-41d0-9e85-8526c38d37b8`) | 80/20 (kod) | 1,935,987 | 8 |
| #413 | feat(study-groups): invite members by name search (#409) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `a2181af…`) | 80/20 (kod) | 2,585,058 | 20 |
| #412 | docs(adr): note the NFR-13 cache threshold pilot in ADR-0006 (#305) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `97e8e018-3555-479e-96d8-b0627c25b8b9`; tokenlar PR #402'de) | 50/50 (rapor) | 0 | 5 |
| #411 | test(web): add Playwright E2E for login, catalog, petition and slides (#37) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 15,311,015 | 10 |
| #408 | chore(web): add Playwright E2E tooling (#406) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 3,846,246 | 15 |
| #405 | feat(web): dilekçe PDF indirme düğmesi (FR-16) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage@latest session) | 50/50 (rapor/UI/değerlendirme) | 1,218,525 | 10 |
| #404 | [contract] feat(ai_usage): show remaining daily AI quota (#403) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `dafb5e3…`) | 80/20 (kod) | 11,977,817 | 25 |
| #402 | test(evaluation): measure the cache threshold with a larger similar-question set (#305) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `97e8e018-3555-479e-96d8-b0627c25b8b9`) | 50/50 (değerlendirme) | 9,380,301 | 20 |
| #401 | fix(api): prod'da /docs kapalı, güvenlik başlıkları (#399) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage@latest session; d44f6fee + 7fa5bab7 + fa69a685) | 80/20 (kod) | 2,336,380 | 28 |
| #400 | docs(adr): add the per-user daily AI limit note to ADR-0013 — #364 part (c) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 (rapor) | 0 | 5 |
| #398 | feat(ai_usage): per-user daily AI token limit — #364 part (b) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `061a8535-3322-448a-802f-46bd3c5db9c0`) | 80/20 (kod) | 16,374,978 | 30 |
| #397 | feat(admin): web club/representative and campus location management (#343) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `e195a164-8722-4e18-afa5-d49b6faf2e3c`) | 80/20 (kod) | 6,153,813 | 45 |
| #396 | feat(config): add AI_USER_DAILY_TOKEN_LIMIT setting — #364 part (a), hot file | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 0 | 5 |
| #395 | test(qa): yük ve güvenlik testi, yerel ölçüm (#37) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage@latest session) | 80/20 (kod) | 5,450,221 | 20 |
| #394 | docs(qa): test raporu §6.1 #358 slayt asistanı sonuçları | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (npx ccusage@latest session); oturumlar: 5a0ca5fb, 6d100cfd, 9e992b5b, 061ea235, 0a298a5c, b8c25d55 | 50/50 (rapor/UI/değerlendirme) | 7,541,757 | 20 |
| #393 | fix(mobile): show location events and follow app color mode on map (#392) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 11,123,358 | 10 |
| #391 | feat(slides): cap embedding threads at the CPU limit and warm up the model (#376) | @itu-itis23-bastugy22 | Claude Code (AI-01) | Claude Code yerel oturum kayıtları (ccusage'ın okuduğu JSONL), yalnızca bu görevin istekleri | 80/20 | 14,069,426 | 10 |
| #390 | feat(mobile): add soft theme palettes and quick-access sheet (#387) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 39,500,129 | 15 |
| #389 | feat(web): refine catalog search, cards and desktop course detail (#386) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 48,743,549 | 25 |
| #388 | feat(tokens): add soft theme palettes and web shell controls (#385) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode/OMP local model_usage log) | 80/20 (kod) | 60,244,020 | 25 |
| #384 | docs(analysis): Requirements Analysis revizyonu — asistan notları (#383) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 25/75 (Sürüm / Release hazırlığı) | 0 | 15 |
| #382 | docs: add design specification (#377) | @itu-itis23-bastugy22 | Karma | ccusage | 50/50 (rapor/UI/değerlendirme) | 33,336,728 | 265 |
| #381 | docs: move course reports to the paths in the submission guide (#380) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 25/75 (Sürüm / Release hazırlığı) | 0 | 10 |
| #375 | feat: mobile and web parity: drawer, events, catalog rows, badges (#370-#374) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page (Claude Code oturum kullanım dökümü) | 80/20 (kod) | 49,387,641 | 25 |
| #365 | feat: X-style shell and light/navy/black themes (web + mobile) (#361, #362, #363, #366, #367) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page (Claude Code oturum kullanım dökümü) | 80/20 (kod) | 111,644,283 | 20 |
| #360 | feat(slides): question commands [slayt N], [basit], [ai], [yeni] (#358) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`); oturumlar: 33c252b0-cbbc-43de-ac45-64598025df45, a522c5f4-f950-4471-b95f-502d150fe0c6, 8d76d942-cfdd-4653-b87e-547da5f34795, 23d25107-698c-49b4-ae69-5e21e9e996b7, 6150c8ae-0ef7-453a-b463-3d33361b54ad | 80/20 | 53,938,745 | 125 |
| #359 | docs(decisions): ADR-0015 etiketli AI açıklaması (#358) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, oturum 475b3822-f98f-4445-ab84-eea591771e72) | 80/20 | 563,611 | 5 |
| #357 | docs(qa): update N3 after prod threshold decision (Refs #50) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 112,023 | 5 |
| #356 | feat(web): events calendar, campus map and event form (#27) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 45,863,918 | 20 |
| #355 | feat(web): notification center and profile page (#32) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 17,627,417 | 25 |
| #354 | feat(web): nav badge support for feature routes (#353) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 0 | 10 |
| #352 | chore(web): add leaflet and react-leaflet for the events map (#27) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 0 | 5 |
| #351 | docs(deploy): update railway.md with the design review decisions (#347) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 3,730,515 | 10 |
| #350 | docs(mobile): align the demo mode and location rules with check-in behaviour (#349) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 3,847,405 | 10 |
| #348 | fix(mobile): let participants leave removed listings and cap the listing date at 2100 (#346) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 5,657,054 | 20 |
| #345 | feat(mobile): add badge collection, check-in and demo mode screens (#30) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 26,455,927 | 20 |
| #344 | chore(mobile): add expo-location for check-in (#30) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 0 | 5 |
| #342 | docs(adr): accept ADR-0006 to 0014 and close ADR-0012 open questions (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 15,482,559 | 15 |
| #339 | feat(catalog): link course detail page to the course community (#338) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (npx ccusage session) | 80/20 (kod) | 1,977,327 | 15 |
| #337 | feat(admin): web course import and petition threshold (#35) — PR 3/3 | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`), oturum `78da841d-1bc2-4747-9bd9-702ca923a898` | 80/20 (issue etiketi `ai-effort:80-20`) | 14,272,523 | 15 |
| #336 | feat(admin): web user management — PR 2/3 (#35) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`), oturum `eceaa988-6930-4d24-9e75-f70f03a589e2` | 80/20 (issue etiketi `ai-effort:80-20`) | 3,813,577 | 15 |
| #335 | feat(admin): web moderation queue — PR 1/3 (#35) | @itu-itis23-canha22 | Claude Code | ccusage (npx ccusage session) | 80/20 (issue etiketi ai-effort:80-20) | 5,583,971 | 25 |
| #334 | feat(mobile): native listings list, detail and new listing screens (#25) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (oturum transkripti, mesaj bazlı) | 80/20 (kod) | 34,600,798 | 45 |
| #333 | chore(mobile): add the native date and time picker for new listings (#25) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (oturum transkripti, mesaj bazlı) | 80/20 (kod) | 0 | 5 |
| #332 | fix(web): send frame-ancestors and X-Frame-Options from Caddy (#311) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, oturum aa66121f-3926-4c9f-b4e6-d40e235e9172) | 80/20 | 1,118,244 | 10 |
| #331 | feat(profile): add sign-out button (#319) | @itu-itis23-canha22 | Claude Code | ccusage (npx ccusage session) | 80/20 | 2,613,836 | 10 |
| #330 | feat(mobile): add icons to the bottom tabs (#328) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 6,421,107 | 15 |
| #329 | chore(mobile): add @expo/vector-icons for the tab icons (#328) | @itu-itis22-saglamc22 | Claude Code (AI-01) | ccusage | 80/20 | 0 | 5 |
| #327 | feat(communities): report threads and comments with a reason (#326) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode session usage log) | 80/20 | 4,345,339 | 30 |
| #325 | feat(mobile): open course features in a WebView via auth handoff (#12) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 9,509,209 | 24 |
| #324 | chore(mobile): add react-native-webview for the courses WebView (#12) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 0 | 0 |
| #323 | feat(slides): list shared questions and report wrong answers (#42) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode session usage log) | 80/20 | 4,459,131 | 30 |
| #322 | feat(communities): add community and polling thread screens (#16) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode session usage log) | 80/20 | 16,247,572 | 30 |
| #321 | feat(web): add embed auth handoff landing page (#11) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 (kod) | 3,804,987 | 15 |
| #320 | feat(web): register /embed/handoff route (#11) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 (kod) | 0 | 0 |
| #318 | feat(mobile): native sign-in, registration and SecureStore session (#9) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 11,430,185 | 15 |
| #317 | feat(admin): manage campus locations, clubs and club representatives (#218) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 22,484,037 | 15 |
| #316 | feat(mobile): add the campus map, event calendar and happening-now filter to Explore (#28) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 15,406,646 | 20 |
| #315 | chore(mobile): add react-native-maps for the campus map (#28) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 5,463,490 | 5 |
| #314 | ci(deploy): check the web service's Railway healthcheck setting after each web deploy (#312) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 5,598,097 | 10 |
| #313 | fix(scripts): describe hiveitu as the only repo in the AI usage report (#310) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,428,044 | 5 |
| #309 | docs(reports): move the course reports into hiveitu with their history (#57) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 | 7,719,431 | 10 |
| #308 | [contract] feat(slides): add slide quotes to answer citations (#140) | @itu-itis22-saglamc22 | Claude Code (AI-01) | Online Usage Page | 80/20 | 13,330,987 | 22 |
| #307 | docs(adr): clean up ADR review notes and production budget | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode local model_usage log) | 80/20 | 3,304,159 | 5 |
| #306 | fix(search): treat dotless i as i in name searches (#301) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,347,722 | 10 |
| #304 | feat(slides): add document upload, replace and remove screens (#22) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 7,109,273 | 20 |
| #303 | docs(decisions): record evaluation results in ADR-0006 and ADR-0013 (#36) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 | 1,798,390 | 10 |
| #302 | test(evaluation): add measured AI quality results (#36) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 | 18,334,493 | 235 |
| #300 | [contract] feat(communities): list and search community members (#297) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 10,559,006 | 10 |
| #299 | feat(mobile): pause query refetching while the app is in the background (#298) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 7,147,175 | 5 |
| #296 | feat(mobile): show the unread count badge on the notifications tab (#295) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 7,574,855 | 5 |
| #294 | feat(slides): add document list and ask screens (#22) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 9,627,362 | 35 |
| #293 | feat(mobile): add native notifications and profile screens (#33) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 19,087,992 | 20 |
| #292 | test(profile): join the race thread before cleanup even when the test fails (#291) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 3,289,365 | 5 |
| #290 | fix(moderation): clear a removed listing's title again after the commit (#289) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,944,734 | 5 |
| #288 | docs(adr): record that flagged text is kept per version (#274) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,165,150 | 5 |
| #287 | ci: enforce the lockfile and require lint, typecheck and test in every package (#61) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 7,219,928 | 5 |
| #286 | perf(tests): share FastAPI app, fast scrypt, and OpenAPI cache (#285) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage (Antigravity CLI v1.5.32 statusLine JSON — remote session 6f32b34b) | 80/20 (kod) | 166,225 | 20 |
| #284 | [contract] feat(profile): public profile with badges, communities and active listings (#31) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 21,263,218 | 15 |
| #283 | [contract] feat(moderation): keep every flagged version and show it in the queue (#274) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 16,222,424 | 10 |
| #282 | docs(qa): write the verified railway ssh commands for prod roles (#281) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 5,533,305 | 5 |
| #280 | docs(adr): record that flagged text is not yet kept per version (#274) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,239,395 | 5 |
| #279 | fix(events,listings): return 422 for out-of-range datetimes (#270) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage | 80/20 (kod) | 121,314 | 15 |
| #278 | feat(listings): add web screens for listings, join/leave and reporting (#24) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage | 80/20 (kod) | 131,840 | 15 |
| #277 | feat(web): add spam folder warning for verification emails (#267) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage | 80/20 (kod) | 148,692 | 15 |
| #276 | feat(catalog): add course catalog and live demand web and embed screens (#14) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage | 80/20 (kod) | 138,529 | 15 |
| #275 | feat(study-groups): add study groups web and embed screens (#20) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage | 80/20 (kod) | 156,244 | 15 |
| #273 | feat(listings): notify listing authors and participants (#23) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 14,068,459 | 10 |
| #272 | feat(moderation): report, check and remove listings (#23) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 29,778,565 | 25 |
| #271 | docs(deploy): say which request returns EMAIL_SERVICE_UNAVAILABLE (#249) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 1,453,430 | 2 |
| #269 | feat(listings): add listings with join, leave and capacity (#23) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 24,841,988 | 20 |
| #268 | fix(deploy): run the web step tests on Windows only with a bash that can, and write scripts with LF (#243) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 8,161,876 | 15 |
| #266 | docs(deploy): document the Brevo setup and the ITU inbox result (#249) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 19,163,584 | 20 |
| #265 | feat(petitions): petition list, detail, sign and new-petition screens (#18) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 8,486,978 | 50 |
| #264 | test(evaluation): show app warnings and errors during the assistant run (#261) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 961,367 | 5 |
| #263 | feat(slides): hybrid vector and keyword retrieval (#231) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 13,414,761 | 20 |
| #262 | feat(auth): rate-limit login, register, resend and verify-email (#86) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 9,541,986 | 30 |
| #260 | ci(deploy): deploy the web service from deploy.yml when it changes (#243) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 12,147,575 | 20 |
| #259 | docs(deploy): record anthropic provider, AI token budget and pre-deploy failure (#258) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 12,292,013 | 15 |
| #257 | fix(core): write app INFO logs (qcache hit, LLM token usage) (#252) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 10,661,788 | 15 |
| #256 | feat(api): refuse unfinished AI answers in slides and petition drafts (#247) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 12,904,830 | 20 |
| #255 | docs(adr): prepare ADR-0013 for the design review (#254) | @itu-itis23-canha22 | Claude Code | ccusage | 50/50 | 1,307,367 | 6 |
| #253 | docs(qa): mark P2 scenarios without an API endpoint with ⏳ (#250) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (oturum JSONL'i, mesaj kimliğiyle tekilleştirilmiş usage toplamı) | 50/50 (rapor/UI/değerlendirme) | 1,819,108 | 10 |
| #251 | docs(qa): API regression script and local rehearsal results (#50) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 25/75 (release) | 15,625,211 | 20 |
| #248 | feat(web): serve the web build on Railway with a Docker image and Caddy (#243) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 19,009,019 | 20 |
| #246 | feat(config): refuse to start in prod with the fake LLM provider (#84) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #84'e ait zaman aralığı) | 80/20 | 18,159,482 | 10 |
| #245 | docs(qa): remove stale ⏳ markers from manual test cases (#240) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (oturum JSONL'i, mesaj kimliğiyle tekilleştirilmiş usage toplamı) | 50/50 (rapor/UI/değerlendirme) | 5,582,335 | 15 |
| #244 | feat(ai_usage): stop petition drafts and new slide answers when the monthly AI budget is used up (#216) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #216'ya ait zaman aralığı) | 80/20 | 11,172,929 | 5 |
| #242 | feat(llm): report stop reason, reuse SDK clients, treat invalid Gemini key as config (#85) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #85'e ait zaman aralığı) | 80/20 | 17,074,509 | 10 |
| #241 | feat(api): limit concurrent slide answers and share the slot helper (#210) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 2,778,492 | 15 |
| #239 | docs(qa): software test report, first part (#237) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 5,878,319 | 20 |
| #238 | fix(scripts): read current ccusage session export (#59) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (issue'da ai-effort etiketi yok; küçük bir bug düzeltmesi olduğu için bu oran seçildi) | 2,192,007 | 10 |
| #236 | feat(core): add a shared concurrency limit for LLM calls (#210) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 1,527,666 | 15 |
| #235 | fix(moderation): cap paid retries and log file:line of job errors (#227) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `a27bd889-28a3-4f90-be26-5e5b174a1a51`) | 80/20 | 2,990,556 | 20 |
| #234 | test(evaluation): measure petition drafts against the rubric (#36) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 | 2,590,630 | 15 |
| #233 | feat(web): add login, registration and email verification screens (#8) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode local model_usage log) | 80/20 | 914,707 | 20 |
| #232 | test(evaluation): document assistant question set and measurement tool (#36) | @itu-itis23-canha22 | Karma: Claude Code (AI-01), soru taslağı için claude.ai | ccusage | 50/50 | 9,282,405 | 60 |
| #230 | feat(slides): list shared questions per document (API) (#42) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode local model_usage log) | 80/20 | 229,681 | 20 |
| #229 | feat(web): add Vite/React/MUI skeleton with auto routes and embed layout (#5) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode local model_usage log) | 80/20 | 3,308,065 | 20 |
| #228 | test(evaluation): label agreement, final label and code version in the report (#36) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 | 3,198,965 | 30 |
| #226 | docs(adr): ADR-0013 implementation notes: AI check, retries and unchecked filter (#225) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 50/50 | 0 | 10 |
| #224 | fix(tooling): do not apply the coverage threshold in verify.py without --db (#220) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #220'ye ait zaman aralığı) | 80/20 | 4,124,495 | 5 |
| #223 | fix(tooling): read form dependencies and count merged PRs in task.py next (#172) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #172'ye ait zaman aralığı) | 80/20 | 9,446,891 | 10 |
| #222 | [contract] feat(moderation): periodic re-check, monthly budget, unchecked filter (#34 PR 3b) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `12d270e3-9993-44ea-9f97-30a2a07269a8`) | 80/20 | 8,991,409 | 50 |
| #221 | test(evaluation): evaluation harness, moderation set and petition rubric (#36 PR 1) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları, oturum 87c16804-acbe-41f4-93e6-3a84fbe9362f) | 50/50 | 3,968,449 | 95 |
| #219 | fix(tooling): stop task.py start on uncommitted changes before claiming the issue (#217) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #217'ye ait zaman aralığı) | 80/20 | 7,844,978 | 5 |
| #215 | fix(tooling): open task branches from origin/main and never reset an existing one (#141) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #141'e ait zaman aralığı) | 80/20 | 7,345,373 | 10 |
| #214 | chore(api): bound FastAPI, skip killpg tests on Windows, untrack egg-info (#127) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun #127'ye ait zaman aralıkları) | 80/20 | 8,919,437 | 10 |
| #213 | feat(mock-api): mock API server and seed data from the OpenAPI contract (#44) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları) | 80/20 (kod) | 8,207,035 | 25 |
| #212 | docs(qa): run MT-US13-06 with a demo account and position-less check-ins (#211) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları) | 50/50 | 2,155,257 | 10 |
| #209 | [contract] feat(petitions): AI-assisted petition draft (#154) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları, oturum b41426c4) | 80/20 | 3,107,883 | 35 |
| #208 | feat(shared,tokens): add lint and test scripts (#201) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü) | 80/20 | 10,551,926 | 10 |
| #206 | feat(config): periodic job and AI token budget settings (#205) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturum `066812fd`) | 80/20 | 2,349,139 | 10 |
| #204 | docs(mobile): describe the server-side demo mode in the mobile AGENTS.md (#30) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü; iki doküman PR'ının ortak doğrulama ve yayın bölümü eşit bölündü) | 80/20 | 8,773,447 | 5 |
| #203 | docs(adr): point ADR-0013 periodic jobs to the answer in ADR-0012 §2.7 (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü; iki doküman PR'ının ortak doğrulama ve yayın bölümü eşit bölündü) | 80/20 | 3,369,744 | 5 |
| #202 | feat(moderation): check new threads and comments with the AI (#34, PR 3a) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturumlar 2c53a832 ve 1930b999) | 80/20 | 7,155,600 | 61 |
| #200 | feat(ai_usage): record every LLM call and sum it by month (#124) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü) | 80/20 | 29,586,289 | 25 |
| #199 | feat(mobile): Expo skeleton with Expo Router and SecureStore (#6) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları) | 80/20 | 11,401,729 | 20 |
| #198 | docs(adr): answer ADR-0012 open question 9: periodic jobs run in the API process (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü) | 80/20 | 8,193,886 | 10 |
| #197 | test(qa): moderation scenarios and check-in/badge updates (#188, #195) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları) | 50/50 | 6,916,098 | 10 |
| #196 | feat(badges): demo accounts check in without a position (#190) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü) | 80/20 | 22,975,741 | 20 |
| #194 | docs(adr): ADR-0013 implementation notes: error codes and own-content rule (#34) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturum `d2c54adc`) | 50/50 | 624,039 | 10 |
| #193 | docs(architecture): update status for locations, events, badges, moderation and admin (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage (yerel Claude Code kayıtları; bu iş için oturumun ilgili bölümü) | 50/50 | 7,608,537 | 10 |
| #192 | fix(moderation): [contract] review follow-ups of #186 (#34) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturum ce2c74df) | 80/20 (kod) | 4,025,218 | 20 |
| #191 | feat(badges): campus check-in with radius check and badges (#29) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 21,890,553 | 30 |
| #189 | feat(config): MODERATION_* settings for the AI check (#187) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturum `badbbe0a`) | 80/20 | 1,698,636 | 15 |
| #186 | feat(moderation): report content and moderation queue API (#34) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (`npx ccusage session`, yerel Claude Code kayıtları; oturum 296d645e) | 80/20 (kod) | 9,763,355 | 54 |
| #185 | docs(api): point the concurrency rule in services/api/AGENTS.md to ADR-0014 (#184) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 5,299,123 | 15 |
| #183 | test(race): assert the threads finished in the refresh and invitation race tests (#171) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 4,582,625 | 10 |
| #182 | feat(events): campus locations seed, clubs and event calendar API (#26) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 40,937,184 | 40 |
| #181 | docs(adr): mark the current-term deadlock and CSV catch fixed in ADR-0014 (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 | 3,764,033 | 10 |
| #180 | fix(courses): stop the current-term switch deadlock and add the missing race tests (#178) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 13,793,942 | 20 |
| #179 | docs(workflow): document Project Board sync setup and rules (#173) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage (Antigravity CLI v1.5.30 statusLine JSON — remote session 4a25a8b3) | 50/50 | 236,421 | 35 |
| #177 | feat(admin): users, course CSV import and petition threshold API (#34, PR 1/3) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 12,760,983 | 46 |
| #176 | feat(petitions): let the creator download the petition as a PDF (#155) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 18,783,357 | 25 |
| #175 | build(api): add fpdf2 and the dev-only pypdf for the petition PDF export (#174) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 1,781,816 | 5 |
| #170 | feat(infra): add GitHub Project board auto-sync workflow (#166) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage (Antigravity CLI v1.5.28 statusLine JSON — remote session a612c7ec) | 80/20 | 526,466 | 30 |
| #169 | fix(verify): stop --db before alembic when the target DB is not a _test database (#167) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 3,895,379 | 10 |
| #168 | docs(adr): propose ADR-0014 concurrency control on MySQL and race tests (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 9,999,422 | 20 |
| #165 | fix(api): declare 422 as the shared error envelope (VALIDATION_ERROR) in OpenAPI (#161) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 2,777,539 | 20 |
| #164 | docs(ai): log M-05 PR-less AI usage for 2026-12-09/11 (#163) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 6,234,741 | 10 |
| #162 | docs(architecture): mark planned parts, describe the live deployment and link every ADR (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 11,951,080 | 20 |
| #160 | feat(shared): generated API types and typed client with token refresh (#4) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 15,869,785 | 50 |
| #158 | ci(deploy): check Railway pre-deploy and healthcheck settings after each deploy (#115) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 20,712,825 | 30 |
| #157 | feat(petitions): petitions, signatures and unoffered-course communities (#17) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 19,996,791 | 40 |
| #156 | feat(config): add the petition signature threshold setting (#153) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 4,826,216 | 10 |
| #152 | test(courses): prove the concurrent adds wait on the lock; fix test-first examples (#151) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 6,597,676 | 5 |
| #149 | feat(auth): add single-use auth handoff endpoints (#10) | @itu-itis22-saglamc22 | Antigravity-Gemini (AI-02) | Online Usage (Antigravity CLI v1.5.28 statusLine JSON — remote session 1592d93a) | 80/20 | 316,962 | 90 |
| #148 | feat(slides): similar-question reuse with page check and qcache vectors (#41) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum 9885803b-4f32-41bb-88d9-4e5894d8c235) | 80/20 (kod) | 7,095,376 | 45 |
| #147 | feat(slides): question cache exact match, stale and removal (#41, PR A) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 18,122,428 | 85 |
| #146 | test(integration): cover an AI outage end to end through LLMService (#46) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 6,643,895 | 10 |
| #145 | feat(config): QCACHE_* settings and ADR-0006 implementation notes (#143) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum `ce559fe6-46c7-4974-bd49-4abe46b0a293`) | 80/20 | 3,030,926 | 10 |
| #142 | docs(rehber): align the AI usage log section with ai-policy §3 (#126) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (Session ID: 5173d1d2-6f3c-40a2-929a-4de208cc71f7) | 50/50 | 1,679,303 | 5 |
| #139 | feat(tokens): add ITU design tokens and pnpm workspace lockfile (#1) | @itu-itis24-ozturkf23 | opencode-go (Karma) | Dashboard (opencode local model_usage log) | 80/20 | 2,929,272 | 20 |
| #138 | test(study_groups): assert the second transaction waits in race tests (#137) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 6,834,361 | 10 |
| #136 | fix(communities): lock the thread before inserting a comment (#133) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 6,390,163 | 15 |
| #135 | fix(study_groups): answer invitations with a rowcount guard (#134) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 4,997,200 | 10 |
| #132 | test(integration): access contract, cross-module flows and email outage with real tokens (#46) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 16,346,561 | 20 |
| #131 | feat(communities): notify the thread author when someone comments (#130) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 5,931,183 | 15 |
| #129 | feat(notifications): separate accepted/rejected events for join-request decisions (#128) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 8,849,530 | 15 |
| #125 | feat(slides): document and question endpoints for the slide assistant (#21) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturumlar a156b6b + a3a2defe) | 80/20 | 24,890,867 | 85 |
| #123 | chore(api): add python-multipart and require chromadb>=1.5 (#122) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (bu oturum; tamamı #125'te sayıldı) | 80/20 | 0 | 2 |
| #121 | feat(study_groups): transfer group ownership (#108) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 15,124,905 | 30 |
| #120 | docs(ai-policy): keep only PR-less AI usage in ai-sessions.json (#106) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum fb04c9d) | 80/20 | 2,225,253 | 10 |
| #119 | docs(ai): log M-05 PR-less AI usage for 2026-12-08/09 (#118) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 2,585,282 | 4 |
| #117 | feat(api): run alembic upgrade head on container start when MIGRATE_ON_START=true (#114) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 13,391,965 | 12 |
| #116 | docs(deploy): make the Railway panel the single source for deploy settings (#103) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 4,765,424 | 8 |
| #113 | ci(deploy): count the post-deploy wait log from the start of the wait (#112) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 8,480,756 | 6 |
| #111 | docs(adr): add the 2-second settle window to ADR-0009 polling (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 2,470,988 | 10 |
| #110 | docs(ai-usage): log M-05's PR-less AI usage for 2026-12-07/08 (#109) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 4,328,318 | 8 |
| #107 | feat(study_groups): study groups with join requests, invitations and a members-only thread (#19) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 39,068,279 | 65 |
| #105 | feat(notifications): notify and the in-app notification center (#31) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 27,524,491 | 45 |
| #104 | docs(api): describe server-issued since token for polling (#15) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 (rapor/UI/değerlendirme) | 3,672,434 | 5 |
| #102 | feat(communities): threads, comments and since polling (#15) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 13,958,413 | 45 |
| #101 | feat(communities): course communities, membership, moderators and announcements (#15) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 (kod) | 31,178,816 | 60 |
| #100 | feat(health): verify deploys by the running commit sha (#88) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 19,861,406 | 25 |
| #99 | docs(qa): record manual test round 1 results for auth api (#48) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 12,790,419 | 15 |
| #98 | feat(courses): want-to-take list, demand and instructor preference counts (#91) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 25,467,141 | 30 |
| #97 | ci: run PR rules check on ready_for_review and description edits (#96) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 5,692,975 | 10 |
| #95 | feat(users): add manage_users CLI for roles and suspension (#81) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 9,772,974 | 20 |
| #93 | feat(courses): term, course and section data, CSV import and course catalog API (#13) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 22,955,676 | 30 |
| #92 | feat(slides): slide RAG core — chunking, embedding, Chroma retrieval and answer (#21) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturumlar 9521e9f + de52e4c) | 80/20 (kod) | 10,289,156 | 50 |
| #90 | docs(dev): document Docker setup and enable reload polling for Windows (#62) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 9,208,487 | 5 |
| #89 | fix(api): keep alembic.ini ASCII-only so Alembic loads on Turkish Windows (#56) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 9,208,486 | 5 |
| #87 | ci(deploy): deploy to Railway only after green CI and check health (#43) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 80/20 | 33,979,648 | 30 |
| #83 | feat(core): unified LLM layer with Claude primary, Gemini fallback and fake provider (#3) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturum a098423, #84/#85 issue'ları ve Yusuf'a cevap dahil) | 80/20 (kod) | 9,154,323 | 28 |
| #82 | fix(api): F-02 follow-ups: test client DB guard, cursor validation, CORS on 500, Turkish messages (#75) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 5,883,535 | 11 |
| #80 | docs(adr): propose ADR-0012 deployment and environments (#51) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 33,465,804 | 28 |
| #79 | feat(auth): detect refresh token reuse, serialize concurrent refreshes and clean up sessions (#66) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 26,472,271 | 20 |
| #78 | fix(config): require 32-byte JWT secret in prod and drop unused refresh TTL (#67) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 13,546,218 | 10 |
| #77 | fix(scripts): keep only PR-less AI usage in the session log and add it to --summary (#76) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage (oturumlar #76 ilk oturum + 6d53b27) | 80/20 | 5,098,876 | 15 |
| #74 | [F-14] Pin opentelemetry-api below 1.46 to fix backend CI | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 5,398,783 | 5 |
| #72 | [WBS-17.2] ADR-0013: AI moderation and content reporting | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 (kararları ekip anketle verdi, metni AI yazdı, insan satır satır kontrol etti) | 5,644,823 | 27 |
| #71 | docs(architecture): update diagrams for the Software Design report and add ADR index (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 | 10,373,851 | 10 |
| #70 | docs(adr): propose ADR-0009 polling and notifications, ADR-0010 location privacy, ADR-0011 course CSV import (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 | 7,653,892 | 15 |
| #69 | ci: skip frontend checks until pnpm-lock.yaml exists (#61) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 1,158,520 | 10 |
| #68 | docs(adr): propose ADR-0007 authentication and sessions, ADR-0008 API conventions (#51) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 50/50 | 23,963,827 | 20 |
| #65 | feat(auth): ITU-only registration, email verification, sessions and roles (#7) | @itu-itis23-bastugy22 | Claude Code (AI-01) | ccusage | 80/20 | 61,381,381 | 60 |
| #60 | docs(qa): add manual test cases (#47) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 50,104,636 | 76 |
| #58 | docs(qa): add test strategy and test plan (#45) | @itu-itis23-halisc23 | Claude Code (AI-01) | ccusage | 50/50 | 41,099,475 | 115 |
| #55 | feat(core): error envelope, cursor pagination and test DB fixture (#2) | @itu-itis23-canha22 | Claude Code (AI-01) | ccusage | 80/20 | 3,235,983 | 20 |
| #54 | docs(adr): propose ADR-0006 question cache and opened-document answer source (#40) | @itu-itis23-canha22 | Claude (claude.ai sohbet, AI-01) + Claude Code (AI-01) | Online Usage Page + ccusage | 25/75 | 14,631,614 | 45 |
| #53 | fix(tooling): read GitHub issues in task.py and sync backlog with Project Plan v1.2 (#52) | @itu-itis23-canha22 | Claude (claude.ai sohbet, AI-01) + Claude Code (AI-01) | Online Usage Page + ccusage | 80/20 | 20,136,965 | 70 |

### 5.2 PR'sız Kullanım (`docs/ai-sessions.json`)

| Tarih | Üye | Görev | AI Aracı | Kaynak | Oran | Token | İnceleme (dk) |
|---|---|---|---|---|---|---:|---:|
| 2026-12-06 | M-03 (@itu-itis23-canha22) | #89 #90 Windows doğrulaması (Cenk'in PR'ları) | Claude Code (AI-01) | ccusage | 50/50 | 728,133 | 15 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #89/#90 rebase | Claude Code (AI-01) | ccusage | 50/50 | 1,422,059 | 5 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #101 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) | ccusage | 50/50 | 17,432,930 | 25 |
| 2026-12-08 | M-05 (@itu-itis23-halisc23) | #105 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) | ccusage | 50/50 | 12,342,927 | 20 |
| 2026-12-08 | M-05 (@itu-itis23-halisc23) | PR'sız iş: #110 ready/merge kontrolü, #98 ölçüm sonu, #100 durumu, shell kuralları | Claude Code (AI-01) | ccusage | 50/50 | 3,578,221 | 5 |
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | Durum kontrolleri ve merge yardımı (#98/#100/#105/#101, #1/#4/#44, #99/#60, #113 notu) | Claude Code (AI-01) | ccusage | 50/50 | 7,538,336 | 10 |
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | #54 incelemesi (M-03'ün PR'ı) | Claude Code (AI-01) | ccusage | 50/50 | 5,228,211 | 10 |
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | PR'sız iş: SDR araştırması ve §9/§10 taslakları, branch silme, durum kontrolleri; #116/#119 artıkları, #80 rebase/§3.4, #54 yanıtı (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı). #60 payı #60'ın tablosunda | Claude Code (AI-01) | ccusage | 50/50 | 15,309,567 | 9 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | PR'sız iş: prod deploy/health kontrolleri, onay kontrolleri, Yusuf'a yanıt taslakları, durum kontrolleri, token hesabı; #117 artıkları (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı). #60 commit'leri #60'ın tablosunda | Claude Code (AI-01) | ccusage | 50/50 | 18,261,421 | 13 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #102 incelemesi (başka üyenin PR'ı) | Claude Code (AI-01) | ccusage | 50/50 | 3,242,582 | 15 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #131 incelemesi (Yusuf'un PR'ı, FR-36 a) | Claude Code (AI-01) | ccusage | 50/50 | 2,128,252 | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #107 incelemesi (Yusuf'un PR'ı, çalışma grupları + FR-36 b/c) | Claude Code (AI-01) | ccusage | 50/50 | 4,369,209 | 15 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #129 incelemesi | Claude Code (AI-01) | ccusage | 50/50 | 1,215,742 | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #135 incelemesi | Claude Code (AI-01) | ccusage | 50/50 | 1,226,418 | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #121 incelemesi | Claude Code (AI-01) | ccusage | 50/50 | 1,721,136 | 12 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | PR'sız iş: durum özeti, #150/#159 issue'ları, egg-info geri alma, #58/#60/#99 rapor payları; #152/#138 artıkları, #157 süre ve açıklama (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı) | Claude Code (AI-01) | ccusage | 50/50 | 14,435,971 | 10 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #138 incelemesi | Claude Code (AI-01) | ccusage | 50/50 | 1,599,876 | 8 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #138 ikinci tur kontrolü | Claude Code (AI-01) | ccusage | 50/50 | 1,292,526 | 3 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #4 plan araştırması (PR #160 açılmadan önce) | Claude Code (AI-01) | ccusage | 50/50 | 1,394,871 | 5 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #158 incelemesi (Yusuf'un PR'ı, #115 A deploy ayarları job'u) | Claude Code (AI-01) | ccusage | 50/50 | 3,856,986 | 10 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #158 ikinci tur incelemesi | Claude Code (AI-01) | ccusage | 50/50 | 2,152,697 | 5 |

**PR:** 275 · 2,950,922,207 token · 5622 dk
**PR'sız kayıt:** 21 · 120,478,071 token · 219 dk
**Genel Toplam:** 3,071,400,278 token · 5841 dk
