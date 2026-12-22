import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { ModerationApiError, NETWORK_ERROR, STALE_CODES, toModerationApiError } from "./errors";
import { type QueueFilters, toQuery } from "./filters";

export type QueueItem = components["schemas"]["QueueItemOut"];
export type UncheckedItem = components["schemas"]["UncheckedItemOut"];
export type ItemState = components["schemas"]["ItemState"];
export type ItemType = components["schemas"]["ItemType"];
type User = components["schemas"]["UserOut"];
type QueuePage = components["schemas"]["Page_QueueItemOut_"];
type UncheckedPage = components["schemas"]["Page_UncheckedItemOut_"];

export const moderationKeys = {
  all: ["admin", "moderation"] as const,
  me: ["admin", "moderation", "me"] as const,
  queues: () => [...moderationKeys.all, "queue"] as const,
  queue: (state: ItemState | null, filters: QueueFilters) =>
    [...moderationKeys.queues(), state ?? "all", filters] as const,
  unchecked: () => [...moderationKeys.all, "unchecked"] as const,
};

const PAGE_SIZE = 20;

interface ApiResult<T> {
  data?: T;
  error?: unknown;
  response?: Response;
}

async function unwrap<T>(call: () => Promise<ApiResult<T>>): Promise<T> {
  let result: ApiResult<T>;
  try {
    result = await call();
  } catch {
    throw new ModerationApiError(null, NETWORK_ERROR);
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toModerationApiError(result.error, result.response?.status);
  }
  return result.data;
}

/** Yalnızca görünürlük için; yetkiyi her zaman sunucu denetler. */
export function canModerate(user: User | undefined): boolean {
  return Boolean(user?.roles.some((role) => role === "community_moderator" || role === "admin"));
}

export function useMe() {
  return useQuery({
    queryKey: moderationKeys.me,
    staleTime: 60_000,
    queryFn: () => unwrap<User>(() => api.GET("/api/v1/users/me")),
  });
}

export function useQueue(state: ItemState | null, filters: QueueFilters, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: moderationKeys.queue(state, filters),
    enabled,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<QueuePage>(() =>
        api.GET("/api/v1/moderation/queue", {
          params: {
            query: {
              limit: PAGE_SIZE,
              ...(state ? { state } : {}),
              ...toQuery(filters),
              ...(pageParam ? { cursor: pageParam } : {}),
            },
          },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useUnchecked(enabled: boolean) {
  return useInfiniteQuery({
    queryKey: moderationKeys.unchecked(),
    enabled,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<UncheckedPage>(() =>
        api.GET("/api/v1/moderation/unchecked", {
          params: { query: { limit: PAGE_SIZE, ...(pageParam ? { cursor: pageParam } : {}) } },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

function useRefreshLists() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: moderationKeys.queues() }),
      queryClient.invalidateQueries({ queryKey: moderationKeys.unchecked() }),
    ]);
}

/** Başarılı kararda ya da kayıt bu arada değiştiyse (404/409) iki liste de yenilenir. */
function useRefreshingMutation<T>(call: (id: number) => Promise<ApiResult<T>>) {
  const refresh = useRefreshLists();
  return useMutation({
    mutationFn: (id: number) => unwrap<T>(() => call(id)),
    onSuccess: refresh,
    onError: (error) => {
      if (error instanceof ModerationApiError && error.code && STALE_CODES.has(error.code)) return refresh();
    },
  });
}

const removeCall = (id: number) =>
  api.POST("/api/v1/moderation/items/{moderation_item_id}/remove", {
    params: { path: { moderation_item_id: id } },
  });

const dismissCall = (id: number) =>
  api.POST("/api/v1/moderation/items/{moderation_item_id}/dismiss", {
    params: { path: { moderation_item_id: id } },
  });

export function useRemoveItem() {
  return useRefreshingMutation(removeCall);
}

export function useDismissItem() {
  return useRefreshingMutation(dismissCall);
}

export type BulkAction = "remove" | "dismiss";
export type BulkResult = {
  action: BulkAction;
  done: number;
  failed: { id: number; error: unknown }[];
  /** Ağ ya da oturum hatasından sonra hiç gönderilmeyenler. */
  skipped: number[];
};
type BulkRequest = { action: BulkAction; ids: number[]; onProgress: (finished: number) => void };

/** Sonraki istekler de aynı hatayı alır: bağlantı ya da oturum yok. */
function stopsBulk(error: unknown): boolean {
  return error instanceof ModerationApiError && (error.code === NETWORK_ERROR || error.status === 401);
}

/**
 * Öğeleri sırayla işler. Bir öğenin hatası diğerlerini durdurmaz; ağ ya da oturum hatası durdurur.
 * Listeler en sonda bir kez yenilenir.
 */
export function useBulkDecision() {
  const refresh = useRefreshLists();
  return useMutation({
    // Varsayılan kip çevrimdışıyken isteği bekletir ve ekran kilitli kalırdı.
    networkMode: "always",
    mutationFn: async ({ action, ids, onProgress }: BulkRequest): Promise<BulkResult> => {
      const failed: BulkResult["failed"] = [];
      for (const [index, id] of ids.entries()) {
        try {
          await unwrap<QueueItem>(() => (action === "remove" ? removeCall(id) : dismissCall(id)));
        } catch (error) {
          failed.push({ id, error });
          if (stopsBulk(error)) {
            const skipped = ids.slice(index + 1);
            return { action, done: index + 1 - failed.length, failed, skipped };
          }
        }
        onProgress(index + 1);
      }
      return { action, done: ids.length - failed.length, failed, skipped: [] };
    },
    // Durdurulduysa beklenmez: bağlantı yokken yenileme bitmez.
    onSuccess: ({ failed }) => {
      const refreshed = refresh();
      return failed.some(({ error }) => stopsBulk(error)) ? undefined : refreshed;
    },
  });
}

export function useQueueUnchecked() {
  return useRefreshingMutation((checkId) =>
    api.POST("/api/v1/moderation/unchecked/{check_id}/queue", {
      params: { path: { check_id: checkId } },
    }),
  );
}
