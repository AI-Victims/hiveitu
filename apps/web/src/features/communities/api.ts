import type { components } from "@hiveitu/shared";
import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  type QueryClient,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import {
  CommunitiesApiError,
  errorCode,
  toApiError,
  toNetworkError,
} from "./errors";

export type Community = components["schemas"]["CommunityOut"];
export type Announcement = components["schemas"]["AnnouncementOut"];
export type AnnouncementPage = components["schemas"]["Page_AnnouncementOut_"];
export type CommunityPage = components["schemas"]["Page_CommunityOut_"];
export type Thread = components["schemas"]["ThreadOut"];
export type ThreadPage = components["schemas"]["Page_ThreadOut_"];
export type ThreadCreate = components["schemas"]["ThreadCreate"];
export type Comment = components["schemas"]["CommentOut"];
export type CommentPage = components["schemas"]["CommentPage"];
export type AnnouncementCreate = components["schemas"]["AnnouncementCreate"];
export type Report = components["schemas"]["ReportOut"];
export type CommunityMember = components["schemas"]["CommunityMemberOut"];
export type CommunityMemberPage = components["schemas"]["Page_CommunityMemberOut_"];
type User = components["schemas"]["UserOut"];

export const MEMBER_PAGE_SIZE = 20;
/** Tartışma ve duyuru listelerinde bir sayfa. */
export const LIST_PAGE_SIZE = 50;

export type CommunitiesApi = Pick<typeof api, "GET" | "POST" | "PUT" | "DELETE">;

type Result<T> = { data?: T; error?: unknown; response?: Response };

export const communitiesKeys = {
  all: ["communities"] as const,
  mine: ["communities", "mine"] as const,
  detail: (kind: "course" | "id", id: number) => ["communities", "detail", kind, id] as const,
  announcements: (communityId: number) => ["communities", "announcements", communityId] as const,
  threads: (communityId: number) => ["communities", "threads", communityId] as const,
  thread: (threadId: number) => ["communities", "thread", threadId] as const,
  comments: (threadId: number) => ["communities", "comments", threadId] as const,
  /** Topluluğun bütün üye listeleri (her arama metni). */
  members: (communityId: number) => ["communities", "members", communityId] as const,
  memberSearch: (communityId: number, q: string) => ["communities", "members", communityId, q] as const,
  moderators: (communityId: number) => ["communities", "moderators", communityId] as const,
  me: ["communities", "me"] as const,
  /** Bütün topluluk detayları; `can_moderate` burada gelir. */
  details: ["communities", "detail"] as const,
};

export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof CommunitiesApiError && error.status >= 400 && error.status < 500) {
    return false;
  }
  return failureCount < 1;
}

async function unwrap<T>(
  call: () => Promise<Result<T>>,
  fallback: string,
): Promise<T> {
  let result: Result<T>;
  try {
    result = await call();
  } catch {
    throw toNetworkError();
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toApiError(result.error, result.response, fallback);
  }
  return result.data;
}

async function unwrapNoContent(
  call: () => Promise<{ error?: unknown; response?: Response }>,
  fallback: string,
): Promise<void> {
  let result: { error?: unknown; response?: Response };
  try {
    result = await call();
  } catch {
    throw toNetworkError();
  }
  if (result.error !== undefined || result.response?.ok === false) {
    throw toApiError(result.error, result.response, fallback);
  }
}

export function fetchMyCommunities(
  client: CommunitiesApi = api,
  cursor?: string,
): Promise<CommunityPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/mine", {
        params: { query: { cursor, limit: 50 } },
      }) as Promise<Result<CommunityPage>>,
    "Topluluklar yüklenemedi.",
  );
}

export function fetchCommunityByCourse(
  courseId: number,
  client: CommunitiesApi = api,
): Promise<Community> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/courses/{course_id}", {
        params: { path: { course_id: courseId } },
      }) as Promise<Result<Community>>,
    "Topluluk yüklenemedi.",
  );
}

export function fetchCommunity(
  communityId: number,
  client: CommunitiesApi = api,
): Promise<Community> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/{community_id}", {
        params: { path: { community_id: communityId } },
      }) as Promise<Result<Community>>,
    "Topluluk yüklenemedi.",
  );
}

export function fetchAnnouncements(
  communityId: number,
  cursor?: string,
  client: CommunitiesApi = api,
): Promise<AnnouncementPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/{community_id}/announcements", {
        params: {
          path: { community_id: communityId },
          query: { limit: LIST_PAGE_SIZE, ...(cursor ? { cursor } : {}) },
        },
      }) as Promise<Result<AnnouncementPage>>,
    "Duyurular yüklenemedi.",
  );
}

