import type { components } from "@hiveitu/shared";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useSyncExternalStore } from "react";
import { useNavigate } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../features/auth";
import { api } from "../api";

type UserOut = components["schemas"]["UserOut"];
type ProfileOut = components["schemas"]["ProfileOut"];

/** Tarayıcıda oturum var mı; giriş ve çıkışta güncellenir. */
export function useSignedIn(): boolean {
  return useSyncExternalStore(subscribeAuth, hasSession, () => false);
}

export const shellKeys = {
  me: ["shell", "me"] as const,
  profile: (id: number) => ["shell", "profile", id] as const,
};

/** Kabuktaki avatar ve profil kartı için kullanıcı ve rozet/topluluk sayıları. */
export function useCurrentUser(signedIn: boolean) {
  const me = useQuery({
    queryKey: shellKeys.me,
    enabled: signedIn,
    staleTime: 60_000,
    queryFn: async (): Promise<UserOut> => {
      const { data } = await api.GET("/api/v1/users/me");
      if (!data) throw new Error("Kullanıcı bilgileri alınamadı.");
      return data;
    },
  });
  const userId = me.data?.id;
  const profile = useQuery({
    queryKey: shellKeys.profile(userId ?? -1),
    enabled: signedIn && userId !== undefined,
    staleTime: 60_000,
    queryFn: async (): Promise<ProfileOut> => {
      const { data } = await api.GET("/api/v1/profiles/{user_id}", {
        params: { path: { user_id: userId as number } },
      });
      if (!data) throw new Error("Profil alınamadı.");
      return data;
    },
  });
  return { user: signedIn ? me.data : undefined, profile: signedIn ? profile.data : undefined };
}

/** Çıkış: sunucu oturumunu kapatır, önbelleği temizler ve giriş sayfasına döner. */
export function useSignOut(): () => Promise<void> {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useCallback(async () => {
    try {
      await api.logout();
    } finally {
      queryClient.clear();
      navigate("/auth/login", { replace: true });
    }
  }, [queryClient, navigate]);
}

/** "ayse@itu.edu.tr" → "@ayse" */
export function handleOf(email: string | undefined): string {
  return email ? `@${email.split("@")[0]}` : "";
}

/** "Ayşe Nur Yılmaz" → "AY" */
export function initialsOf(fullName: string | undefined): string {
  const words = (fullName ?? "").trim().split(/\s+/).filter(Boolean);
  const first = words[0]?.[0];
  if (!first) return "?";
  const last = words.length > 1 ? (words[words.length - 1]?.[0] ?? "") : "";
  return (first + last).toLocaleUpperCase("tr-TR");
}
