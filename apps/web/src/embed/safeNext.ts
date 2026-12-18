export const DEFAULT_EMBED_PATH = "/embed/courses";

/**
 * Handoff sonrası yönlendirme hedefi yalnızca embed altındaki göreli bir yol olabilir.
 * `//evil.com`, `https://…`, `/embed/../auth` gibi değerler açık yönlendirmeye yol açmasın diye reddedilir.
 */
export function safeNext(next: string | null | undefined): string {
  if (!next) return DEFAULT_EMBED_PATH;
  if (!next.startsWith("/embed/") || next.includes("\\")) return DEFAULT_EMBED_PATH;

  let url: URL;
  try {
    url = new URL(next, "http://embed.invalid");
  } catch {
    return DEFAULT_EMBED_PATH;
  }
  if (url.origin !== "http://embed.invalid" || !url.pathname.startsWith("/embed/")) {
    return DEFAULT_EMBED_PATH;
  }
  if (url.pathname === "/embed/handoff" || url.pathname.startsWith("/embed/handoff/")) {
    return DEFAULT_EMBED_PATH;
  }
  return `${url.pathname}${url.search}${url.hash}`;
}
