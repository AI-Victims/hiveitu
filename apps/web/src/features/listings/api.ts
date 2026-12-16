import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
  type QueryClient,
} from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../app/api";
import { toListingApiError, toNetworkApiError } from "./errors";
import type { ListingCategory, ListingCreate, ListingOut, ListingUpdate, UserOut } from "./form";

export type ListingPage = components["schemas"]["Page_ListingOut_"];
export type ReportOut = components["schemas"]["ReportOut"];

export const listingKeys = {
  all: ["listings"] as const,
  lists: () => [...listingKeys.all, "list"] as const,
  list: (category: ListingCategory | null) => [...listingKeys.lists(), category ?? "all"] as const,
  details: () => [...listingKeys.all, "detail"] as const,
  detail: (listingId: number) => [...listingKeys.details(), listingId] as const,
  me: ["listings", "me"] as const,
};

interface ApiResult<T> {
  data?: T;
  error?: unknown;
  response?: Response;
}

async function unwrap<T>(call: () => Promise<ApiResult<T>>, fallback: string): Promise<T> {
  let result: ApiResult<T>;
  try {
    result = await call();
  } catch {
    throw toNetworkApiError();
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toListingApiError(result.error, fallback, result.response?.status);
  }
  return result.data;
}

export function isStudentUser(user: UserOut | undefined): boolean {
  return Boolean(user?.roles.includes("student"));
}

export function syncListingInCache(queryClient: QueryClient, updated: ListingOut): void {
  queryClient.setQueryData(listingKeys.detail(updated.id), updated);
  queryClient.setQueriesData<InfiniteData<ListingPage>>(
    { queryKey: listingKeys.lists() },
    (current) => {
      if (!current) {
        return current;
      }
      return {
        ...current,
        pages: current.pages.map((page) => ({
          ...page,
          items: page.items.map((item) =>
            item.id === updated.id ? { ...updated, participants: null } : item,
          ),
        })),
      };
    },
  );
  void queryClient.invalidateQueries({ queryKey: listingKeys.lists(), refetchType: "inactive" });
}

export function useCurrentUserQuery(enabled: boolean) {
  return useQuery({
    queryKey: listingKeys.me,
    enabled,
    staleTime: 60_000,
    queryFn: () =>
      unwrap<UserOut>(() => api.GET("/api/v1/users/me"), "Kullanıcı bilgileri alınamadı."),
  });
}

export function useListingsQuery(category: ListingCategory | null, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: listingKeys.list(category),
    enabled,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap<ListingPage>(
        () =>
          api.GET("/api/v1/listings", {
            params: {
              query: {
                limit: 20,
                ...(category ? { category } : {}),
                ...(pageParam ? { cursor: pageParam } : {}),
              },
            },
          }),
        "İlanlar yüklenemedi.",
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useListingDetailQuery(listingId: number | null, enabled: boolean) {
  return useQuery({
    queryKey: listingKeys.detail(listingId ?? -1),
    enabled: enabled && listingId !== null && Number.isInteger(listingId) && listingId > 0,
    queryFn: () =>
      unwrap<ListingOut>(
        () =>
          api.GET("/api/v1/listings/{listing_id}", {
            params: { path: { listing_id: listingId as number } },
          }),
        "İlan detayı yüklenemedi.",
      ),
  });
}

export function useCreateListingMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ListingCreate) =>
      unwrap<ListingOut>(
        () => api.POST("/api/v1/listings", { body: payload }),
        "İlan oluşturulamadı.",
      ),
    onSuccess: (created) => {
      queryClient.setQueryData(listingKeys.detail(created.id), created);
      void queryClient.invalidateQueries({ queryKey: listingKeys.lists() });
    },
  });
}

export function useUpdateListingMutation(listingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ListingUpdate) =>
      unwrap<ListingOut>(
        () =>
          api.PATCH("/api/v1/listings/{listing_id}", {
            params: { path: { listing_id: listingId } },
            body: payload,
          }),
        "İlan güncellenemedi.",
      ),
    onSuccess: (updated) => {
      syncListingInCache(queryClient, updated);
    },
  });
}

export function useCancelListingMutation(listingId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      unwrap<ListingOut>(
        () =>
          api.POST("/api/v1/listings/{listing_id}/cancel", {
            params: { path: { listing_id: listingId } },
          }),
        "İlan iptal edilemedi.",
      ),
    onSuccess: (updated) => {
      syncListingInCache(queryClient, updated);
    },
  });
}

export function useJoinListingMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (listingId: number) =>
      unwrap<ListingOut>(
        () =>
          api.POST("/api/v1/listings/{listing_id}/join", {
            params: { path: { listing_id: listingId } },
          }),
        "İlana katılınamadı.",
      ),
    onSuccess: (updated) => {
      syncListingInCache(queryClient, updated);
    },
  });
}

export function useLeaveListingMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (listingId: number) =>
      unwrap<ListingOut>(
        () =>
          api.POST("/api/v1/listings/{listing_id}/leave", {
            params: { path: { listing_id: listingId } },
          }),
        "İlandan ayrılınamadı.",
      ),
    onSuccess: (updated) => {
      syncListingInCache(queryClient, updated);
    },
  });
}

export function useReportListingMutation() {
  return useMutation({
    mutationFn: ({ listingId, reason }: { listingId: number; reason: string }) =>
      unwrap<ReportOut>(
        () =>
          api.POST("/api/v1/reports", {
            body: {
              item_type: "listing",
              item_id: listingId,
              reason: reason.trim(),
            },
          }),
        "Bildirim gönderilemedi.",
      ),
  });
}
