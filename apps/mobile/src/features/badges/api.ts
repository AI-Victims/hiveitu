/**
 * Kampüs rozet oyunu (FR-33–FR-35; T-09.1 API'si, #29; ADR-0010).
 *
 * `GET /badges` hem koleksiyonu hem de check-in yapılabilecek lokasyon listesini verir (kaldırılmamış
 * her lokasyonun rozeti, kazanılmasa da listede). `demo_mode` açık hesap konumsuz check-in yapar.
 * Check-in'den sonra koleksiyon ve profil (rozetler orada da görünür) yenilenir ama beklenmez:
 * sonuç mesajı liste isteğini beklemesin. Mutation'lar yinelenmez (`lib/queryClient.ts`).
 */
import type { components } from "@hiveitu/shared";
import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { getApi } from "@/lib/api";

import { unwrap } from "./errors";
import type { Position } from "./location";

export type Badge = components["schemas"]["BadgeOut"];
export type BadgeCollection = components["schemas"]["BadgeCollectionOut"];
export type CheckInResult = components["schemas"]["CheckInOut"];

export const badgeKeys = {
  collection: () => ["badges", "collection"] as const,
};

// Profil feature'ının anahtar öneki (`features/profile/api.ts`); feature'lar arası import yerine.
const PROFILE_KEY_PREFIX = ["profile"] as const;

async function fetchBadges(): Promise<BadgeCollection> {
  const result = await getApi().GET("/api/v1/badges");
  return unwrap(result, "Rozetler yüklenemedi.");
}

const badgesQuery = { queryKey: badgeKeys.collection(), queryFn: fetchBadges };

export function useBadges() {
  return useQuery(badgesQuery);
}

/**
 * Koleksiyonu her seferinde sunucudan ister ve önbelleği günceller. Check-in düğmesi demo modunu
 * buradan öğrenir: admin demo modunu az önce kapattıysa önbellekteki eski değer konumsuz bir
 * istek gönderip 403 `DEMO_MODE_FORBIDDEN` aldırırdı.
 */
export function fetchFreshBadges(queryClient: QueryClient): Promise<BadgeCollection> {
  return queryClient.fetchQuery({ ...badgesQuery, staleTime: 0 });
}

export interface CheckInInput {
  locationId: number;
  /** `null`: demo modu, konum gönderilmez (FR-35). */
  position: Position | null;
}

export function useCheckIn() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ locationId, position }: CheckInInput): Promise<CheckInResult> => {
      const body: components["schemas"]["CheckInIn"] = { location_id: locationId };
      if (position) {
        body.latitude = position.latitude;
        body.longitude = position.longitude;
        if (position.accuracy_m !== null) body.accuracy_m = position.accuracy_m;
      }
      const result = await getApi().POST("/api/v1/checkins", { body });
      return unwrap(result, "Check-in yapılamadı.");
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: badgeKeys.collection() });
      void queryClient.invalidateQueries({ queryKey: PROFILE_KEY_PREFIX });
    },
  });
}
