/**
 * Kendi profilim (FR-38, FR-48): önce `/users/me` ile kimliğim, sonra `/profiles/{id}`.
 * Kullanıcı kendi profilinde gizlediği konum rozetlerini de görür; ayar yalnızca başkalarına
 * gösterilenleri değiştirir.
 */
import type { components } from "@hiveitu/shared";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getApi } from "@/lib/api";

import { unwrap } from "./errors";

export type Profile = components["schemas"]["ProfileOut"];
export type Me = components["schemas"]["UserOut"];

export const profileKeys = {
  me: () => ["profile", "me"] as const,
  profile: (userId: number) => ["profile", userId] as const,
};

async function fetchMe(): Promise<Me> {
  const result = await getApi().GET("/api/v1/users/me");
  return unwrap(result, "Hesap bilgileri yüklenemedi.");
}

async function fetchProfile(userId: number): Promise<Profile> {
  const result = await getApi().GET("/api/v1/profiles/{user_id}", {
    params: { path: { user_id: userId } },
  });
  return unwrap(result, "Profil yüklenemedi.");
}

async function putSettings(hideLocationBadges: boolean): Promise<boolean> {
  const result = await getApi().PUT("/api/v1/profiles/me/settings", {
    body: { hide_location_badges: hideLocationBadges },
  });
  return unwrap(result, "Ayar kaydedilemedi.").hide_location_badges;
}

export function useMe() {
  return useQuery({ queryKey: profileKeys.me(), queryFn: fetchMe });
}

export function useProfile(userId: number | undefined) {
  return useQuery({
    queryKey: profileKeys.profile(userId ?? 0),
    queryFn: () => fetchProfile(userId as number),
    enabled: userId !== undefined,
  });
}

/** Anahtar hemen değişir; sunucu reddederse eski değere döner. */
export function useHideLocationBadges(userId: number | undefined) {
  const queryClient = useQueryClient();
  const key = profileKeys.profile(userId ?? 0);
  return useMutation({
    mutationFn: putSettings,
    onMutate: async (hide: boolean) => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<Profile>(key);
      queryClient.setQueryData<Profile>(key, (p) => (p ? { ...p, hide_location_badges: hide } : p));
      return { previous };
    },
    onError: (_error, _hide, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
    },
    onSuccess: (saved) => {
      queryClient.setQueryData<Profile>(key, (p) => (p ? { ...p, hide_location_badges: saved } : p));
    },
  });
}
