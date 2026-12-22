import type { components, operations } from "@hiveitu/shared";

import type { ItemState, ItemType } from "./api";
import { TYPE_LABELS } from "./components/common";

export type QueueSort = components["schemas"]["QueueSort"];
export type QueueSource = components["schemas"]["QueueSource"];
export type QueueQuery = NonNullable<operations["moderation_list_queue"]["parameters"]["query"]>;

export interface QueueFilters {
  sort: QueueSort;
  itemType: ItemType | null;
  source: QueueSource | null;
  minReports: number | null;
  minAiScore: number | null;
  reopened: boolean;
  communityId: number | null;
}

type Option<T> = { value: T; label: string };

export const SORT_OPTIONS: Option<QueueSort>[] = [
  { value: "newest", label: "En yeni bildirim" },
  { value: "reports", label: "En çok yeni bildirim" },
  { value: "ai_score", label: "En yüksek AI puanı" },
];
export const TYPE_OPTIONS = (Object.keys(TYPE_LABELS) as ItemType[]).map((value) => ({
  value,
  label: TYPE_LABELS[value],
}));
export const SOURCE_OPTIONS: Option<QueueSource>[] = [
  { value: "reported", label: "Bildirilenler" },
  { value: "ai", label: "AI'ın işaretledikleri" },
];
export const MIN_REPORTS_OPTIONS: Option<number>[] = [2, 3, 5, 10].map((value) => ({ value, label: `${value}+` }));
export const MIN_AI_SCORE_OPTIONS: Option<number>[] = [
  { value: 0.5, label: "0,50+" },
  { value: 0.75, label: "0,75+" },
  { value: 0.9, label: "0,90+" },
];

export const NO_FILTERS: QueueFilters = {
  sort: "newest",
  itemType: null,
  source: null,
  minReports: null,
  minAiScore: null,
  reopened: false,
  communityId: null,
};

/** Seçili durumda hiçbir öğeye uyamayan filtreler ve nedeni; `null` durum "Tümü"dür. */
export function disabledFilters(state: ItemState | null): { minReports?: string; reopened?: string } {
  const reopened = "Yalnızca açık öğelerde kullanılabilir.";
  if (state === "dismissed") return { minReports: "Reddedilen öğelerde yeni bildirim olmaz.", reopened };
  return state === "removed" ? { reopened } : {};
}

/** İsteğe giden filtreler. Seçimin kendisi değişmez: durum değişince yeniden uygulanır. */
export function appliedFilters(filters: QueueFilters, state: ItemState | null): QueueFilters {
  const disabled = disabledFilters(state);
  return {
    ...filters,
    minReports: disabled.minReports ? null : filters.minReports,
    reopened: !disabled.reopened && filters.reopened,
  };
}

/** Sıralama filtre sayılmaz: listeyi daraltmaz. */
export function activeFilterCount(filters: QueueFilters): number {
  const { itemType, source, minReports, minAiScore, communityId, reopened } = filters;
  return [itemType, source, minReports, minAiScore, communityId].filter((value) => value !== null).length + Number(reopened);
}

/** Yalnızca seçilenler gönderilir; seçim yoksa istek eskisiyle aynıdır. */
export function toQuery(filters: QueueFilters): QueueQuery {
  return {
    ...(filters.sort !== "newest" ? { sort: filters.sort } : {}),
    ...(filters.itemType !== null ? { item_type: filters.itemType } : {}),
    ...(filters.source !== null ? { source: filters.source } : {}),
    ...(filters.minReports !== null ? { min_reports: filters.minReports } : {}),
    ...(filters.minAiScore !== null ? { min_ai_score: filters.minAiScore } : {}),
    ...(filters.reopened ? { reopened: true } : {}),
    ...(filters.communityId !== null ? { community_id: filters.communityId } : {}),
  };
}

const STORAGE_KEY = "hiveitu.moderation.filters";

function known<T>(options: Option<T>[], value: unknown): T | null {
  return options.find((option) => option.value === value)?.value ?? null;
}

/** Son seçim. Her alan ayrı doğrulanır; bozuk ya da artık geçersiz değer yok sayılır. */
export function loadFilters(): QueueFilters {
  try {
    const saved = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "null") as Record<string, unknown> | null;
    if (saved === null) return NO_FILTERS;
    return {
      sort: known(SORT_OPTIONS, saved.sort) ?? NO_FILTERS.sort,
      itemType: known(TYPE_OPTIONS, saved.itemType),
      source: known(SOURCE_OPTIONS, saved.source),
      minReports: known(MIN_REPORTS_OPTIONS, saved.minReports),
      minAiScore: known(MIN_AI_SCORE_OPTIONS, saved.minAiScore),
      reopened: saved.reopened === true,
      communityId: null,
    };
  } catch {
    return NO_FILTERS;
  }
}

/** Topluluk saklanmaz: moderatörlüğü biten kişi sayfayı her açtığında yetki hatası görürdü. */
export function saveFilters({ sort, itemType, source, minReports, minAiScore, reopened }: QueueFilters): void {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ sort, itemType, source, minReports, minAiScore, reopened }),
    );
  } catch {
    // Depolama kapalı ya da dolu: seçim yalnızca bu sayfada geçerli kalır.
  }
}
