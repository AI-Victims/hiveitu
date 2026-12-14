import { createApiClient } from "@hiveitu/shared";

const configuredBaseUrl = import.meta.env.VITE_API_URL;
if (import.meta.env.PROD && !configuredBaseUrl) {
  throw new Error("VITE_API_URL is required for production builds.");
}
const baseUrl = configuredBaseUrl ?? "http://localhost:8000";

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
