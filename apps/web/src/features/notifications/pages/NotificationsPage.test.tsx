/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { Notification } from "../api";
import routes from "../routes";
import { NotificationsPage } from "./NotificationsPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn() },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

function make(id: number, overrides: Partial<Notification> = {}): Notification {
  return {
    id,
    event_type: "listing_joined",
    target_type: "listing",
    target_id: 100 + id,
    target_title: `İlan ${id}`,
    actor: { id: 2, full_name: "Zeynep Kaya" },
    is_read: false,
    created_at: "2026-12-18T10:00:00Z",
    ...overrides,
  };
}

interface MockState {
  pages: Record<string, { items: Notification[]; next_cursor: string | null }>;
  unread: number;
  thread?: { community_id: number };
  fail?: boolean;
}

let state: MockState;

function mockApi() {
  vi.mocked(api.GET).mockImplementation(((
    path: string,
    init?: { params?: { query?: { cursor?: string } } },
  ) => {
    if (state.fail) {
      return Promise.resolve({
        error: { error: { code: "INTERNAL", message: "Sunucu hatası." } },
        response: { status: 500 },
      });
    }
    if (path === "/api/v1/notifications/unread-count") {
      return Promise.resolve({ data: { count: state.unread } });
    }
    if (path === "/api/v1/notifications") {
      const cursor = init?.params?.query?.cursor ?? "first";
      return Promise.resolve({ data: state.pages[cursor] });
    }
    if (path === "/api/v1/communities/threads/{thread_id}") {
      return Promise.resolve({ data: state.thread });
    }
    throw new Error(`Beklenmeyen istek: ${path}`);
  }) as never);
  vi.mocked(api.POST).mockImplementation(((path: string) => {
    if (path === "/api/v1/notifications/read-all") {
      state.unread = 0;
    } else {
      state.unread = Math.max(0, state.unread - 1);
    }
    return Promise.resolve({ response: { status: 204 } });
  }) as never);
}

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/notifications"]}>
        <Routes>
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/listings/:id" element={<div>İlan sayfası</div>} />
          <Route
            path="/communities/:communityId/threads/:threadId"
            element={<div>Konu sayfası</div>}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
  state = {
    pages: {
      first: {
        items: [make(3), make(2), make(1, { is_read: true })],
        next_cursor: null,
      },
    },
    unread: 2,
  };
  mockApi();
});

