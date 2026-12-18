import { useLocation } from "react-router-dom";

export function useIsEmbedMode(): boolean {
  const { pathname } = useLocation();
  return pathname === "/embed" || pathname.startsWith("/embed/");
}

/** `/petitions` veya embed modunda `/embed/petitions`. */
export function usePetitionsBasePath(): string {
  return useIsEmbedMode() ? "/embed/petitions" : "/petitions";
}

export function petitionDetailPath(basePath: string, petitionId: number): string {
  return `${basePath}/${petitionId}`;
}

/** Bir dersin dilekçeleri; katalog ders sayfası bu bağlantıyı kullanabilir. */
export function coursePetitionsPath(basePath: string, courseId: number): string {
  return `${basePath}?course_id=${courseId}`;
}
