/**
 * Oturum durumu: uygulama girişli mi? Kök düzendeki oturum kapısı (`app/_layout.tsx`) buna bakar.
 *
 * - Açılışta SecureStore'da refresh token varsa girişli sayılır; access token'ın süresi
 *   dolmuşsa paylaşılan istemci ilk istekte yeniler.
 * - Sunucu oturumu kapatınca (`onSessionEnded`) token'lar zaten silinmiştir; durum "çıkış" olur.
 * - `signIn` / `signOut` giriş ekranı ve profil (#9) içindir. `signOut` yalnızca yereldir;
 *   sunucudaki çıkış isteği #9'un işidir.
 */
import type { AuthTokens, UnauthorizedReason } from "@hiveitu/shared";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { onSessionEnded } from "./api";
import { tokenStore, type TokenStore } from "./secureStore";

export type SessionStatus = "loading" | "signedIn" | "signedOut";

export interface SessionContextValue {
  status: SessionStatus;
  signIn: (tokens: AuthTokens) => Promise<void>;
  signOut: () => Promise<void>;
}

export interface SessionProviderProps {
  children: ReactNode;
  /** Testler için; varsayılan uygulamanın token deposu. */
  tokens?: TokenStore;
  /** Testler için; varsayılan `onSessionEnded`. */
  subscribe?: (listener: (reason: UnauthorizedReason) => void) => () => void;
  /** Girişliyken çıkışa geçilince çağrılır (ör. sorgu önbelleğini temizlemek için). */
  onSignedOut?: () => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({
  children,
  tokens = tokenStore,
  subscribe = onSessionEnded,
  onSignedOut,
}: SessionProviderProps) {
  const [status, setStatus] = useState<SessionStatus>("loading");
  // Açılış okumasından sonra gelen her değişiklik (giriş, çıkış) o okumanın sonucunu geçersiz kılar.
  const changedRef = useRef(false);

  const endSession = useCallback(() => {
    changedRef.current = true;
    setStatus("signedOut");
  }, []);

  const previousRef = useRef<SessionStatus>(status);
  useEffect(() => {
    if (previousRef.current === "signedIn" && status === "signedOut") onSignedOut?.();
    previousRef.current = status;
  }, [status, onSignedOut]);

  useEffect(() => {
    let active = true;
    tokens
      .getRefreshToken()
      .then((refreshToken) => (refreshToken ? "signedIn" : "signedOut"))
      .catch((): SessionStatus => "signedOut")
      .then((initial) => {
        if (active && !changedRef.current) setStatus(initial);
      });
    return () => {
      active = false;
    };
  }, [tokens]);

  useEffect(() => subscribe(() => endSession()), [subscribe, endSession]);

  const signIn = useCallback(
    async (pair: AuthTokens) => {
      await tokens.setTokens(pair);
      changedRef.current = true;
      setStatus("signedIn");
    },
    [tokens],
  );

  const signOut = useCallback(async () => {
    await tokens.clearTokens();
    endSession();
  }, [tokens, endSession]);

  const value = useMemo(() => ({ status, signIn, signOut }), [status, signIn, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession yalnızca SessionProvider içinde kullanılabilir.");
  return value;
}
