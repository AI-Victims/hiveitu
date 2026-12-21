import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { components } from "@hiveitu/shared";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import type { FeatureRoute } from "../../../app/types";

type User = components["schemas"]["UserOut"];
type AdminUser = components["schemas"]["AdminUserOut"];

export const ME = "/api/v1/users/me";
export const USERS = "/api/v1/admin/users";

export function signIn() {
  window.localStorage.setItem("hiveitu.access_token", "test-token");
}

export function signOut() {
  window.localStorage.clear();
}

/** Verilen route'ları gerçek tanımlarıyla (AuthGate dahil) bellekteki bir router'da açar. */
export function renderRoutes(routes: FeatureRoute[], path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const children = routes.map((route) => ({ path: route.path, element: route.element }));
  const router = createMemoryRouter(
    [{ path: "/", children: [...children, { path: "auth/login", element: <p>Giriş sayfası</p> }] }],
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { router, queryClient };
}

export const ok = (data: unknown, status = 200) => ({ data, response: { status } as Response });

/** 204: gövdesiz başarılı yanıt. */
export const noContent = () => ({ data: undefined, response: { status: 204 } as Response });

export const fail = (status: number, code: string, message = code) => ({
  error: { error: { code, message } },
  response: { status } as Response,
});

export const page = (items: unknown[], next_cursor: string | null = null) => ok({ items, next_cursor });

export type Options = {
  params?: { path?: Record<string, number>; query?: Record<string, unknown> };
  body?: unknown;
};
type Handler = (options: Options) => unknown;

const unexpected: string[] = [];

/** Beklenmeyen istekleri döndürür ve listeyi boşaltır (`afterEach`'te denetlenir). */
export function takeUnexpected(): string[] {
  return unexpected.splice(0);
}

/**
 * Yol bazlı sahte. Bilinmeyen yol kaydedilir ve hiç sonuçlanmayan bir söz döner; böylece test
 * ağ hatası mesajıyla yanlışlıkla geçmez, `afterEach`'te başarısız olur.
 */
export function routeApi(mock: unknown, handlers: Record<string, Handler>) {
  vi.mocked(mock as (path: string, options: never) => Promise<unknown>).mockImplementation(
    async (path: string, options: never) => {
      const handler = handlers[path];
      if (!handler) {
        unexpected.push(path);
        return new Promise<never>(() => {});
      }
      return handler(options ?? ({} as never));
    },
  );
}

export function calls(mock: unknown, path: string): Options[] {
  return (vi.mocked(mock as () => void).mock.calls as unknown[][])
    .filter(([p]) => p === path)
    .map(([, options]) => (options ?? {}) as Options);
}

/** Oturumdaki kişi (`users/me`). Varsayılan: yönetici, id 1. */
export function me(roles: User["roles"] = ["student", "admin"], id = 1): User {
  return { id, email: "yonetici@itu.edu.tr", full_name: "Yönetici Kişi", email_verified: true, roles };
}

export function adminUser(overrides: Partial<AdminUser> = {}): AdminUser {
  return {
    id: 2,
    email: "ayse@itu.edu.tr",
    full_name: "Ayşe Yılmaz",
    email_verified: true,
    roles: ["student"],
    status: "active",
    is_demo: false,
    ...overrides,
  };
}
