/**
 * Bildirim merkezi verisi (FR-36, FR-37, ADR-0009 §2). Liste en yeni önce ve cursor ile
 * sayfalıdır (ADR-0008). Okunmamış sayısı sekme görünürken 30 saniyede bir sorulur.
 */
import type { components } from "@hiveitu/shared";
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
} from "@tanstack/react-query";

import { api } from "../../app/api";
import { ensureOk, unwrap } from "./errors";

export type Notification = components["schemas"]["NotificationOut"];
type NotificationPage = components["schemas"]["Page_NotificationOut_"];
type ListData = InfiniteData<NotificationPage, string | null>;

export const PAGE_SIZE = 20;
/** ADR-0009 §2.3: okunmamış sayısı 30 saniyede bir. */
export const UNREAD_POLL_MS = 30_000;

export const notificationKeys = {
  all: ["notifications"] as const,
  list: () => ["notifications", "list"] as const,
  unreadCount: () => ["notifications", "unread-count"] as const,
};

export function useNotificationsQuery() {
  return useInfiniteQuery({
    queryKey: notificationKeys.list(),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<NotificationPage>(
        () =>
          api.GET("/api/v1/notifications", {
            params: {
              query: { limit: PAGE_SIZE, ...(pageParam ? { cursor: pageParam } : {}) },
            },
          }),
        "Bildirimler yüklenemedi.",
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useUnreadCountQuery(enabled: boolean) {
  return useQuery({
    queryKey: notificationKeys.unreadCount(),
    enabled,
    refetchInterval: UNREAD_POLL_MS,
    refetchIntervalInBackground: false,
    queryFn: async () =>
      (
        await unwrap(
          () => api.GET("/api/v1/notifications/unread-count"),
          "Okunmamış bildirim sayısı alınamadı.",
        )
      ).count,
  });
}

/** Önbellekteki sayfalarda eşleşen bildirimleri okundu yapar; listeyi yeniden çekmez. */
function markReadInCache(data: ListData | undefined, match: (n: Notification) => boolean) {
  if (!data) {
    return data;
  }
  return {
    ...data,
    pages: data.pages.map((page) => ({
      ...page,
      items: page.items.map((n) => (match(n) && !n.is_read ? { ...n, is_read: true } : n)),
    })),
  };
}

export function useMarkReadMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (notificationId: number) =>
      ensureOk(
        () =>
          api.POST("/api/v1/notifications/{notification_id}/read", {
            params: { path: { notification_id: notificationId } },
          }),
        "Bildirim okundu olarak işaretlenemedi.",
      ),
    onSuccess: async (_data, notificationId) => {
      const wasUnread = queryClient
        .getQueryData<ListData>(notificationKeys.list())
        ?.pages.some((page) => page.items.some((n) => n.id === notificationId && !n.is_read));
      queryClient.setQueryData<ListData>(notificationKeys.list(), (data) =>
        markReadInCache(data, (n) => n.id === notificationId),
      );
      if (wasUnread) {
        queryClient.setQueryData<number>(notificationKeys.unreadCount(), (count) =>
          count === undefined ? count : Math.max(0, count - 1),
        );
      }
      await queryClient.invalidateQueries({ queryKey: notificationKeys.unreadCount() });
    },
  });
}

export function useMarkAllReadMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      ensureOk(
        () => api.POST("/api/v1/notifications/read-all"),
        "Bildirimler okundu olarak işaretlenemedi.",
      ),
    onSuccess: async () => {
      queryClient.setQueryData<ListData>(notificationKeys.list(), (data) =>
        markReadInCache(data, () => true),
      );
      queryClient.setQueryData(notificationKeys.unreadCount(), 0);
      await queryClient.invalidateQueries({ queryKey: notificationKeys.unreadCount() });
    },
  });
}

/**
 * Konu bildirimleri yalnızca konu kimliğini taşır; web'deki konu adresi topluluk kimliğini de
 * istediği için tıklanınca konu bir kez sorulur.
 */
export async function fetchThreadCommunityId(threadId: number): Promise<number> {
  const thread = await unwrap(
    () =>
      api.GET("/api/v1/communities/threads/{thread_id}", {
        params: { path: { thread_id: threadId } },
      }),
    "Konu bulunamadı.",
  );
  return thread.community_id;
}
