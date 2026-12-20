/**
 * Etkinlik takvimi, kampüs haritası ve etkinlik formu verisi (FR-30–FR-32, T-08.1 API'si).
 * Listeler cursor ile sayfalıdır (ADR-0008); takvim haftası, harita ve lokasyonlar az öğe
 * içerdiği için tüm sayfalar `limit: 100` ile tek sorguda toplanır.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";

import { api } from "../../app/api";
import { toEventApiError, toNetworkApiError } from "./errors";
import type {
  ClubOut,
  EventCreate,
  EventOut,
  EventPage,
  EventUpdate,
  LocationOut,
} from "./types";

/** Sunucunun izin verdiği en büyük sayfa. */
export const PAGE_SIZE = 100;
/** Sonsuz döngüye karşı güvenlik sınırı (100 × 50 öğe). */
const MAX_PAGES = 50;
const LOCATIONS_STALE_MS = 60 * 60 * 1000;
const CLUBS_STALE_MS = 5 * 60 * 1000;
/** "Şu an gerçekleşenler" açıkken liste bu aralıkla yenilenir; biten etkinlik listeden düşer (FR-32). */
export const HAPPENING_NOW_REFRESH_MS = 60_000;

/** Takvim/harita listesinin hangi filtreyle istendiği. */
export type EventListFilter =
  | { kind: "week"; from: string; to: string }
  | { kind: "day"; from: string; to: string }
  | { kind: "upcoming" }
  | { kind: "happening_now" };

export const eventKeys = {
  all: ["events"] as const,
  lists: () => [...eventKeys.all, "list"] as const,
  list: (filter: EventListFilter) => [...eventKeys.lists(), filter] as const,
  details: () => [...eventKeys.all, "detail"] as const,
  detail: (eventId: number) => [...eventKeys.details(), eventId] as const,
  locations: () => [...eventKeys.all, "locations"] as const,
  clubs: () => [...eventKeys.all, "clubs"] as const,
};

interface ApiResult<T> {
  data?: T;
  error?: unknown;
  response?: Response;
}

interface CursorPage<T> {
  items: T[];
  next_cursor?: string | null;
}

async function unwrap<T>(call: () => Promise<ApiResult<T>>, fallback: string): Promise<T> {
  let result: ApiResult<T>;
  try {
    result = await call();
  } catch {
    throw toNetworkApiError();
  }
  if (result.error !== undefined || result.data === undefined) {
    throw toEventApiError(result.error, fallback, result.response?.status);
  }
  return result.data;
}

async function fetchAllPages<T>(
  fetchPage: (cursor: string | null) => Promise<ApiResult<CursorPage<T>>>,
  fallback: string,
): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const current: CursorPage<T> = await unwrap(() => fetchPage(cursor), fallback);
    items.push(...current.items);
    cursor = current.next_cursor ?? null;
    if (!cursor) {
      break;
    }
  }
  return items;
}

function fetchEventPage(filter: EventListFilter, cursor: string | null) {
  // Filtre yoksa API henüz bitmemiş etkinlikleri başlangıç sırasıyla döner.
  const query: {
    limit: number;
    from?: string;
    to?: string;
    happening_now?: boolean;
    cursor?: string;
  } = { limit: PAGE_SIZE };
  if (filter.kind === "week" || filter.kind === "day") {
    query.from = filter.from;
    query.to = filter.to;
  } else if (filter.kind === "happening_now") {
    query.happening_now = true;
  }
  if (cursor) {
    query.cursor = cursor;
  }
  return api.GET("/api/v1/events", { params: { query } }) as Promise<ApiResult<EventPage>>;
}

export function useEventListQuery(filter: EventListFilter, enabled = true) {
  return useQuery({
    queryKey: eventKeys.list(filter),
    enabled,
    // Sekme arka plandayken yenilenmez (web AGENTS.md, polling kuralı).
    refetchInterval: filter.kind === "happening_now" ? HAPPENING_NOW_REFRESH_MS : false,
    refetchIntervalInBackground: false,
    queryFn: () =>
      fetchAllPages<EventOut>((cursor) => fetchEventPage(filter, cursor), "Etkinlikler yüklenemedi."),
  });
}

export function useLocationsQuery(enabled = true) {
  return useQuery({
    queryKey: eventKeys.locations(),
    enabled,
    staleTime: LOCATIONS_STALE_MS,
    queryFn: () =>
      fetchAllPages<LocationOut>(
        (cursor) =>
          api.GET("/api/v1/locations", {
            params: { query: cursor ? { limit: PAGE_SIZE, cursor } : { limit: PAGE_SIZE } },
          }),
        "Kampüs lokasyonları yüklenemedi.",
      ),
  });
}

export function useClubsQuery(enabled = true) {
  return useQuery({
    queryKey: eventKeys.clubs(),
    enabled,
    staleTime: CLUBS_STALE_MS,
    queryFn: () =>
      fetchAllPages<ClubOut>(
        (cursor) =>
          api.GET("/api/v1/clubs", {
            params: { query: cursor ? { limit: PAGE_SIZE, cursor } : { limit: PAGE_SIZE } },
          }),
        "Kulüpler yüklenemedi.",
      ),
  });
}

/** Kullanıcının adına etkinlik açabileceği kulüpler. */
export function manageableClubs(clubs: ClubOut[] | undefined): ClubOut[] {
  return (clubs ?? []).filter((club) => club.can_manage);
}

export function useEventDetailQuery(eventId: number) {
  return useQuery({
    queryKey: eventKeys.detail(eventId),
    queryFn: () =>
      unwrap<EventOut>(
        () =>
          api.GET("/api/v1/events/{event_id}", {
            params: { path: { event_id: eventId } },
          }),
        "Etkinlik yüklenemedi.",
      ),
  });
}

function syncEventInCache(queryClient: QueryClient, event: EventOut): void {
  queryClient.setQueryData(eventKeys.detail(event.id), event);
  void queryClient.invalidateQueries({ queryKey: eventKeys.lists() });
}

function refreshEvent(queryClient: QueryClient, eventId: number): void {
  void queryClient.invalidateQueries({ queryKey: eventKeys.detail(eventId) });
}

export function useCreateEventMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: EventCreate) =>
      unwrap<EventOut>(
        () => api.POST("/api/v1/events", { body: payload }),
        "Etkinlik oluşturulamadı.",
      ),
    onSuccess: (created) => syncEventInCache(queryClient, created),
  });
}

export function useUpdateEventMutation(eventId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: EventUpdate) =>
      unwrap<EventOut>(
        () =>
          api.PATCH("/api/v1/events/{event_id}", {
            params: { path: { event_id: eventId } },
            body: payload,
          }),
        "Etkinlik güncellenemedi.",
      ),
    onSuccess: (updated) => syncEventInCache(queryClient, updated),
    // Ör. EVENT_CANCELLED: etkinlik bu arada değişmiş olabilir; güncel hâli yeniden okunur.
    onError: () => refreshEvent(queryClient, eventId),
  });
}

export function useCancelEventMutation(eventId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      unwrap<EventOut>(
        () =>
          api.POST("/api/v1/events/{event_id}/cancel", {
            params: { path: { event_id: eventId } },
          }),
        "Etkinlik iptal edilemedi.",
      ),
    onSuccess: (cancelled) => syncEventInCache(queryClient, cancelled),
    onError: () => refreshEvent(queryClient, eventId),
  });
}
