import { describe, expect, it } from "vitest";

import type { CourseSummary } from "./api";
import {
  INITIAL_FILTER_STATE,
  catalogBasePath,
  courseCommunityPath,
  courseDetailPath,
  extractDepartmentCode,
  filterCourses,
  isEmbedPath,
  listDepartmentCodes,
  matchesCourseSearch,
  normalizeSearchText,
} from "./filters";

const sampleCourses: CourseSummary[] = [
  {
    id: 1,
    code: "BLG 411E",
    name: "Yazılım Mühendisliği",
    instructors: ["Ayşe Yılmaz"],
    demand_count: 12,
  },
  {
    id: 2,
    code: "MAT 103",
    name: "Matematik I",
    instructors: ["Mehmet Demir"],
    demand_count: 0,
  },
  {
    id: 3,
    code: "ÇEV 201",
    name: "Çevre Kimyası",
    instructors: ["Zeynep Kaya"],
    demand_count: 4,
  },
  {
    id: 4,
    code: "blg 101e",
    name: "Bilgisayara Giriş",
    instructors: [],
    demand_count: 3,
  },
];

describe("catalog filters and route helpers", () => {
  it("extracts uppercase department prefixes and sorts uniquely in Turkish", () => {
    expect(extractDepartmentCode("BLG 411E")).toBe("BLG");
    expect(extractDepartmentCode("  mat103  ")).toBe("MAT");
    expect(extractDepartmentCode("çev 201")).toBe("ÇEV");
    expect(extractDepartmentCode("101")).toBeNull();

    expect(listDepartmentCodes(sampleCourses)).toEqual(["BLG", "ÇEV", "MAT"]);
  });

  it("filters courses by department, demand count, and my-list membership", () => {
    const myIds = new Set([1, 2]);

    expect(filterCourses(sampleCourses, INITIAL_FILTER_STATE, myIds)).toHaveLength(4);

    expect(
      filterCourses(
        sampleCourses,
        { department: "BLG", onlyWithDemand: false, onlyInMyList: false },
        myIds,
      ).map((c) => c.id),
    ).toEqual([1, 4]);

    expect(
      filterCourses(
        sampleCourses,
        { department: null, onlyWithDemand: true, onlyInMyList: false },
        myIds,
      ).map((c) => c.id),
    ).toEqual([1, 3, 4]);

    expect(
      filterCourses(
        sampleCourses,
        { department: null, onlyWithDemand: true, onlyInMyList: true },
        myIds,
      ).map((c) => c.id),
    ).toEqual([1]);
  });

  it("detects embed paths and preserves the /embed prefix in course links", () => {
    expect(isEmbedPath("/embed")).toBe(true);
    expect(isEmbedPath("/embed/courses")).toBe(true);
    expect(isEmbedPath("/courses")).toBe(false);
    expect(isEmbedPath("/embedded")).toBe(false);

    expect(catalogBasePath("/courses/12")).toBe("/courses");
    expect(catalogBasePath("/embed/courses/12")).toBe("/embed/courses");

    expect(courseDetailPath("/courses", 7)).toBe("/courses/7");
    expect(courseDetailPath("/embed/courses", 7)).toBe("/embed/courses/7");
  });

  it("builds the course community path and preserves the /embed prefix", () => {
    expect(courseCommunityPath("/courses/7", 7)).toBe("/courses/7/community");
    expect(courseCommunityPath("/embed/courses/7", 7)).toBe(
      "/embed/courses/7/community",
    );
  });

  it("normalizes Turkish characters, case, and whitespace for course search", () => {
    expect(normalizeSearchText("BLG 101E")).toBe("blg101e");
    expect(matchesCourseSearch(sampleCourses[3]!, "blg101")).toBe(true);
    expect(matchesCourseSearch(sampleCourses[0]!, "yazilim")).toBe(true);
    expect(matchesCourseSearch(sampleCourses[2]!, "CEV 201")).toBe(true);
    expect(matchesCourseSearch(sampleCourses[0]!, "matematik")).toBe(false);
  });
});
