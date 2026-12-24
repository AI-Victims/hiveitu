/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { ListingOut, UserOut } from "../form";
import { ListingsPage } from "./ListingsPage";

vi.mock("../../../app/api", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
  },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const STUDENT_USER: UserOut = {
  id: 1,
  email: "ogrenci@itu.edu.tr",
  full_name: "Öğrenci B",
  email_verified: true,
  roles: ["student"],
};

const CLUB_REP_USER: UserOut = {
  id: 2,
  email: "kulup@itu.edu.tr",
  full_name: "Kulüp Temsilcisi",
  email_verified: true,
  roles: ["club_rep"],
};

function makeListing(overrides: Partial<ListingOut> = {}): ListingOut {
  return {
    id: 101,
    category: "sport",
    title: "Tenis maçı",
    description: "Çiftler oyunu",
    place: "İTÜ Kortları",
    starts_at: "2030-07-10T16:00:00Z",
    capacity: 2,
    participant_count: 1,
    status: "active",
    is_removed: false,
    author: { id: 9, full_name: "Öğrenci A" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: "2030-07-01T10:00:00Z",
    updated_at: "2030-07-01T10:00:00Z",
    ...overrides,
  };
}

function renderListingsPage(initialPath = "/listings") {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/listings" element={<ListingsPage />} />
          <Route path="/listings/new" element={<div>Yeni ilan sayfası</div>} />
          <Route path="/listings/:listingId" element={<div>Detay sayfası</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("ListingsPage", () => {
  it("shows login prompt when user has no session", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderListingsPage();

    expect(screen.getByText("Oturum gerekli")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("filters listings by category (MT-US11-02) and supports cursor pagination", async () => {
    const sportItem = makeListing({ id: 1, category: "sport", title: "Halı saha" });
    const gameItem = makeListing({ id: 2, category: "game", title: "Kutu oyunu" });
    const secondPageItem = makeListing({ id: 3, category: "sport", title: "Voleybol" });

    vi.mocked(api.GET).mockImplementation((path: string, init?: { params?: { query?: { category?: string; cursor?: string } } }) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      const query = init?.params?.query;
      if (query?.category === "sport") {
        if (query.cursor === "c1") {
          return Promise.resolve({
            data: { items: [secondPageItem], next_cursor: null },
          } as never);
        }
        return Promise.resolve({
          data: { items: [sportItem], next_cursor: "c1" },
        } as never);
      }
      return Promise.resolve({
        data: { items: [sportItem, gameItem], next_cursor: null },
      } as never);
    });

    renderListingsPage();

    expect(await screen.findByText("Halı saha")).toBeTruthy();
    expect(screen.getByText("Kutu oyunu")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Yeni ilan" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Spor" }));

    expect(await screen.findByText("Halı saha")).toBeTruthy();
    expect(screen.queryByText("Kutu oyunu")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
    expect(await screen.findByText("Voleybol")).toBeTruthy();
  });

  it("updates occupancy via 1-step join and leave (MT-US11-01, NFR-07) and handles LISTING_FULL", async () => {
    const initial = makeListing({
      id: 42,
      title: "Kapasiteli ilan",
      capacity: 1,
      participant_count: 0,
      is_participant: false,
    });
    const joined = makeListing({
      ...initial,
      participant_count: 1,
      is_participant: true,
    });

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: { items: [initial], next_cursor: null } } as never);
    });

    vi.mocked(api.POST)
      .mockResolvedValueOnce({ data: joined } as never)
      .mockResolvedValueOnce({ data: initial } as never)
      .mockResolvedValueOnce({
        error: { error: { code: "LISTING_FULL", message: "Full" } },
      } as never);

    renderListingsPage();

    expect(await screen.findByText("Doluluk: 0/1")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Katıl" }));

    expect(await screen.findByText("Doluluk: 1/1")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ayrıl" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Ayrıl" }));
    expect(await screen.findByText("Doluluk: 0/1")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Katıl" }));
    expect(await screen.findByText("İlanın kapasitesi doldu.")).toBeTruthy();
  });

  it("hides create and join/leave controls for non-student roles", async () => {
    const activeItem = makeListing({ id: 55, title: "Satranç", status: "active" });
    const cancelledItem = makeListing({ id: 56, title: "İptal edilmiş", status: "cancelled" });

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: CLUB_REP_USER } as never);
      }
      return Promise.resolve({
        data: { items: [activeItem, cancelledItem], next_cursor: null },
      } as never);
    });

    renderListingsPage();

    expect(await screen.findByText("Satranç")).toBeTruthy();
    expect(screen.getByText("İptal edilmiş")).toBeTruthy();
    expect(
      screen.getByText(/yeni ilan açma ve ilanlara katılma işlemleri yalnızca öğrenci hesaplarına/i),
    ).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Yeni ilan" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Katıl" })).toBeNull();
  });

  describe("empty state (#464)", () => {
    function serveEmpty(user: unknown, listings: () => Promise<unknown> = () =>
      Promise.resolve({ data: { items: [], next_cursor: null } })) {
      vi.mocked(api.GET).mockImplementation(((path: string) =>
        path === "/api/v1/users/me" ? Promise.resolve({ data: user }) : listings()) as never);
    }

    it("offers students to open the first listing, also in an empty category", async () => {
      serveEmpty(STUDENT_USER);
      renderListingsPage();

      expect(await screen.findByRole("heading", { name: "Henüz yaklaşan ilan yok" })).toBeTruthy();
      expect(screen.getByTestId("empty-illustration-listings")).toBeTruthy();
      const create = await screen.findByRole("link", { name: "İlan ver" });
      expect(create.getAttribute("href")).toBe("/listings/new");

      fireEvent.click(screen.getByRole("button", { name: "Oyun" }));
      expect(
        await screen.findByRole("heading", { name: "Bu kategoride yaklaşan ilan yok" }),
      ).toBeTruthy();
      expect(screen.getByRole("link", { name: "İlan ver" })).toBeTruthy();
    });

    it("announces again when moving between empty categories that were already loaded", async () => {
      serveEmpty(STUDENT_USER);
      renderListingsPage();
      for (const name of ["Oyun", "Diğer"]) {
        fireEvent.click(await screen.findByRole("button", { name }));
        await screen.findByRole("heading", { name: "Bu kategoride yaklaşan ilan yok" });
      }
      await waitFor(() => expect(screen.getByRole("status").textContent).not.toBe(""));

      fireEvent.click(screen.getByRole("button", { name: "Oyun" }));

      // Metin aynı kaldığı için ancak alan baştan kurulursa yeniden okunur.
      expect(screen.getByRole("status").textContent).toBe("");
      await waitFor(() =>
        expect(screen.getByRole("status").textContent).toContain("Bu kategoride yaklaşan ilan yok."),
      );
    });

    it("does not offer it to accounts that cannot open a listing", async () => {
      serveEmpty(CLUB_REP_USER);
      renderListingsPage();

      expect(await screen.findByRole("heading", { name: "Henüz yaklaşan ilan yok" })).toBeTruthy();
      expect(await screen.findByText(/yalnızca öğrenci hesaplarına açıktır/)).toBeTruthy();
      expect(screen.queryByRole("link", { name: "İlan ver" })).toBeNull();
      expect(screen.queryByText(/ilk ilanı siz/)).toBeNull();
    });

    it("is not shown while loading or on errors", async () => {
      serveEmpty(STUDENT_USER, () => new Promise(() => {}));
      renderListingsPage();
      expect(await screen.findByText("İlanlar yükleniyor…")).toBeTruthy();
      expect(screen.queryByTestId("empty-illustration-listings")).toBeNull();
      cleanup();

      serveEmpty(STUDENT_USER, () =>
        Promise.resolve({ error: { error: { code: "INTERNAL" } }, response: { status: 500 } }),
      );
      renderListingsPage();
      expect(await screen.findByRole("button", { name: "Tekrar dene" })).toBeTruthy();
      expect(screen.queryByTestId("empty-illustration-listings")).toBeNull();
    });
  });
});
