import type { Comment } from "./api";

/** Bir seferde gelen yorum sayısı; ilk açılışta ve "Daha eski yorumları göster"de. */
export const COMMENT_PAGE_SIZE = 30;

const time = (value: string) => new Date(value).getTime();

/**
 * Yorumları `id` ile birleştirir, eskiden yeniye sıralar. Aynı yorum iki kez gelirse `updated_at`'i
 * yeni olan kalır: eski sayfa isteği yoldayken gelen bir kaldırma, sayfanın eski hâliyle ezilmez.
 */
export function mergeComments(current: Comment[], incoming: Comment[]): Comment[] {
  const byId = new Map(current.map((comment) => [comment.id, comment]));
  for (const comment of incoming) {
    const known = byId.get(comment.id);
    if (!known || time(comment.updated_at) >= time(known.updated_at)) byId.set(comment.id, comment);
  }
  return [...byId.values()].sort((a, b) => a.id - b.id);
}