export function createAnnouncement(
  communityId: number,
  payload: AnnouncementCreate,
  client: CommunitiesApi = api,
): Promise<Announcement> {
  return unwrap(
    () =>
      client.POST("/api/v1/communities/{community_id}/announcements", {
        params: { path: { community_id: communityId } },
        body: payload,
      }) as Promise<Result<Announcement>>,
    "Duyuru yayımlanamadı.",
  );
}

export function joinCommunity(
  communityId: number,
  client: CommunitiesApi = api,
): Promise<Community> {
  return unwrap(
    () =>
      client.PUT("/api/v1/communities/{community_id}/membership", {
        params: { path: { community_id: communityId } },
      }) as Promise<Result<Community>>,
    "Topluluğa katılınamadı.",
  );
}

export function leaveCommunity(
  communityId: number,
  client: CommunitiesApi = api,
): Promise<void> {
  return unwrapNoContent(
    () =>
      client.DELETE("/api/v1/communities/{community_id}/membership", {
        params: { path: { community_id: communityId } },
      }) as Promise<{ error?: unknown; response?: Response }>,
    "Topluluktan ayrılınamadı.",
  );
}

export function fetchThreads(
  communityId: number,
  cursor?: string,
  client: CommunitiesApi = api,
): Promise<ThreadPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/{community_id}/threads", {
        params: {
          path: { community_id: communityId },
          query: { limit: LIST_PAGE_SIZE, ...(cursor ? { cursor } : {}) },
        },
      }) as Promise<Result<ThreadPage>>,
    "Başlıklar yüklenemedi.",
  );
}

export function createThread(
  communityId: number,
  payload: ThreadCreate,
  client: CommunitiesApi = api,
): Promise<Thread> {
  return unwrap(
    () =>
      client.POST("/api/v1/communities/{community_id}/threads", {
        params: { path: { community_id: communityId } },
        body: payload,
      }) as Promise<Result<Thread>>,
    "Tartışma başlığı açılamadı.",
  );
}

export function fetchThread(
  threadId: number,
  client: CommunitiesApi = api,
): Promise<Thread> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/threads/{thread_id}", {
        params: { path: { thread_id: threadId } },
      }) as Promise<Result<Thread>>,
    "Başlık yüklenemedi.",
  );
}

export function fetchComments(
  threadId: number,
  options: { since?: string; cursor?: string; limit?: number } = {},
  client: CommunitiesApi = api,
): Promise<CommentPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/threads/{thread_id}/comments", {
        params: {
          path: { thread_id: threadId },
          query: {
            limit: options.limit ?? 30,
            ...(options.since !== undefined ? { since: options.since } : {}),
            ...(options.cursor !== undefined ? { cursor: options.cursor } : {}),
          },
        },
      }) as Promise<Result<CommentPage>>,
    "Yorumlar yüklenemedi.",
  );
}

export function createComment(
  threadId: number,
  body: string,
  client: CommunitiesApi = api,
): Promise<Comment> {
  return unwrap(
    () =>
      client.POST("/api/v1/communities/threads/{thread_id}/comments", {
        params: { path: { thread_id: threadId } },
        body: { body },
      }) as Promise<Result<Comment>>,
    "Yorum gönderilemedi.",
  );
}

export function fetchMembers(
  communityId: number,
  options: { q?: string; cursor?: string } = {},
  client: CommunitiesApi = api,
): Promise<CommunityMemberPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/{community_id}/members", {
        params: {
          path: { community_id: communityId },
          query: {
            limit: MEMBER_PAGE_SIZE,
            ...(options.q ? { q: options.q } : {}),
            ...(options.cursor ? { cursor: options.cursor } : {}),
          },
        },
      }) as Promise<Result<CommunityMemberPage>>,
    "Üyeler yüklenemedi.",
  );
}

/** Topluluğun moderatörleri; topluluğa üye olmayanlar da gelir (#407). */
export function fetchModerators(
  communityId: number,
  cursor?: string,
  client: CommunitiesApi = api,
): Promise<CommunityMemberPage> {
  return unwrap(
    () =>
      client.GET("/api/v1/communities/{community_id}/moderators", {
        params: {
          path: { community_id: communityId },
          query: { limit: MEMBER_PAGE_SIZE, ...(cursor ? { cursor } : {}) },
        },
      }) as Promise<Result<CommunityMemberPage>>,
    "Moderatörler yüklenemedi.",
  );
}

