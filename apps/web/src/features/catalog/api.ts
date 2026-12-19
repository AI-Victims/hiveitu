import type { components } from "@hiveitu/shared";
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api as catalogApi } from "../../app/api";
import {
  CatalogApiError,
  NETWORK_ERROR_MESSAGE,
  errorMessage,
  extractErrorCode,
} from "./errors";
import { DEFAULT_PAGE_LIMIT } from "./filters";

export { catalogApi };

export type Term = components["schemas"]["TermOut"];
export type CourseSummary = components["schemas"]["CourseSummaryOut"];
export type CourseDetail = components["schemas"]["CourseDetailOut"];
export type Section = components["schemas"]["SectionOut"];
export type InstructorPreference =
  components["schemas"]["InstructorPreferenceOut"];
export type DemandChoice = components["schemas"]["DemandChoiceOut"];
export type MyDemand = components["schemas"]["MyDemandOut"];
export type CoursePage = components["schemas"]["Page_CourseSummaryOut_"];
export type MyDemandPage = components["schemas"]["Page_MyDemandOut_"];

export const catalogKeys = {
  all: ["catalog"] as const,
  currentTerm: () => ["catalog", "current-term"] as const,
  courses: (q: string) => ["catalog", "courses", q] as const,
  courseDetail: (courseId: number) => ["catalog", "course", courseId] as const,
  myDemands: () => ["catalog", "my-demands"] as const,
};

function toApiError(
  error: unknown,
  status: number,
  fallback: string,
): CatalogApiError {
  const code = extractErrorCode(error);
  const resolvedCode = code ?? (status === 403 ? "FORBIDDEN" : null);
  const source =
    resolvedCode && !code ? { error: { code: resolvedCode } } : error;
  return new CatalogApiError(
    status,
    resolvedCode,
    errorMessage(source, fallback),
  );
}

async function wrapNetworkError<T>(fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (err) {
    if (err instanceof CatalogApiError) throw err;
    throw new CatalogApiError(0, "NETWORK_ERROR", NETWORK_ERROR_MESSAGE);
  }
}

export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (
    error instanceof CatalogApiError &&
    error.status >= 400 &&
    error.status < 500
  ) {
    return false;
  }
  return failureCount < 1;
}

function unwrapData<T>(
  result: { data?: T; error?: unknown; response?: Response },
  fallback: string,
): T {
  const status = result.response?.status;
  if (result.error) {
    throw toApiError(result.error, status ?? 400, fallback);
  }
  if (result.data === undefined) {
    throw new CatalogApiError(status ?? 500, null, fallback);
  }
  return result.data;
}

export async function fetchCurrentTerm(): Promise<Term> {
  const result = await wrapNetworkError(() =>
    catalogApi.GET("/api/v1/courses/terms/current"),
  );
  return unwrapData(result, "Güncel dönem bilgisi alınamadı.");
}

export async function fetchCoursesPage({
  q,
  cursor,
  limit = DEFAULT_PAGE_LIMIT,
}: {
  q?: string;
  cursor?: string | null;
  limit?: number;
} = {}): Promise<CoursePage> {
  const trimmedQ = q?.trim();
  const query: { q?: string; cursor?: string; limit: number } = { limit };
  if (trimmedQ) query.q = trimmedQ;
  if (cursor) query.cursor = cursor;

  const result = await wrapNetworkError(() =>
    catalogApi.GET("/api/v1/courses", {
      params: { query },
    }),
  );
  return unwrapData(result, "Ders kataloğu yüklenemedi.");
}

export async function fetchCourseDetail(
  courseId: number,
): Promise<CourseDetail> {
  const result = await wrapNetworkError(() =>
    catalogApi.GET("/api/v1/courses/{course_id}", {
      params: { path: { course_id: courseId } },
    }),
  );
  return unwrapData(result, "Ders detayları yüklenemedi.");
}

export async function fetchMyDemandsPage({
  cursor,
  limit = DEFAULT_PAGE_LIMIT,
}: {
  cursor?: string | null;
  limit?: number;
} = {}): Promise<MyDemandPage> {
  const query: { cursor?: string; limit: number } = { limit };
  if (cursor) query.cursor = cursor;

  const result = await wrapNetworkError(() =>
    catalogApi.GET("/api/v1/courses/demands/me", {
      params: { query },
    }),
  );
  return unwrapData(result, "'Almak istiyorum' listeniz yüklenemedi.");
}

export async function putCourseDemand({
  courseId,
  crn,
}: {
  courseId: number;
  crn: string | null;
}): Promise<MyDemand> {
  const trimmed = crn?.trim();
  const normalizedCrn = trimmed ? trimmed : null;

  const result = await wrapNetworkError(() =>
    catalogApi.PUT("/api/v1/courses/{course_id}/demand", {
      params: { path: { course_id: courseId } },
      body: { crn: normalizedCrn },
    }),
  );
  return unwrapData(result, "İsteğiniz kaydedilemedi.");
}

export async function deleteCourseDemand(courseId: number): Promise<void> {
  const result = await wrapNetworkError(() =>
    catalogApi.DELETE("/api/v1/courses/{course_id}/demand", {
      params: { path: { course_id: courseId } },
    }),
  );
  if (result.error) {
    throw toApiError(
      result.error,
      result.response?.status ?? 400,
      "Ders listenizden çıkarılamadı.",
    );
  }
  if (result.response && !result.response.ok) {
    throw toApiError(
      undefined,
      result.response.status,
      "Ders listenizden çıkarılamadı.",
    );
  }
}

export function useCurrentTerm(enabled = true) {
  return useQuery({
    queryKey: catalogKeys.currentTerm(),
    queryFn: fetchCurrentTerm,
    enabled,
    retry: shouldRetry,
  });
}

export function useCourses(q: string, enabled = true) {
  const normalizedQ = q.trim();
  return useInfiniteQuery({
    queryKey: catalogKeys.courses(normalizedQ),
    queryFn: ({ pageParam }) =>
      fetchCoursesPage({ q: normalizedQ, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    enabled,
    retry: shouldRetry,
  });
}

export function useCourseDetail(courseId: number, enabled = true) {
  return useQuery({
    queryKey: catalogKeys.courseDetail(courseId),
    queryFn: () => fetchCourseDetail(courseId),
    enabled: enabled && Number.isInteger(courseId) && courseId > 0,
    retry: shouldRetry,
  });
}

export function useMyDemands(enabled = true) {
  return useInfiniteQuery({
    queryKey: catalogKeys.myDemands(),
    queryFn: ({ pageParam }) => fetchMyDemandsPage({ cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    enabled,
    retry: shouldRetry,
  });
}

export function useSetDemand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: putCourseDemand,
    onSuccess: async (_data, variables) => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: catalogKeys.courseDetail(variables.courseId),
        }),
        queryClient.invalidateQueries({
          queryKey: ["catalog", "courses"],
        }),
        queryClient.invalidateQueries({
          queryKey: catalogKeys.myDemands(),
        }),
      ]);
    },
  });
}

export function useRemoveDemand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteCourseDemand,
    onSuccess: async (_data, courseId) => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: catalogKeys.courseDetail(courseId),
        }),
        queryClient.invalidateQueries({
          queryKey: ["catalog", "courses"],
        }),
        queryClient.invalidateQueries({
          queryKey: catalogKeys.myDemands(),
        }),
      ]);
    },
  });
}
