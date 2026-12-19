import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../app/api";
import {
  deleteCourseDemand,
  fetchCourseDetail,
  fetchCoursesPage,
  fetchCurrentTerm,
  fetchMyDemandsPage,
  putCourseDemand,
  shouldRetry,
} from "./api";
import { CatalogApiError, NETWORK_ERROR_MESSAGE } from "./errors";

vi.mock("../../app/api", () => ({
  api: {
    GET: vi.fn(),
    PUT: vi.fn(),
    DELETE: vi.fn(),
  },
}));

beforeEach(() => {
  vi.clearAllMocks();
});

describe("catalog api client functions", () => {
  it("fetches current term and passes query params cleanly to list_courses", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      data: { code: "2026-2027-bahar", name: "2026–2027 Bahar" },
      response: { status: 200, ok: true },
    } as never);

    const term = await fetchCurrentTerm();
    expect(term).toEqual({ code: "2026-2027-bahar", name: "2026–2027 Bahar" });
    expect(api.GET).toHaveBeenCalledWith("/api/v1/courses/terms/current");

    vi.mocked(api.GET).mockResolvedValueOnce({
      data: { items: [], next_cursor: "c2" },
      response: { status: 200, ok: true },
    } as never);

    await fetchCoursesPage({ q: "  BLG 411E  ", cursor: "c1", limit: 20 });
    expect(api.GET).toHaveBeenLastCalledWith("/api/v1/courses", {
      params: { query: { q: "BLG 411E", cursor: "c1", limit: 20 } },
    });

    vi.mocked(api.GET).mockResolvedValueOnce({
      data: { items: [], next_cursor: null },
      response: { status: 200, ok: true },
    } as never);

    await fetchCoursesPage({ q: "   ", cursor: null });
    expect(api.GET).toHaveBeenLastCalledWith("/api/v1/courses", {
      params: { query: { limit: 20 } },
    });
  });

  it("throws CatalogApiError with code COURSE_LIST_NOT_AVAILABLE on 404", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      error: {
        error: {
          code: "COURSE_LIST_NOT_AVAILABLE",
          message: "Bu dönemin ders listesi henüz yüklenmedi.",
        },
      },
      response: { status: 404, ok: false },
    } as never);

    await expect(fetchCoursesPage()).rejects.toMatchObject({
      name: "CatalogApiError",
      status: 404,
      code: "COURSE_LIST_NOT_AVAILABLE",
      userMessage: "Bu dönemin ders listesi henüz yüklenmedi.",
    });
  });

  it("fetches course detail and my demands page", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      data: {
        id: 5,
        code: "BLG 411E",
        name: "Yazılım Mühendisliği",
        term: { code: "2026-2027-bahar", name: "2026–2027 Bahar" },
        sections: [{ crn: "21345", instructor: "Ayşe Yılmaz" }],
        demand_count: 3,
        instructor_preferences: [{ instructor: "Ayşe Yılmaz", count: 2 }],
        my_demand: null,
      },
      response: { status: 200, ok: true },
    } as never);

    const detail = await fetchCourseDetail(5);
    expect(detail.code).toBe("BLG 411E");
    expect(api.GET).toHaveBeenCalledWith("/api/v1/courses/{course_id}", {
      params: { path: { course_id: 5 } },
    });

    vi.mocked(api.GET).mockResolvedValueOnce({
      data: { items: [], next_cursor: null },
      response: { status: 200, ok: true },
    } as never);

    await fetchMyDemandsPage({ cursor: "c9", limit: 15 });
    expect(api.GET).toHaveBeenLastCalledWith("/api/v1/courses/demands/me", {
      params: { query: { cursor: "c9", limit: 15 } },
    });
  });

  it("sends crn when provided and normalizes empty strings to null in putCourseDemand", async () => {
    vi.mocked(api.PUT).mockResolvedValue({
      data: {
        course_id: 1,
        code: "BLG 101E",
        name: "Giriş",
        is_active: true,
        crn: "21345",
        instructor: "Ayşe Yılmaz",
        demand_count: 1,
      },
      response: { status: 200, ok: true },
    } as never);

    await putCourseDemand({ courseId: 1, crn: " 21345 " });
    expect(api.PUT).toHaveBeenLastCalledWith(
      "/api/v1/courses/{course_id}/demand",
      {
        params: { path: { course_id: 1 } },
        body: { crn: "21345" },
      },
    );

    await putCourseDemand({ courseId: 1, crn: null });
    expect(api.PUT).toHaveBeenLastCalledWith(
      "/api/v1/courses/{course_id}/demand",
      {
        params: { path: { course_id: 1 } },
        body: { crn: null },
      },
    );

    await putCourseDemand({ courseId: 1, crn: "   " });
    expect(api.PUT).toHaveBeenLastCalledWith(
      "/api/v1/courses/{course_id}/demand",
      {
        params: { path: { course_id: 1 } },
        body: { crn: null },
      },
    );
  });

  it("handles 204 No Content and 403/network errors on deleteCourseDemand", async () => {
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    await expect(deleteCourseDemand(9)).resolves.toBeUndefined();
    expect(api.DELETE).toHaveBeenCalledWith(
      "/api/v1/courses/{course_id}/demand",
      {
        params: { path: { course_id: 9 } },
      },
    );

    vi.mocked(api.DELETE).mockResolvedValueOnce({
      error: { error: { code: "FORBIDDEN", message: "Yetkisiz" } },
      response: { status: 403, ok: false },
    } as never);

    await expect(deleteCourseDemand(9)).rejects.toMatchObject({
      status: 403,
      code: "FORBIDDEN",
    });

    vi.mocked(api.DELETE).mockRejectedValueOnce(
      new TypeError("Failed to fetch"),
    );
    await expect(deleteCourseDemand(9)).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
      userMessage: NETWORK_ERROR_MESSAGE,
    });
  });

  it("does not retry 4xx CatalogApiError but retries once for network/5xx errors", () => {
    expect(
      shouldRetry(0, new CatalogApiError(404, "COURSE_NOT_FOUND", "Yok")),
    ).toBe(false);
    expect(shouldRetry(0, new CatalogApiError(403, "FORBIDDEN", "Yasak"))).toBe(
      false,
    );
    expect(
      shouldRetry(0, new CatalogApiError(500, "INTERNAL_ERROR", "Hata")),
    ).toBe(true);
    expect(
      shouldRetry(1, new CatalogApiError(500, "INTERNAL_ERROR", "Hata")),
    ).toBe(false);
  });
});
