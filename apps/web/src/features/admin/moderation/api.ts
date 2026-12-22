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

/** Başarılı kararda ya da kayıt bu arada değiştiyse (404/409) iki liste de yenilenir. */
function useRefreshingMutation<T>(call: (id: number) => Promise<ApiResult<T>>) {
  const queryClient = useQueryClient();
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: moderationKeys.queues() }),
      queryClient.invalidateQueries({ queryKey: moderationKeys.unchecked() }),
    ]);
  return useMutation({
    mutationFn: (id: number) => unwrap<T>(() => call(id)),
    onSuccess: refresh,
    onError: (error) => {
      if (error instanceof ModerationApiError && error.code && STALE_CODES.has(error.code)) return refresh();
    },
  });
}

export function useRemoveItem() {
  return useRefreshingMutation((id) =>
    api.POST("/api/v1/moderation/items/{moderation_item_id}/remove", {
      params: { path: { moderation_item_id: id } },
    }),
  );
}

export function useDismissItem() {
  return useRefreshingMutation((id) =>
    api.POST("/api/v1/moderation/items/{moderation_item_id}/dismiss", {
      params: { path: { moderation_item_id: id } },
    }),
  );
}

export function useQueueUnchecked() {
  return useRefreshingMutation((checkId) =>
    api.POST("/api/v1/moderation/unchecked/{check_id}/queue", {
      params: { path: { check_id: checkId } },
    }),
  );
}
