import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { components } from "@hiveitu/shared";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import routes from "./routes";

type QueueItem = components["schemas"]["QueueItemOut"];
type UncheckedItem = components["schemas"]["UncheckedItemOut"];
type User = components["schemas"]["UserOut"];

export const ME = "/api/v1/users/me";
export const QUEUE = "/api/v1/moderation/queue";
export const UNCHECKED = "/api/v1/moderation/unchecked";
export const REMOVE = "/api/v1/moderation/items/{moderation_item_id}/remove";
export const DISMISS = "/api/v1/moderation/items/{moderation_item_id}/dismiss";
export const QUEUE_UNCHECKED = "/api/v1/moderation/unchecked/{check_id}/queue";

export function signIn() {
  window.localStorage.setItem("hiveitu.access_token", "test-token");
}

export function signOut() {
  window.localStorage.clear();
}

export function renderModeration(path = "/moderation") {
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

export const fail = (status: number, code: string, message = code) => ({
  error: { error: { code, message } },
  response: { status } as Response,
});

export type Options = {
  params?: { path?: Record<string, number>; query?: Record<string, unknown> };
  body?: unknown;
};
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

export function user(roles: User["roles"]): User {
  return { id: 1, email: "mod@itu.edu.tr", full_name: "Mod Kişi", email_verified: true, roles };
}

export function queueItem(overrides: Partial<QueueItem> = {}): QueueItem {
  return {
    id: 11,
    item_type: "comment",
    item_id: 501,
    answer_version: null,
    community_id: 7,
    author: { id: 21, full_name: "Can Demir", email: null },
    state: "open",
    report_count: 2,
    new_report_count: 2,
    last_reported_at: "2026-12-10T10:00:00Z",
    dismissed_at: null,
    reports: [
      {
        reporter: { id: 3, full_name: "Ayşe Yılmaz" },
        reason: "Hakaret içeriyor",
        content_version: 1,
        created_at: "2026-12-09T10:00:00Z",
      },
      {
        reporter: { id: 4, full_name: "Mehmet Kaya" },
        reason: "Kişisel saldırı",
        content_version: 1,
        created_at: "2026-12-10T10:00:00Z",
      },
    ],
    reported_texts: [{ content_version: 1, text: "Şu anki yorum metni" }],
    current_text: "Şu anki yorum metni",
    removed_by: null,
    removed_at: null,
    removed_text: null,
    ai_score: 0.91,
    ai_category: "harassment",
    ai_reason: "Kişiye yönelik aşağılayıcı ifade.",
    ai_flags: [],
    ...overrides,
  } as QueueItem;
}

export function uncheckedItem(overrides: Partial<UncheckedItem> = {}): UncheckedItem {
  return {
    id: 77,
    item_type: "thread",
    item_id: 900,
    community_id: 7,
    author: { id: 21, full_name: "Can Demir", email: null },
    current_text: "Kontrol edilemeyen başlık",
    check_started_at: "2026-12-11T08:00:00Z",
    invalid_answers: 2,
    ...overrides,
  };
}

export const page = (items: unknown[], next_cursor: string | null = null) => ok({ items, next_cursor });
