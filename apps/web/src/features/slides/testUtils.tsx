import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import routes from "./routes";

export function signIn() {
  window.localStorage.setItem("hiveitu.access_token", "test-token");
}

export function signOut() {
  window.localStorage.clear();
}

export function renderSlides(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retryDelay: 0 }, mutations: { retryDelay: 0 } },
  });
  const children = routes.map((route) => ({ path: route.path, element: route.element }));
  const router = createMemoryRouter(
    [
      { path: "/embed", children },
      { path: "/", children: [...children, { path: "auth/login", element: <p>Giriş sayfası</p> }] },
    ],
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

export const fail = (status: number, code: string) => ({
  error: { error: { code, message: code } },
  response: { status } as Response,
});

type Handler = (options: { params?: { path?: Record<string, number>; query?: { cursor?: string | null } } }) => unknown;

/** `api.GET` için yol bazlı sahte: bilinmeyen yol testi başarısız eder. */
export function routeGet(mock: unknown, handlers: Record<string, Handler>) {
  vi.mocked(mock as (path: string, options: never) => Promise<unknown>).mockImplementation(
    async (path: string, options: never) => {
      const handler = handlers[path];
      if (!handler) throw new Error(`Beklenmeyen GET ${path}`);
      return handler(options ?? ({} as never));
    },
  );
}

export const community = {
  id: 7,
  course_id: 42,
  code: "BLG 101E",
  name: "Bilgisayar Mühendisliğine Giriş",
  member_count: 10,
  is_member: true,
  can_moderate: false,
};

export function doc(id: number, title = `Hafta ${id}: Taşıma Katmanı`) {
  return {
    id,
    course_id: 42,
    title,
    original_filename: `hafta${id}.pdf`,
    size_bytes: 1024,
    page_count: 30,
    document_version: 1,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  };
}

export const answer = {
  document_id: 5,
  document_version: 1,
  answer_text: "TCP **üçlü el sıkışma** ile kurulur.",
  page_refs: [12, 14],
  is_not_covered: false,
  qa_id: 1,
  answer_version: 1,
};
