@AGENTS.md

# Claude Code'a özel notlar

- Projenin tüm kuralları yukarıda içe aktarılan `AGENTS.md` dosyasındadır. Alan klasörlerinde ek `AGENTS.md` dosyaları da var. O klasörde çalışırken onları da oku.
- Skill'ler `.claude/skills/` altındadır. Her biri asıl kaynak olan `.agents/skills/<ad>/SKILL.md` dosyasına yönlendirir.
- **Token kullanımı:** Oturum sonunda Claude Code'un kullanım/maliyet komutuyla (ör. `/cost`) toplam token'ı öğren ve PR'daki "Token kullanımı (toplam)" alanına yaz. Birden fazla oturum olduysa topla.
- Rol: AI-01, yani birincil kod/test üretimi ve kod inceleme desteği (bkz. `docs/ai-policy.md`).
