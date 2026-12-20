/**
 * Rozet koleksiyonu (FR-33–FR-35, #373). Web yalnızca gösterir; check-in konum gerektirdiği için
 * mobil uygulamadan yapılır (`apps/mobile/src/features/badges`).
 */
import type { components } from "@hiveitu/shared";
import { useQuery } from "@tanstack/react-query";

import { api } from "../../app/api";
import { unwrap } from "./errors";

export type Badge = components["schemas"]["BadgeOut"];
export type BadgeCollection = components["schemas"]["BadgeCollectionOut"];

export const badgeKeys = {
  collection: () => ["badges", "collection"] as const,
};

export function useBadgesQuery() {
  return useQuery({
    queryKey: badgeKeys.collection(),
    queryFn: () =>
      unwrap<BadgeCollection>(
        () => api.GET("/api/v1/badges"),
        "Rozetler yüklenemedi.",
      ),
  });
}