/** Yöneticinin moderatör ataması; kullanıcıda moderatör rolü yoksa sunucu onu da verir (FR-43). */
export function setModerator(
  communityId: number,
  userId: number,
  assign: boolean,
  client: CommunitiesApi = api,
): Promise<void> {
  const path = "/api/v1/communities/{community_id}/moderators/{user_id}" as const;
  const options = { params: { path: { community_id: communityId, user_id: userId } } };
  return unwrapNoContent(
    () => (assign ? client.PUT(path, options) : client.DELETE(path, options)),
    assign ? "Moderatör atanamadı." : "Moderatörlük kaldırılamadı.",
  );
}

/** Listesi sabitlenebilen türler; `communitiesKeys`'teki liste anahtarlarıyla aynı ad. */
export type PinKind = "announcements" | "threads";

/** Duyuru ya da tartışmayı sabitler veya sabitlemesini kaldırır (#424). */
export function setPinned(
  kind: PinKind,
  communityId: number,
  itemId: number,
  pinned: boolean,
  client: CommunitiesApi = api,
): Promise<void> {
  const call = () => {
    if (kind === "announcements") {
      const path = "/api/v1/communities/{community_id}/announcements/{announcement_id}/pin" as const;
      const options = { params: { path: { community_id: communityId, announcement_id: itemId } } };
      return pinned ? client.PUT(path, options) : client.DELETE(path, options);
    }
    const path = "/api/v1/communities/{community_id}/threads/{thread_id}/pin" as const;
    const options = { params: { path: { community_id: communityId, thread_id: itemId } } };
    return pinned ? client.PUT(path, options) : client.DELETE(path, options);
  };
  return unwrapNoContent(call, pinned ? "Sabitlenemedi." : "Sabitleme kaldırılamadı.");
}

/** Başlık veya yorumu gerekçesiyle moderasyon kuyruğuna bildirir (FR-40). */
export function reportContent(
  itemType: "thread" | "comment",
  itemId: number,
  reason: string,
  client: CommunitiesApi = api,
): Promise<Report> {
  return unwrap(
    () =>
      client.POST("/api/v1/reports", {
        body: { item_type: itemType, item_id: itemId, reason: reason.trim() },
      }) as Promise<Result<Report>>,
    "Bildirim gönderilemedi.",
  );
}

export function useMyCommunitiesQuery() {
  return useQuery({
    queryKey: communitiesKeys.mine,
    queryFn: () => fetchMyCommunities(),
    retry: shouldRetry,
  });
}

export function useCommunityQuery(params: {
  courseId?: number | null;
  communityId?: number | null;
}) {
  const { courseId = null, communityId = null } = params;
  const validCourse = courseId !== null && Number.isInteger(courseId) && courseId > 0;
  const validCommunity = communityId !== null && Number.isInteger(communityId) && communityId > 0;
  const kind = validCourse ? "course" : "id";
  const id = validCourse ? (courseId as number) : (communityId as number);
  return useQuery({
    queryKey: communitiesKeys.detail(kind, id),
    enabled: validCourse || validCommunity,
    queryFn: () =>
      validCourse ? fetchCommunityByCourse(courseId as number) : fetchCommunity(communityId as number),
    retry: shouldRetry,
  });
}

/**
 * Sayfaları tek listede toplar. Sıra istekler arasında değişebilir (son etkinlik, sabitleme) ve bir
 * öğe iki sayfada gelebilir; sonraki sayfa daha yeni bir yanıttır, oradaki kalır.
 */
export function uniqueItems<T extends { id: number }>(pages: { items: T[] }[] | undefined): T[] {
  const byId = new Map<number, T>();
  for (const item of pages?.flatMap((page) => page.items) ?? []) {
    byId.delete(item.id);
    byId.set(item.id, item);
  }
  return [...byId.values()];
}

export function useAnnouncementsQuery(communityId: number | null) {
  return useInfiniteQuery({
    queryKey: communitiesKeys.announcements(communityId ?? 0),
    enabled: communityId !== null && communityId > 0,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => fetchAnnouncements(communityId as number, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    retry: shouldRetry,
  });
}

export function useThreadsQuery(communityId: number | null, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: communitiesKeys.threads(communityId ?? 0),
    enabled: enabled && communityId !== null && communityId > 0,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => fetchThreads(communityId as number, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    retry: shouldRetry,
  });
}

