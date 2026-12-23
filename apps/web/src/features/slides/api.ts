import type { components } from "@hiveitu/shared";
import {
  queryOptions,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { SlidesApiError, errorCode, errorText, retryOnce } from "./errors";
import { multipart } from "./multipart";

export type Community = components["schemas"]["CommunityOut"];
export type SlideDocument = components["schemas"]["DocumentOut"];
export type Answer = components["schemas"]["AnswerOut"];
export type Question = components["schemas"]["QuestionOut"];
export type Course = components["schemas"]["CourseSummaryOut"];
type AddBody = components["schemas"]["Body_slides_add_course_document"];
type ReplaceBody = components["schemas"]["Body_slides_replace_document_file"];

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
  // 204 (kaldırma) gövdesizdir; diğer yanıtlarda veri yoksa hata sayılır.
  if (result.error !== undefined || (result.data === undefined && result.response?.status !== 204)) {
    throw new SlidesApiError(result.response?.status ?? 0, errorCode(result.error), errorText(result.error));
  }
  return result.data as T;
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

const fetchCourseCommunity = (courseId: number) =>
  call(() =>
    api.GET("/api/v1/communities/courses/{course_id}", {
      params: { path: { course_id: courseId } },
    }),
  );

const courseCommunity = (courseId: number) =>
  queryOptions({
    queryKey: ["slides", "community", courseId],
    queryFn: () => fetchCourseCommunity(courseId),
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
      // `fetchQuery` kullanılmaz: sorgular çevrimdışıyken beklediği için katılma takılır ve bağlantı
      // gelince kullanıcıdan habersiz gönderilirdi (#460).
      const community = await fetchCourseCommunity(courseId);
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

/** Dokümanda paylaşılan sorular: güncel sürüm en çok sorulan önce, önceki sürümler `is_stale` ile sonda. */
export function useDocumentQuestions(documentId: number) {
  return useInfiniteQuery({
    queryKey: ["slides", "questions", documentId],
    queryFn: ({ pageParam }) =>
      call(() =>
        api.GET("/api/v1/slides/documents/{document_id}/questions", {
          params: { path: { document_id: documentId }, query: { cursor: pageParam, limit: PAGE_SIZE } },
        }),
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    retry: retryOnce,
  });
}

/** Cevap üretmek ücretli olabilir: hiçbir durumda otomatik yeniden denenmez. */
export function useAskQuestion(documentId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (question: string) =>
      call(() =>
        api.POST("/api/v1/slides/documents/{document_id}/questions", {
          params: { path: { document_id: documentId } },
          body: { question },
        }),
      ),
    retry: 0,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["slides", "questions", documentId] }),
  });
}

/** Yanlış asistan cevabını moderasyon kuyruğuna bildirir (FR-40). */
export function useReportAnswerMutation(documentId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ qaId, answerVersion, reason }: { qaId: number; answerVersion: number; reason: string }) =>
      call(() =>
        api.POST("/api/v1/reports", {
          body: {
            item_type: "answer",
            item_id: qaId,
            answer_version: answerVersion,
            reason: reason.trim(),
          },
        }),
      ),
    retry: 0,
    onError: (error) => {
      const code = error instanceof SlidesApiError ? error.code : null;
      if (code === "ITEM_REMOVED" || code === "ANSWER_VERSION_OUTDATED") {
        void queryClient.invalidateQueries({ queryKey: ["slides", "questions", documentId] });
      }
    },
  });
}

/** Ders kataloğunda arar; yalnızca ilk sayfa. Sorgu anahtarı terimi içerdiği için geç gelen eski sonuç yenisinin yerine geçmez. */
export function useCourseSearch(term: string) {
  return useQuery({
    queryKey: ["slides", "course-search", term],
    queryFn: () => call(() => api.GET("/api/v1/courses", { params: { query: { q: term, limit: PAGE_SIZE } } })),
    enabled: term !== "",
    retry: retryOnce,
  });
}

export type DocumentUpload = { title: string; file: File };

/**
 * Doküman işlemleri ortak davranışı: otomatik yeniden deneme yok. Başarıda, ağ hatasında (işlem
 * sunucuda tamamlanmış olabilir) ve 404'te liste yenilenir; yetki kalktıysa topluluk yenilenir ki
 * yönetim düğmeleri kaybolsun.
 */
function useDocumentMutation<V, R>(courseId: number, mutationFn: (variables: V) => Promise<R>) {
  const queryClient = useQueryClient();
  const refresh = (key: string) => queryClient.invalidateQueries({ queryKey: ["slides", key, courseId] });
  return useMutation({
    mutationFn,
    retry: 0,
    onSuccess: () => refresh("documents"),
    onError: (error) => {
      const code = error instanceof SlidesApiError ? error.code : null;
      if (code === "NETWORK_ERROR" || code === "DOCUMENT_NOT_FOUND") void refresh("documents");
      if (code === "NOT_COMMUNITY_MODERATOR") void refresh("community");
    },
  });
}

export function useAddDocument(courseId: number) {
  return useDocumentMutation(courseId, ({ title, file }: DocumentUpload) =>
    call(() =>
      api.POST("/api/v1/slides/courses/{course_id}/documents", {
        params: { path: { course_id: courseId } },
        body: multipart<AddBody>({ title, share_consent: "true", file }),
      }),
    ),
  );
}

export function useReplaceDocument(courseId: number, documentId: number) {
  return useDocumentMutation(courseId, ({ title, file }: DocumentUpload) =>
    call(() =>
      api.PUT("/api/v1/slides/documents/{document_id}/file", {
        params: { path: { document_id: documentId } },
        body: multipart<ReplaceBody>({ title, share_consent: "true", file }),
      }),
    ),
  );
}

export function useRemoveDocument(courseId: number, documentId: number) {
  return useDocumentMutation(courseId, () =>
    call(() => api.DELETE("/api/v1/slides/documents/{document_id}", { params: { path: { document_id: documentId } } })),
  );
}