describe("NotificationsPage", () => {
  it("listeyi sunucunun sırasıyla (en yeni önce) gösterir ve okunmamışları işaretler", async () => {
    renderPage();

    const list = await screen.findByRole("list", { name: "Bildirim listesi" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows.map((row) => row.getAttribute("data-testid"))).toEqual([
      "notification-3",
      "notification-2",
      "notification-1",
    ]);
    expect(rows.map((row) => row.getAttribute("data-unread"))).toEqual(["true", "true", "false"]);
    expect(within(screen.getByTestId("notification-3")).getByText('Zeynep Kaya "İlan 3" ilanınıza katıldı.')).toBeTruthy();
    expect((await screen.findByTestId("unread-count")).textContent).toBe("2 okunmamış");
  });

  it("tek bildirimi okundu işaretler ve sayacı bir azaltır", async () => {
    renderPage();

    const row = await screen.findByTestId("notification-3");
    await screen.findByText("2 okunmamış");
    fireEvent.click(within(row).getByRole("button", { name: "Okundu işaretle" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/notifications/{notification_id}/read", {
        params: { path: { notification_id: 3 } },
      }),
    );
    await waitFor(() =>
      expect(screen.getByTestId("notification-3").getAttribute("data-unread")).toBe("false"),
    );
    expect(await screen.findByText("1 okunmamış")).toBeTruthy();
    expect(within(screen.getByTestId("notification-3")).queryByRole("button", { name: "Okundu işaretle" })).toBeNull();
  });

  it("tümünü okundu işaretler ve düğmeyi pasifleştirir", async () => {
    renderPage();

    await screen.findByText("2 okunmamış");
    fireEvent.click(screen.getByRole("button", { name: "Tümünü okundu işaretle" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/notifications/read-all"),
    );
    expect(await screen.findByText("Tümü okundu")).toBeTruthy();
    expect(
      screen
        .getAllByRole("listitem")
        .every((row) => row.getAttribute("data-unread") === "false"),
    ).toBe(true);
    expect(
      (screen.getByRole("button", { name: "Tümünü okundu işaretle" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it("Daha fazla yükle ile sonraki sayfayı cursor ile getirir", async () => {
    state.pages = {
      first: { items: [make(3)], next_cursor: "c1" },
      c1: { items: [make(1, { is_read: true, target_title: "Eski ilan" })], next_cursor: null },
    };
    renderPage();

    await screen.findByTestId("notification-3");
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));

    expect(await screen.findByText('Zeynep Kaya "Eski ilan" ilanınıza katıldı.')).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/notifications", {
      params: { query: { limit: 20, cursor: "c1" } },
    });
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("Okunmamış filtresi okunmuşları gizler", async () => {
    renderPage();

    await screen.findByTestId("notification-1");
    fireEvent.click(screen.getByRole("button", { name: "Okunmamış" }));

    expect(screen.queryByTestId("notification-1")).toBeNull();
    expect(screen.getByTestId("notification-3")).toBeTruthy();
  });

  it("bildirime tıklanınca okundu işaretler ve hedef sayfaya gider", async () => {
    renderPage();

    const row = await screen.findByTestId("notification-3");
    fireEvent.click(within(row).getByText('Zeynep Kaya "İlan 3" ilanınıza katıldı.'));

    expect(await screen.findByText("İlan sayfası")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/api/v1/notifications/{notification_id}/read", {
      params: { path: { notification_id: 3 } },
    });
  });

  it("konu bildiriminde topluluğu sorup konu sayfasına gider", async () => {
    state.pages.first = {
      items: [make(5, { event_type: "thread_reply", target_type: "thread", target_id: 77 })],
      next_cursor: null,
    };
    state.thread = { community_id: 12 };
    renderPage();

    fireEvent.click(await screen.findByText('Zeynep Kaya "İlan 5" konunuza yorum yaptı.'));

    expect(await screen.findByText("Konu sayfası")).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/communities/threads/{thread_id}", {
      params: { path: { thread_id: 77 } },
    });
  });

  it("bildirim yoksa boş durum mesajı gösterir", async () => {
    state.pages.first = { items: [], next_cursor: null };
    state.unread = 0;
    renderPage();

    expect(await screen.findByRole("heading", { name: "Henüz bildiriminiz yok" })).toBeTruthy();
    expect(screen.getByTestId("empty-illustration-notifications")).toBeTruthy();
    expect(await screen.findByText("Tümü okundu")).toBeTruthy();
  });

  it("liste yüklenemezse hata ve tekrar dene gösterir", async () => {
    state.fail = true;
    renderPage();

    expect(await screen.findByText("Sunucu hatası.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeTruthy();
  });

  it("oturum yoksa giriş ister ve istek atmaz", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    const client = new QueryClient();
    const route = routes.find((r) => r.path === "notifications");
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>{route?.element}</MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByText("Oturum gerekli")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  describe("unread filter while older notifications are not loaded (#464)", () => {
    beforeEach(() => {
      state.pages = {
        first: { items: [make(3, { is_read: true })], next_cursor: "p2" },
        p2: { items: [make(1)], next_cursor: null },
      };
      state.unread = 1;
    });

    it("does not claim there are no unread ones and lets the user load more", async () => {
      renderPage();
      await screen.findByText(/İlan 3/);
      fireEvent.click(screen.getByRole("button", { name: "Okunmamış" }));

      expect(screen.getByRole("heading", { name: "Yüklenen bildirimlerde okunmamış yok" })).toBeTruthy();
      expect(screen.queryByText("Okunmamış bildiriminiz yok")).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
      expect(await screen.findByText(/İlan 1/)).toBeTruthy();
      expect(screen.queryByTestId("empty-illustration-notifications")).toBeNull();
    });

    it("says there are none when the server counts no unread ones", async () => {
      state.unread = 0;
      renderPage();
      await screen.findByText(/İlan 3/);
      await screen.findByText("Tümü okundu");
      fireEvent.click(screen.getByRole("button", { name: "Okunmamış" }));

      expect(await screen.findByRole("heading", { name: "Okunmamış bildiriminiz yok" })).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
    });
  });
});
