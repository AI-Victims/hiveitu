import { useCallback } from "react";

import { getApi } from "@/lib/api";
import { useSession } from "@/lib/session";

/**
 * Çıkış: sunucudaki oturumu kapatır (`/auth/logout`), sonra cihazdaki token'ları siler ve giriş
 * ekranına döner. Sunucuya ulaşılamasa da yerel çıkış yapılır (ADR-0007 §4).
 */
export function useSignOut(): () => Promise<void> {
  const { signOut } = useSession();
  return useCallback(async () => {
    try {
      // Paylaşılan istemcinin `logout`'u fırlatmaz ve token'ları her durumda siler.
      await getApi().logout();
    } catch {
      // `getApi` kurulamazsa (ör. API adresi yok) yine de yerel çıkış yapılır.
    } finally {
      await signOut();
    }
  }, [signOut]);
}
