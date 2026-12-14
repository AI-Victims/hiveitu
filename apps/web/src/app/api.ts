import { createApiClient } from "@hiveitu/shared";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

/**
 * #5 iskeleti için ortak API istemcisi. Token deposu ve oturum kapısı #8'de bağlanacak.
 */
export const api = createApiClient({
  baseUrl,
  getAccessToken: () => null,
  getRefreshToken: () => null,
  setTokens: () => undefined,
  clearTokens: () => undefined,
  onUnauthorized: () => undefined,
});
