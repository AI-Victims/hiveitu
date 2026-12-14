import { createApiClient } from "@hiveitu/shared";

import { clearTokens, getAccessToken, getRefreshToken, setTokens } from "./storage";

const configuredBaseUrl = import.meta.env.VITE_API_URL;
if (import.meta.env.PROD && !configuredBaseUrl) {
  throw new Error("VITE_API_URL is required for production builds.");
}
const baseUrl = configuredBaseUrl ?? "http://localhost:8000";

/**
 * Auth feature'ının kendi istemcisi. `app/api.ts` de aynı token deposunu kullanır;
 * böylece girişten sonra diğer feature'lar aynı oturumla çalışabilir.
 */
export const authApi = createApiClient({
  baseUrl,
  getAccessToken,
  getRefreshToken,
  setTokens,
  clearTokens,
  onUnauthorized: () => {
    clearTokens();
  },
});