export function useThreadQuery(threadId: number | null) {
  return useQuery({
    queryKey: communitiesKeys.thread(threadId ?? 0),
    enabled: threadId !== null && threadId > 0,
    queryFn: () => fetchThread(threadId as number),
    retry: shouldRetry,
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
}

export function useCreateAnnouncementMutation(communityId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AnnouncementCreate) => createAnnouncement(communityId, payload),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: communitiesKeys.announcements(communityId) }),
  });
}

export function useJoinCommunityMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (communityId: number) => joinCommunity(communityId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: communitiesKeys.all }),
  });
}

export function useLeaveCommunityMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (communityId: number) => leaveCommunity(communityId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: communitiesKeys.all }),
  });
}

export function useCreateThreadMutation(communityId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ThreadCreate) => createThread(communityId, payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: communitiesKeys.threads(communityId) }),
  });
}

export function useCreateCommentMutation(threadId: number) {
  return useMutation({
    mutationFn: (body: string) => createComment(threadId, body),
  });
}

export function useMembersQuery(communityId: number, q: string) {
  return useInfiniteQuery({
    queryKey: communitiesKeys.memberSearch(communityId, q),
    // Yeni arama yüklenirken önceki sonuçlar ekranda kalır.
    placeholderData: keepPreviousData,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => fetchMembers(communityId, { q, cursor: pageParam }),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    retry: shouldRetry,
  });
}

export function useModeratorsQuery(communityId: number) {
  return useInfiniteQuery({
    queryKey: communitiesKeys.moderators(communityId),
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => fetchModerators(communityId, pageParam),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    retry: shouldRetry,
  });
}

/** Moderatör değişince hem üye listeleri hem moderatör listesi eskir. */
function invalidateMemberLists(queryClient: QueryClient, communityId: number): void {
  void queryClient.invalidateQueries({ queryKey: communitiesKeys.members(communityId) });
  void queryClient.invalidateQueries({ queryKey: communitiesKeys.moderators(communityId) });
}

/**
 * Oturumdaki kişi yönetici mi? Yalnızca görünürlük için; yetkiyi her zaman sunucu denetler.
 * Yanıt gelene kadar ve sorgu hata verirse `false`.
 */
export function useIsAdmin(enabled: boolean): boolean {
  const me = useQuery({
    queryKey: communitiesKeys.me,
    enabled,
    queryFn: () =>
      unwrap<User>(
        () => api.GET("/api/v1/users/me") as Promise<Result<User>>,
        "Kullanıcı bilgileri alınamadı.",
      ),
    retry: shouldRetry,
  });
  return enabled && me.isSuccess && me.data.roles.includes("admin");
}

export function useSetModeratorMutation(communityId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, assign }: { userId: number; assign: boolean }) =>
      setModerator(communityId, userId, assign),
    onSuccess: () => invalidateMemberLists(queryClient, communityId),
    onError: (error) => {
      // Yönetici yetkisi bu arada kalktıysa düğmeler gizlenir.
      if (errorCode(error) === "FORBIDDEN") {
        void queryClient.invalidateQueries({ queryKey: communitiesKeys.me });
      }
      // Kişi ya da topluluk artık yoksa listeler de eskidi.
      if (error instanceof CommunitiesApiError && error.status === 404) {
        invalidateMemberLists(queryClient, communityId);
      }
    },
  });
}

export function useSetPinnedMutation(kind: PinKind, communityId: number) {
  const queryClient = useQueryClient();
  const reloadList = () =>
    queryClient.invalidateQueries({ queryKey: communitiesKeys[kind](communityId) });
  return useMutation({
    mutationFn: ({ itemId, pinned }: { itemId: number; pinned: boolean }) =>
      setPinned(kind, communityId, itemId, pinned),
    // Beklenir: yeni sıra gelene kadar düğmeler kapalı kalır.
    onSuccess: reloadList,
    onError: (error) => {
      if (!(error instanceof CommunitiesApiError)) return;
      // Yetki bu arada kalktıysa düğmeler gizlenir.
      if (error.status === 403) {
        void queryClient.invalidateQueries({ queryKey: communitiesKeys.details });
      }
      // Öğe kaldırılmış ya da başkası sabitlemiş: ekrandaki liste eskidi.
      if (error.status === 404 || error.status === 409) void reloadList();
    },
  });
}
