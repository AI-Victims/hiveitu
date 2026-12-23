/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { BadgeCollection } from "../api";
import routes from "../routes";
import { CHECK_IN_NOTE } from "./BadgesPage";

vi.mock("../../../app/api", () => ({ api: { GET: vi.fn() } }));
vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const COLLECTION: BadgeCollection = {
  demo_mode: false,
  visited_count: 2,
  activity_badges: [
    {
      kind: "activity",
      name: "Kaşif",
      location_id: null,
      category: null,
      threshold: 5,
      earned_at: null,
      is_demo: false,
    },
  ],
  location_badges: [
    {
      kind: "location",
      name: "Merkez Kütüphane",
      location_id: 4,
      category: "library",
      threshold: null,
      earned_at: "2026-12-12T09:00:00Z",
      is_demo: false,
    },
    {
      kind: "location",
      name: "Stadyum",
      location_id: 7,
      category: "sports",
      threshold: null,
      earned_at: null,
      is_demo: false,
    },
  ],
};

function renderAt(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          {routes.map((route) => (
            <Route key={route.path} path={route.path} element={route.element} />
          ))}
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Rozetlerim (#373)", () => {
  beforeEach(() => {
    vi.mocked(hasSession).mockReturnValue(true);
  });
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("menüde Profil'in altında, yalnızca oturumluyken", () => {
    expect(routes[0]).toMatchObject({
      path: "badges",
      navLabel: "Rozetlerim",
      navOrder: 91,
      navAuth: "signedIn",
    });
  });

  it("aktivite ve lokasyon rozetlerini ilerlemeleriyle gösterir; check-in notu var", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: COLLECTION } as never);
    renderAt("/badges");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Rozetlerim" }),
    ).toBeTruthy();
    expect(screen.getByText(CHECK_IN_NOTE)).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/badges");

    const activity = await screen.findByRole("region", {
      name: "Aktivite rozetleri (0/1)",
    });
    expect(within(activity).getByText("2/5 lokasyon")).toBeTruthy();

    const location = screen.getByRole("region", {
      name: "Lokasyon rozetleri (1/2)",
    });
    expect(
      within(location).getByText("Kütüphane · Kazanıldı · 12.12.2026"),
    ).toBeTruthy();
    expect(
      within(location).getByText("Spor · Henüz check-in yapılmadı"),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: /check-in/i })).toBeNull();
  });

  it("kazanılan rozette kilit yok, kazanılmayanda var; durum yazıyla da okunur", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: COLLECTION } as never);
    renderAt("/badges");

    const locations = within(
      await screen.findByRole("region", { name: "Lokasyon rozetleri (1/2)" }),
    );
    const itemOf = (name: string) =>
      locations.getByText(name).closest("li") as HTMLElement;
    expect(locations.getAllByRole("listitem")).toHaveLength(2);
    expect(within(itemOf("Merkez Kütüphane")).queryByTestId("badge-lock")).toBeNull();
    expect(within(itemOf("Stadyum")).getByTestId("badge-lock")).toBeTruthy();
  });

  it("sıradaki aktivite rozetini ve ilerlemeyi gösterir", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: COLLECTION } as never);
    renderAt("/badges");

    const next = await screen.findByRole("region", { name: "Sıradaki: Kaşif" });
    expect(within(next).getByText("2/5 lokasyon, 3 lokasyon kaldı")).toBeTruthy();
    const bar = within(next).getByRole("progressbar");
    expect(bar.getAttribute("aria-valuenow")).toBe("2");
    expect(bar.getAttribute("aria-valuemax")).toBe("5");
  });

  it("bütün aktivite rozetleri kazanıldıysa tamamlandığını söyler", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      data: {
        ...COLLECTION,
        visited_count: 5,
        activity_badges: [
          { ...COLLECTION.activity_badges[0], earned_at: "2026-12-12T09:00:00Z" },
        ],
      },
    } as never);
    renderAt("/badges");

    expect(
      await screen.findByText("Bütün aktivite rozetlerini kazandınız."),
    ).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("yüklenemezse hata ve tekrar dene gösterir", async () => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce({
        error: {
          error: {
            code: "INTERNAL_ERROR",
            message: "Beklenmeyen bir hata oluştu.",
          },
        },
        response: { status: 500 },
      } as never)
      .mockResolvedValueOnce({ data: COLLECTION } as never);
    renderAt("/badges");

    expect(
      await screen.findByText("Beklenmeyen bir hata oluştu."),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(
      await screen.findByRole("region", { name: "Aktivite rozetleri (0/1)" }),
    ).toBeTruthy();
  });

  it("oturum yoksa giriş çağrısı gösterir, istek atmaz", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderAt("/badges");
    expect(
      screen.getByRole("heading", { name: "Oturum gerekli" }),
    ).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});
