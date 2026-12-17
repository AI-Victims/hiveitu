import type { components } from "@hiveitu/shared";
import {
  queryOptions,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { SlidesApiError, errorCode, retryOnce } from "./errors";

export type Community = components["schemas"]["CommunityOut"];
export type SlideDocument = components["schemas"]["DocumentOut"];
export type Answer = components["schemas"]["AnswerOut"];

const PAGE_SIZE = 20;

type Result<T> = { data?: T; error?: unknown; response?: Response };

/** İstemci sonucunu veriye çevirir; hata kodu ve HTTP durumu `SlidesApiError`'da taşınır. */
async function call<T>(request: () => Promise<Result<T>>): Promise<T> {
  let result: Result<T>;
  try {
    result = await request();
  } catch {
    throw new SlidesApiError(0, "NETWORK_ERROR");
  }
  if (result.error !== undefined || result.data === undefined) {
    throw new SlidesApiError(result.response?.status ?? 0, errorCode(result.error));
  }
  return result.data;
}

const nextCursor = (page: { next_cursor?: string | null }) => page.next_cursor ?? undefined;

export function useMyCommunities() {
  return useInfiniteQuery({
    queryKey: ["slides", "communities"],
    queryFn: ({ pageParam }) =>
      call(() =>
        api.GET("/api/v1/communities/mine", {
          params: { query: { cursor: pageParam, limit: PAGE_SIZE } },
        }),
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    retry: retryOnce,
  });
}

export function useCourseDocuments(courseId: number) {
  return useInfiniteQuery({
    queryKey: ["slides", "documents", courseId],
    queryFn: ({ pageParam }) =>
      call(() =>
        api.GET("/api/v1/slides/courses/{course_id}/documents", {
          params: { path: { course_id: courseId }, query: { cursor: pageParam, limit: PAGE_SIZE } },
        }),
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    retry: retryOnce,
  });
}

const courseCommunity = (courseId: number) =>
  queryOptions({
    queryKey: ["slides", "community", courseId],
    queryFn: () =>
      call(() =>
        api.GET("/api/v1/communities/courses/{course_id}", {
          params: { path: { course_id: courseId } },
        }),
      ),
    retry: retryOnce,
  });

export function useCourseCommunity(courseId: number) {
  return useQuery(courseCommunity(courseId));
}

/** Dersin topluluğunu bulur, katılır ve slayt sorgularını yeniler. Yalnızca öğrenciler katılabilir. */
export function useJoinCourseCommunity(courseId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const community = await queryClient.fetchQuery(courseCommunity(courseId));
      return call(() =>
        api.PUT("/api/v1/communities/{community_id}/membership", {
          params: { path: { community_id: community.id } },
        }),
      );
    },
    retry: 0,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["slides"] }),
  });
}

/** Cevap üretmek ücretli olabilir: hiçbir durumda otomatik yeniden denenmez. */
export function useAskQuestion(documentId: number) {
  return useMutation({
    mutationFn: (question: string) =>
      call(() =>
        api.POST("/api/v1/slides/documents/{document_id}/questions", {
          params: { path: { document_id: documentId } },
          body: { question },
        }),
      ),
    retry: 0,
  });
}
