import { createApiClient } from "@hiveitu/shared";

import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from "../features/auth/storage";

const configuredBaseUrl = import.meta.env.VITE_API_URL;
if (import.meta.env.PROD && !configuredBaseUrl) {
  throw new Error("VITE_API_URL is required for production builds.");
}
const baseUrl = configuredBaseUrl ?? "http://localhost:8000";

/**
 * Ortak API istemcisi. Oturum token'ları auth feature'ının deposundan okunur; #8'de bağlandı.
 */
export const api = createApiClient({
  baseUrl,
  getAccessToken,
  getRefreshToken,
  setTokens,
  clearTokens,
  onUnauthorized: () => {
    clearTokens();
    if (window.location.pathname !== "/auth/login") {
      window.location.assign("/auth/login");
    }
  },
});
