import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";

/** Sayfanın altına bu kadar piksel kala "en altta" sayılır. */
const BOTTOM_TOLERANCE = 80;

/** Kullanıcının sayfayı kullanmaya başladığını gösteren olaylar. `scroll` yok: sayfa değişince
 * tarayıcı da onu üretir. */
const USER_EVENTS = ["wheel", "touchmove", "pointerdown", "keydown"] as const;

const distanceToBottom = () =>
  document.documentElement.scrollHeight - window.innerHeight - window.scrollY;

function scrollToBottom() {
  if (distanceToBottom() > 0) window.scrollTo(0, document.documentElement.scrollHeight);
}

/**
 * Tartışma sayfasının kaydırması (#434); kayan öğe her düzende `window`'dur.
 * - İlk yorumlar gelince bir kez en alta iner: bölüm ekrana sığmıyorsa ve kullanıcı henüz bir şey
 *   yapmadıysa.
 * - Sonra yalnızca en alttayken yeni yorumu izler.
 */
export function useThreadScroll(
  section: RefObject<HTMLElement | null>,
  { ready, lastId }: { ready: boolean; lastId: number | null },
) {
  const opened = useRef(false);
  const userActed = useRef(false);
  const atBottom = useRef(false);
  const [ownComments, setOwnComments] = useState(0);
  const seen = useRef({ lastId, ownComments });

  useEffect(() => {
    const onUser = () => {
      userActed.current = true;
    };
    const onScroll = () => {
      atBottom.current = distanceToBottom() <= BOTTOM_TOLERANCE;
    };
    for (const type of USER_EVENTS) window.addEventListener(type, onUser, { passive: true });
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      for (const type of USER_EVENTS) window.removeEventListener(type, onUser);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  useLayoutEffect(() => {
    if (!ready) return;
    const before = seen.current;
    seen.current = { lastId, ownComments };

    if (!opened.current) {
      opened.current = true;
      const fits = (section.current?.getBoundingClientRect().height ?? 0) <= window.innerHeight;
      if (!fits && !userActed.current) {
        scrollToBottom();
        // Yazı tipi sonradan gelirse sayfanın boyu değişir.
        void document.fonts?.ready.then(() => {
          if (!userActed.current && section.current) scrollToBottom();
        });
      }
      atBottom.current = distanceToBottom() <= BOTTOM_TOLERANCE;
      return;
    }

    const isOwn = ownComments !== before.ownComments;
    const isNew = lastId !== null && lastId !== before.lastId;
    if (isOwn || (isNew && atBottom.current)) scrollToBottom();
  }, [ready, lastId, ownComments, section]);

  /** Kullanıcının kendi yorumu eklendi: nerede olursa olsun en alta in. */
  const showOwnComment = useCallback(() => setOwnComments((count) => count + 1), []);

  return { scrollToBottom, showOwnComment };
}
