import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { components } from "@hiveitu/shared";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import routes from "./routes";

type User = components["schemas"]["UserOut"];
type Report = components["schemas"]["CourseImportReport"];

export const ME = "/api/v1/users/me";
export const IMPORT = "/api/v1/admin/courses/import";
export const THRESHOLD = "/api/v1/admin/petition-threshold";

export function signIn() {
  window.localStorage.setItem("hiveitu.access_token", "test-token");
}

export function signOut() {
  window.localStorage.clear();
}

export function renderCatalog(path = "/admin/catalog") {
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

export const ok = (data: unknown) => ({ data, response: { status: 200 } as Response });

export const fail = (status: number, code: string, details?: Record<string, unknown>) => ({
  error: { error: { code, message: `server: ${code}`, ...(details ? { details } : {}) } },
  response: { status } as Response,
});

export type Options = { body?: unknown };
type Handler = (options: Options) => unknown;

const unexpected: string[] = [];

/**
 * Şimdiye kadar kaydedilen beklenmeyen istekleri döndürür ve listeyi boşaltır. Testler bunu
 * `afterEach`'te `expect(takeUnexpected()).toEqual([])` ile denetler.
 */
export function takeUnexpected(): string[] {
  return unexpected.splice(0);
}

/**
 * Yol bazlı sahte. Bilinmeyen yol fırlatılmaz (`unwrap` onu ağ hatasına çevirir ve test yanlışlıkla
 * geçebilir); kaydedilir ve hiç sonuçlanmayan bir söz döner. Test `afterEach`'te başarısız olur.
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

/** Oturumdaki kişi (`users/me`). Varsayılan: yönetici. */
export function me(roles: User["roles"] = ["student", "admin"]): User {
  return { id: 1, email: "yonetici@itu.edu.tr", full_name: "Yönetici Kişi", email_verified: true, roles };
}

export function report(overrides: Partial<Report> = {}): Report {
  return {
    term_code: "2026-2027-bahar",
    courses_loaded: 12,
    sections_loaded: 30,
    courses_deactivated: 1,
    sections_deactivated: 2,
    skipped_rows: [],
    ...overrides,
  };
}

export function csv(name = "dersler.csv", size?: number) {
  const file = new File(["course_code,course_name,crn,instructor\n"], name, { type: "text/csv" });
  if (size !== undefined) Object.defineProperty(file, "size", { value: size });
  return file;
}
