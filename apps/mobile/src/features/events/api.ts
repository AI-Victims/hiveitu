/**
 * Kampüs haritası ve etkinlik takvimi verisi (FR-31, FR-32; T-08.1 API'si). Listeler cursor ile
 * sayfalıdır (ADR-0008). Lokasyonlar az (Ayazağa seed'i 23) ve sık değişmez: hepsi bir kerede.
 */
import type { components } from "@hiveitu/shared";
import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";

import { getApi } from "@/lib/api";

import { unwrap } from "./errors";

export type CampusLocation = components["schemas"]["LocationOut"];
export type CampusEvent = components["schemas"]["EventOut"];
type EventPage = components["schemas"]["Page_EventOut_"];

/** Sunucunun izin verdiği en büyük sayfa (`MAX_LIMIT`). */
export const PAGE_SIZE = 100;
/** Lokasyon listesi oturum boyunca neredeyse hiç değişmez. */
const LOCATIONS_STALE_MS = 60 * 60 * 1000;

/**
 * Liste filtresi (#371): `range` bir haftanın ya da günün etkinlikleri (`from`/`to`, ISO),
 * `upcoming` henüz bitmemişler, `happening_now` şu an sürenler (FR-32).
 */
export type EventListFilter =
  | { kind: "range"; from: string; to: string }
  | { kind: "upcoming" }
  | { kind: "happening_now" };

export const eventKeys = {
  locations: () => ["events", "locations"] as const,
  list: (filter: EventListFilter) => ["events", "list", filter] as const,
};

async function fetchAllLocations(): Promise<CampusLocation[]> {
  const items: CampusLocation[] = [];
  let cursor: string | null = null;
  do {
    const query: { limit: number; cursor?: string } = { limit: PAGE_SIZE };
    if (cursor) query.cursor = cursor;
    const result = await getApi().GET("/api/v1/locations", { params: { query } });
    const page = unwrap(result, "Kampüs lokasyonları yüklenemedi.");
    items.push(...page.items);
    cursor = page.next_cursor ?? null;
  } while (cursor);
  return items;
}

async function fetchEvents(filter: EventListFilter, cursor: string | null): Promise<EventPage> {
  // Filtre yoksa API henüz bitmemiş etkinlikleri başlangıç sırasıyla döner.
  const query: {
    limit: number;
    cursor?: string;
    from?: string;
    to?: string;
    happening_now?: boolean;
  } = { limit: PAGE_SIZE };
  if (filter.kind === "happening_now") query.happening_now = true;
  if (filter.kind === "range") {
    query.from = filter.from;
    query.to = filter.to;
  }
  if (cursor) query.cursor = cursor;
  const result = await getApi().GET("/api/v1/events", { params: { query } });
  return unwrap(result, "Etkinlikler yüklenemedi.");
}

export function useLocations() {
  return useQuery({
    queryKey: eventKeys.locations(),
    queryFn: fetchAllLocations,
    staleTime: LOCATIONS_STALE_MS,
  });
}

/**
 * Filtreye göre etkinlikler. Filtre değişirken yeni liste gelene kadar öncekisi görünür (harita
 * yükleme göstergesine dönüp sıfırlanmasın).
 */
export function useEvents(filter: EventListFilter) {
  return useInfiniteQuery({
    queryKey: eventKeys.list(filter),
    queryFn: ({ pageParam }) => fetchEvents(filter, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    placeholderData: keepPreviousData,
  });
}
