import { isWebOrigin } from "./embedUrl";

/**
 * Dersler sekmesinde açılan web bölümleri (FR-39, ADR-0003). Her bölüm web'in `/embed/*`
 * altındaki bir sayfasıdır; mobilde native ekranı yoktur.
 *
 * `available: false`: web'de embed sayfası henüz yok; bölüm gizlenir. Sayfa gelince yalnızca bu
 * bayrak açılır; sekme kendiliğinden görünür.
 */
export interface CourseSection {
  key: string;
  label: string;
  /** Web'deki embed yolu; her zaman `/embed/` ile başlar. */
  path: `/embed/${string}`;
  available: boolean;
}

export const COURSE_SECTIONS: readonly CourseSection[] = [
  { key: "catalog", label: "Katalog", path: "/embed/courses", available: true },
  { key: "communities", label: "Topluluklar", path: "/embed/communities", available: true },
  { key: "petitions", label: "Dilekçeler", path: "/embed/petitions", available: true },
  { key: "study-groups", label: "Çalışma Grupları", path: "/embed/study-groups", available: true },
  { key: "slides", label: "Slayt Asistanı", path: "/embed/slides", available: true },
];

/** Kullanıcıya gösterilen bölümler. */
export function visibleSections(
  sections: readonly CourseSection[] = COURSE_SECTIONS,
): CourseSection[] {
  return sections.filter((section) => section.available);
}

/** Ders sayfasından açılan topluluk (`/embed/courses/:courseId/community`) Topluluklar'a aittir. */
const COURSE_COMMUNITY_PATH = /^\/embed\/courses\/[^/]+\/community\/?$/;

/** WebView'da açık olan sayfanın bölümü; detay sayfaları da kendi bölümündedir (#472). */
export function sectionForUrl(
  webBaseUrl: string,
  url: string,
  sections: readonly CourseSection[] = visibleSections(),
): CourseSection | undefined {
  if (!isWebOrigin(webBaseUrl, url)) return undefined;
  const { pathname } = new URL(url);
  if (COURSE_COMMUNITY_PATH.test(pathname)) {
    return sections.find((section) => section.key === "communities");
  }
  return sections.find(({ path }) => pathname === path || pathname.startsWith(`${path}/`));
}
