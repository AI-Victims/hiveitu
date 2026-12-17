/**
 * Bildirim merkezi verisi (FR-36, FR-37, ADR-0009 §2). Liste en yeni önce ve cursor ile
 * sayfalıdır (ADR-0008); okunmamış sayısı ön plandayken 30 saniyede bir sorulur.
 */
import type { components } from "@hiveitu/shared";
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
} from "@tanstack/react-query";

import { getApi } from "@/lib/api";

import { ensureOk, unwrap } from "./errors";

export type Notification = components["schemas"]["NotificationOut"];
type NotificationPage = components["schemas"]["Page_NotificationOut_"];

export const PAGE_SIZE = 20;
/** ADR-0009 §2.3: okunmamış sayısı 30 saniyede bir. */
export const UNREAD_POLL_MS = 30_000;

export const notificationKeys = {
  all: ["notifications"] as const,
  list: () => ["notifications", "list"] as const,
  unreadCount: () => ["notifications", "unread-count"] as const,
};

async function fetchPage(cursor: string | null): Promise<NotificationPage> {
  const query: { limit: number; cursor?: string } = { limit: PAGE_SIZE };
  if (cursor) query.cursor = cursor;
  const result = await getApi().GET("/api/v1/notifications", { params: { query } });
  return unwrap(result, "Bildirimler yüklenemedi.");
}

async function fetchUnreadCount(): Promise<number> {
  const result = await getApi().GET("/api/v1/notifications/unread-count");
  return unwrap(result, "Okunmamış bildirim sayısı alınamadı.").count;
}

async function markRead(notificationId: number): Promise<void> {
  const result = await getApi().POST("/api/v1/notifications/{notification_id}/read", {
    params: { path: { notification_id: notificationId } },
  });
  ensureOk(result, "Bildirim okundu olarak işaretlenemedi.");
}

async function markAllRead(): Promise<void> {
  const result = await getApi().POST("/api/v1/notifications/read-all");
  ensureOk(result, "Bildirimler okundu olarak işaretlenemedi.");
}

export function useNotifications() {
  return useInfiniteQuery({
    queryKey: notificationKeys.list(),
    queryFn: ({ pageParam }) => fetchPage(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useUnreadCount() {
  return useQuery({
    queryKey: notificationKeys.unreadCount(),
    queryFn: fetchUnreadCount,
    refetchInterval: UNREAD_POLL_MS,
  });
}

type ListData = InfiniteData<NotificationPage, string | null>;

/** Önbellekteki sayfalarda eşleşen bildirimleri okundu yapar; listeyi yeniden çekmez. */
function markReadInCache(data: ListData | undefined, match: (n: Notification) => boolean) {
  if (!data) return data;
  return {
    ...data,
    pages: data.pages.map((page) => ({
      ...page,
      items: page.items.map((n) => (match(n) && !n.is_read ? { ...n, is_read: true } : n)),
    })),
  };
}

export function useMarkRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: markRead,
    onSuccess: async (_data, notificationId) => {
      queryClient.setQueryData<ListData>(notificationKeys.list(), (data) =>
        markReadInCache(data, (n) => n.id === notificationId),
      );
      await queryClient.invalidateQueries({ queryKey: notificationKeys.unreadCount() });
    },
  });
}

export function useMarkAllRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: markAllRead,
    onSuccess: async () => {
      queryClient.setQueryData<ListData>(notificationKeys.list(), (data) =>
        markReadInCache(data, () => true),
      );
      queryClient.setQueryData(notificationKeys.unreadCount(), 0);
      await queryClient.invalidateQueries({ queryKey: notificationKeys.unreadCount() });
    },
  });
}
