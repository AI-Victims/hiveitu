import { type QueryClient, useQuery } from "@tanstack/react-query";
import type { components } from "@hiveitu/shared";

import { api } from "../../../app/api";
import { AdminApiError, NETWORK_ERROR, isForbidden, toAdminApiError } from "./errors";

type User = components["schemas"]["UserOut"];
export type AdminUser = components["schemas"]["AdminUserOut"];

export const PAGE_SIZE = 20;

export const meKey = ["admin", "common", "me"] as const;

interface ApiResult<T> {
  data?: T;
  error?: unknown;
  response?: Response;
}

async function call<T>(request: () => Promise<ApiResult<T>>): Promise<ApiResult<T>> {
  try {
    return await request();
  } catch {
    throw new AdminApiError(null, NETWORK_ERROR);
  }
}

/** Gövdeli yanıt bekler; veri yoksa ya da hata varsa `AdminApiError` fırlatır. */
export async function unwrap<T>(request: () => Promise<ApiResult<T>>): Promise<T> {
  const result = await call(request);
  if (result.error !== undefined || result.data === undefined) {
    throw toAdminApiError(result.error, result.response?.status);
  }
  return result.data;
}

/** 204 (gövdesiz) yanıtlar için. */
export async function unwrapEmpty(request: () => Promise<ApiResult<unknown>>): Promise<void> {
  const result = await call(request);
  if (result.error !== undefined || result.response?.status !== 204) {
    throw toAdminApiError(result.error, result.response?.status);
  }
}

/** Yalnızca görünürlük için; yetkiyi her zaman sunucu denetler. */
export function isAdmin(user: User | undefined): boolean {
  return Boolean(user?.roles.includes("admin"));
}

export function useMe() {
  return useQuery({
    queryKey: meKey,
    staleTime: 60_000,
    queryFn: () => unwrap<User>(() => api.GET("/api/v1/users/me")),
  });
}

/**
 * İşlem sırasında yönetici yetkisi kalktıysa (`403`) `users/me` yeniden okunur ve sayfa yetki
 * mesajına geçer. Mutasyonların `onError`'unda kullanılır.
 */
export function recheckAdminOnForbidden(queryClient: QueryClient, error: unknown): void {
  if (isForbidden(error)) void queryClient.invalidateQueries({ queryKey: meKey, exact: true });
}
