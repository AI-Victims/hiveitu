import type { components } from "@hiveitu/shared";

export const DEFAULT_PAGE_LIMIT = 20;
export const SEARCH_MAX_LENGTH = 100;

export interface CourseFilterState {
  department: string | null;
  onlyWithDemand: boolean;
  onlyInMyList: boolean;
}

export const INITIAL_FILTER_STATE: CourseFilterState = {
  department: null,
  onlyWithDemand: false,
  onlyInMyList: false,
};

export function extractDepartmentCode(courseCode: string): string | null {
  const match = /^(\p{L}+)/u.exec(courseCode.trim());
  const code = match?.[1];
  return code ? code.toLocaleUpperCase("tr-TR") : null;
}

/**
 * Arama karşılaştırması için Türkçe karakterleri, büyük/küçük harfi ve boşluk/noktalama
 * farklarını eşitler: "blg101" ve "BLG 101E" aynı biçime gelir.
 */
export function normalizeSearchText(value: string): string {
  return value
    .replace(/[ıİI]/g, "i")
    .replace(/[şŞ]/g, "s")
    .replace(/[ğĞ]/g, "g")
    .replace(/[üÜ]/g, "u")
    .replace(/[öÖ]/g, "o")
    .replace(/[çÇ]/g, "c")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]/g, "");
}

export function matchesCourseSearch(
  course: components["schemas"]["CourseSummaryOut"],
  query: string,
): boolean {
  const needle = normalizeSearchText(query);
  if (!needle) return true;
  return [course.code, course.name, ...course.instructors].some((value) =>
    normalizeSearchText(value).includes(needle),
  );
}

export function listDepartmentCodes(
  courses: readonly components["schemas"]["CourseSummaryOut"][],
): string[] {
  const codes = new Set<string>();
  for (const course of courses) {
    const department = extractDepartmentCode(course.code);
    if (department) codes.add(department);
  }
  return Array.from(codes).sort((a, b) => a.localeCompare(b, "tr"));
}

export function filterCourses(
  courses: readonly components["schemas"]["CourseSummaryOut"][],
  state: CourseFilterState,
  myDemandIds?: ReadonlySet<number>,
): components["schemas"]["CourseSummaryOut"][] {
  return courses.filter((course) => {
    if (state.department !== null && extractDepartmentCode(course.code) !== state.department) {
      return false;
    }
    if (state.onlyWithDemand && course.demand_count <= 0) {
      return false;
    }
    if (state.onlyInMyList && !myDemandIds?.has(course.id)) {
      return false;
    }
    return true;
  });
}

export function isEmbedPath(pathname: string): boolean {
  return pathname === "/embed" || pathname.startsWith("/embed/");
}

export function catalogBasePath(pathname: string): string {
  return isEmbedPath(pathname) ? "/embed/courses" : "/courses";
}

/** `pathname` o anki konumdur; yalnızca `/embed` öneki için okunur. */
export function courseDetailPath(pathname: string, courseId: number): string {
  return `${catalogBasePath(pathname)}/${courseId}`;
}

/** `pathname` o anki konumdur; yalnızca `/embed` öneki için okunur. */
export function courseCommunityPath(pathname: string, courseId: number): string {
  return `${courseDetailPath(pathname, courseId)}/community`;
}
