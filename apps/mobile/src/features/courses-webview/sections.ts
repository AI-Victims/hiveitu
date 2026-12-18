/**
 * Dersler sekmesinde açılan web bölümleri (FR-39, ADR-0003). Her bölüm web'in `/embed/*`
 * altındaki bir sayfasıdır; mobilde native ekranı yoktur.
 *
 * `available: false`: web'de embed sayfası henüz yok (T-03 topluluklar, T-04 dilekçeler).
 * Sayfa gelince yalnızca bu bayrak açılır; sekme kendiliğinden görünür.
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
  { key: "communities", label: "Topluluklar", path: "/embed/communities", available: false },
  { key: "petitions", label: "Dilekçeler", path: "/embed/petitions", available: false },
  { key: "study-groups", label: "Çalışma Grupları", path: "/embed/study-groups", available: true },
  { key: "slides", label: "Slayt Asistanı", path: "/embed/slides", available: true },
];

/** Kullanıcıya gösterilen bölümler. */
export function visibleSections(
  sections: readonly CourseSection[] = COURSE_SECTIONS,
): CourseSection[] {
  return sections.filter((section) => section.available);
}
