/**
 * Profil verisi (FR-38, FR-48). Lokasyon rozetlerini gizleme ayarı yalnızca başkalarına
 * gösterilen profili etkiler; kişi kendi profilinde rozetlerinin hepsini görür.
 */
import type { components } from "@hiveitu/shared";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../../app/api";
import { unwrap } from "./errors";

export type Profile = components["schemas"]["ProfileOut"];
export type ProfileBadge = Profile["badges"][number];
export type ProfileListing = Profile["active_listings"][number];
export type ProfileCommunity = Profile["communities"][number];
type ProfileSettings = components["schemas"]["ProfileSettingsOut"];

export const profileKeys = {
  all: ["profile"] as const,
  me: () => ["profile", "me"] as const,
  detail: (userId: number) => ["profile", "detail", userId] as const,
  settings: () => ["profile", "settings"] as const,
};

export function useMeQuery(enabled: boolean) {
  return useQuery({
    queryKey: profileKeys.me(),
    enabled,
    staleTime: 60_000,
    queryFn: () => unwrap(() => api.GET("/api/v1/users/me"), "Kullanıcı bilgileri alınamadı."),
  });
}

export function useProfileQuery(userId: number | null) {
  return useQuery({
    queryKey: profileKeys.detail(userId ?? -1),
    enabled: userId !== null,
    queryFn: () =>
      unwrap<Profile>(
        () =>
          api.GET("/api/v1/profiles/{user_id}", {
            params: { path: { user_id: userId as number } },
          }),
        "Profil yüklenemedi.",
      ),
  });
}

export function useHideLocationBadgesMutation(userId: number | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (hide: boolean) =>
      unwrap<ProfileSettings>(
        () =>
          api.PUT("/api/v1/profiles/me/settings", { body: { hide_location_badges: hide } }),
        "Ayar kaydedilemedi.",
      ),
    onSuccess: (settings) => {
      queryClient.setQueryData(profileKeys.settings(), settings);
      if (userId !== null) {
        queryClient.setQueryData<Profile>(profileKeys.detail(userId), (profile) =>
          profile ? { ...profile, hide_location_badges: settings.hide_location_badges } : profile,
        );
      }
    },
  });
}
