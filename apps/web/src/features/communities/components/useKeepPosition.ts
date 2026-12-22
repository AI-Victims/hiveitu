import { useCallback, useEffect, useLayoutEffect, useRef, type RefObject } from "react";

/** Öğenin sayfa içindeki yeri; kaydırınca değişmez. */
const pageTop = (element: Element) => element.getBoundingClientRect().top + window.scrollY;

/** Ekranda üst kenarı görünen ilk yorum; yoksa ekranı kaplayan (üstü dışarıda kalan) yorum. */
function firstOnScreen(section: HTMLElement): Element | null {
  let covering: Element | null = null;
  for (const comment of section.querySelectorAll("[data-comment-id]")) {
    const { top, bottom } = comment.getBoundingClientRect();
    if (top >= window.innerHeight) break;
    if (top >= 0) return comment;
    if (bottom > 0) covering = comment;
  }
  return covering;
}

/**
 * Üste bir şey eklenince okunan yorum ekranda aynı yerde kalır (#434). Safari'de tarayıcının kendi
 * düzeltmesi (scroll anchoring) olmayabilir; sayfa onu `overflow-anchor: none` ile kapatır ki
 * düzeltme iki kez yapılmasın.
 *
 * `firstId` değişince (eski yorumlar eklendi) her zaman düzeltir. Diğer değişikliklerde (ör. uyarı)
 * yalnızca bölümün başı ekranın üstünde kaldıysa düzeltir: başlığı okuyanı kaydırmaz.
 */
export function useKeepPosition(
  section: RefObject<HTMLElement | null>,
  firstId: number | null,
): void {
  const kept = useRef<{ comment: Element; top: number; firstId: number | null; reading: boolean } | null>(
    null,
  );

  const remember = useCallback(() => {
    const comment = section.current ? firstOnScreen(section.current) : null;
    kept.current =
      section.current && comment
        ? {
            comment,
            top: pageTop(comment),
            firstId,
            reading: section.current.getBoundingClientRect().top < 0,
          }
        : null;
  }, [section, firstId]);

  useEffect(() => {
    let active = true;
    window.addEventListener("scroll", remember, { passive: true });
    window.addEventListener("resize", remember);
    // Yazı tipi gelince satırlar kayar; eski ölçü sonraki düzeltmeyi bozmasın.
    void document.fonts?.ready.then(() => {
      if (active) remember();
    });
    return () => {
      active = false;
      window.removeEventListener("scroll", remember);
      window.removeEventListener("resize", remember);
    };
  }, [remember]);

  // Bağımlılık listesi bilerek yok: yeri kaydıran her çizimden sonra, boyamadan önce çalışır.
  useLayoutEffect(() => {
    const last = kept.current;
    if (last?.comment.isConnected && (last.reading || last.firstId !== firstId)) {
      const moved = pageTop(last.comment) - last.top;
      if (Math.abs(moved) >= 1) window.scrollBy(0, moved);
    }
    remember();
  });
}
