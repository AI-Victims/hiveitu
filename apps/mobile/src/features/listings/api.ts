/**
 * Sosyal ilanlar (FR-36–FR-38; T-07.1 API'si, #23). Liste cursor ile sayfalı (ADR-0008); detay
 * katılımcıları yalnızca açan kişiye ve katılımcılara gösterir.
 *
 * Değişikliklerden sonra: başarıda sunucunun döndürdüğü ilan detaya yazılır (yeniden istenmez).
 * Hatada detay yenilenir ve beklenir, çünkü hata çoğu zaman ilanın değiştiğini söyler (doldu,
 * başladı, iptal edildi, kaldırıldı). Listeler her durumda yenilenir ama beklenmez: düğme ve
 * ekran geçişi liste isteğini beklemesin. Mutation'lar yinelenmez (`lib/queryClient.ts`).
 */
import type { components } from "@hiveitu/shared";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getApi } from "@/lib/api";

import { unwrap } from "./errors";
import type { ListingCategory, ListingCreate } from "./form";

export type Listing = components["schemas"]["ListingOut"];
type ListingPage = components["schemas"]["Page_ListingOut_"];

const PAGE_SIZE = 20;

export const listingKeys = {
  lists: () => ["listings", "list"] as const,
  list: (category: ListingCategory | null) => ["listings", "list", { category }] as const,
  detail: (id: number) => ["listings", "detail", id] as const,
};

async function fetchListings(category: ListingCategory | null, cursor: string | null): Promise<ListingPage> {
  const query: { limit: number; category?: ListingCategory; cursor?: string } = { limit: PAGE_SIZE };
  if (category) query.category = category;
  if (cursor) query.cursor = cursor;
  const result = await getApi().GET("/api/v1/listings", { params: { query } });
  return unwrap(result, "İlanlar yüklenemedi.");
}

/** `category` null ise bütün kategoriler; API başlamamış ilanları en yakın önce döner. */
export function useListings(category: ListingCategory | null) {
  return useInfiniteQuery({
    queryKey: listingKeys.list(category),
    queryFn: ({ pageParam }) => fetchListings(category, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useListing(id: number) {
  return useQuery({
    queryKey: listingKeys.detail(id),
    queryFn: async () => {
      const result = await getApi().GET("/api/v1/listings/{listing_id}", {
        params: { path: { listing_id: id } },
      });
      return unwrap(result, "İlan yüklenemedi.");
    },
  });
}

type Action = "join" | "leave" | "cancel";

const ACTION_FAILED: Record<Action, string> = {
  join: "İlana katılınamadı.",
  leave: "İlandan ayrılınamadı.",
  cancel: "İlan iptal edilemedi.",
};

async function postAction(id: number, action: Action): Promise<Listing> {
  const params = { params: { path: { listing_id: id } } };
  const api = getApi();
  const result =
    action === "join"
      ? await api.POST("/api/v1/listings/{listing_id}/join", params)
      : action === "leave"
        ? await api.POST("/api/v1/listings/{listing_id}/leave", params)
        : await api.POST("/api/v1/listings/{listing_id}/cancel", params);
  return unwrap(result, ACTION_FAILED[action]);
}

/** Katıl, ayrıl ya da iptal. */
export function useListingAction(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (action: Action) => postAction(id, action),
    onSuccess: (listing) => {
      queryClient.setQueryData(listingKeys.detail(id), listing);
    },
    onError: () => queryClient.invalidateQueries({ queryKey: listingKeys.detail(id) }),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: listingKeys.lists() });
    },
  });
}

export function useCreateListing() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ListingCreate) => {
      const result = await getApi().POST("/api/v1/listings", { body });
      return unwrap(result, "İlan açılamadı.");
    },
    onSuccess: (listing) => {
      queryClient.setQueryData(listingKeys.detail(listing.id), listing);
      void queryClient.invalidateQueries({ queryKey: listingKeys.lists() });
    },
  });
}
