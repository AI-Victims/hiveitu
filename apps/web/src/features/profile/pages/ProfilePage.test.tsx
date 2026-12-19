/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { Profile } from "../api";
import routes from "../routes";
import { ProfilePage } from "./ProfilePage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), PUT: vi.fn() },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const ME = {
  id: 1,
  email: "ben@itu.edu.tr",
  full_name: "Cemal Can",
  email_verified: true,
  roles: ["student"],
};

function makeProfile(overrides: Partial<Profile> = {}): Profile {
  return {
    id: 1,
    full_name: "Cemal Can",
    hide_location_badges: false,
    badges: [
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
        kind: "activity",
        name: "Kaşif",
        location_id: null,
        category: null,
        threshold: 5,
        earned_at: "2026-12-14T09:00:00Z",
        is_demo: true,
      },
    ],
    communities: [{ id: 8, code: "BLG 252E", name: "Veri Yapıları" }],
    active_listings: [
      {
        id: 42,
        category: "sport",
        title: "Akşam koşusu",
        place: "Stadyum",
        starts_at: "2030-07-10T16:00:00Z",
        capacity: 6,
        participant_count: 2,
      },
    ],
    ...overrides,
  };
}

let profiles: Record<number, Profile | "missing">;

function mockApi() {
  vi.mocked(api.GET).mockImplementation(((
    path: string,
    init?: { params?: { path?: { user_id?: number } } },
  ) => {
    if (path === "/api/v1/users/me") {
      return Promise.resolve({ data: ME });
    }
    if (path === "/api/v1/profiles/{user_id}") {
      const profile = profiles[init?.params?.path?.user_id ?? -1];
      if (!profile || profile === "missing") {
        return Promise.resolve({
          error: {
            error: { code: "USER_NOT_FOUND", message: "Kullanıcı bulunamadı." },
          },
          response: { status: 404 },
        });
      }
      return Promise.resolve({ data: profile });
    }
    throw new Error(`Beklenmeyen istek: ${path}`);
  }) as never);
  vi.mocked(api.PUT).mockImplementation(((
    _path: string,
    init: { body: { hide_location_badges: boolean } },
  ) =>
    Promise.resolve({
      data: { hide_location_badges: init.body.hide_location_badges },
    })) as never);
}

function renderAt(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/profile/:userId" element={<ProfilePage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
  profiles = {
    1: makeProfile(),
    2: makeProfile({
      id: 2,
      full_name: "Ayşe Demir",
      hide_location_badges: true,
      badges: [],
      communities: [],
      active_listings: [],
    }),
  };
  mockApi();
});

describe("ProfilePage", () => {
  it("/profile kendi profilini rozetler, topluluklar ve aktif ilanlarla gösterir", async () => {
    renderAt("/profile");

    expect(
      await screen.findByRole("heading", { name: "Cemal Can" }),
    ).toBeTruthy();
    expect(screen.getByText("Profilim")).toBeTruthy();

    const badges = screen.getByRole("list", { name: "Rozetler" });
    expect(within(badges).getByText("Merkez Kütüphane")).toBeTruthy();
    expect(within(badges).getByText("Konum rozeti · 12.12.2026")).toBeTruthy();
    expect(
      within(badges).getByText("Aktivite rozeti · 14.12.2026 · Demo"),
    ).toBeTruthy();

    const community = screen.getByRole("link", { name: /Veri Yapıları/ });
    expect(community.getAttribute("href")).toBe("/communities/8");

    const listing = screen.getByRole("link", { name: /Akşam koşusu/ });
    expect(listing.getAttribute("href")).toBe("/listings/42");
    expect(within(listing).getByText("Spor")).toBeTruthy();
    expect(within(listing).getByText("2/6 kişi")).toBeTruthy();
  });

  it("kendi profilinde rozet başlığındaki görünürlük düğmesi ayarı kaydeder (#373)", async () => {
    renderAt("/profile");

    const toggle = await screen.findByRole("switch", {
      name: "Lokasyon rozetlerimi başkalarından gizle",
    });
    expect(toggle.getAttribute("aria-checked")).toBe("false");
    expect(within(toggle).getByText("Herkese açık")).toBeTruthy();
    // Düğme Rozetler bölümünün başlığında; eski uzun açıklama metni yok.
    expect(
      within(screen.getByRole("region", { name: /^Rozetler/ })).getByRole(
        "switch",
      ),
    ).toBe(toggle);

    fireEvent.click(toggle);

    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/profiles/me/settings", {
        body: { hide_location_badges: true },
      }),
    );
    await waitFor(() =>
      expect(toggle.getAttribute("aria-checked")).toBe("true"),
    );
    expect(within(toggle).getByText("Yalnızca sen")).toBeTruthy();
  });

  it("/profile/<kendi id> de kendi profili sayılır", async () => {
    renderAt("/profile/1");

    expect(await screen.findByRole("switch")).toBeTruthy();
  });

  it("başkasının profilinde anahtar yoktur, gizleme notu ve boş durumlar görünür", async () => {
    renderAt("/profile/2");

    expect(
      await screen.findByRole("heading", { name: "Ayşe Demir" }),
    ).toBeTruthy();
    await waitFor(() =>
      expect(api.GET).toHaveBeenCalledWith("/api/v1/users/me"),
    );
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByText("Profilim")).toBeNull();
    expect(
      screen.getByText("Bu kullanıcı lokasyon rozetlerini gizliyor."),
    ).toBeTruthy();
    expect(screen.getByText("Henüz rozet yok.")).toBeTruthy();
    expect(screen.getByText("Henüz bir topluluğa üye değil.")).toBeTruthy();
    expect(screen.getByText("Aktif ilan yok.")).toBeTruthy();
  });

  it("kullanıcı yoksa sunucunun hata mesajını gösterir", async () => {
    profiles[3] = "missing";
    renderAt("/profile/3");

    expect(await screen.findByText("Kullanıcı bulunamadı.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeTruthy();
  });

  it("geçersiz kimlikte istek atmadan hata gösterir", async () => {
    renderAt("/profile/abc");

    expect(screen.getByText("Kullanıcı bulunamadı.")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalledWith(
      "/api/v1/profiles/{user_id}",
      expect.anything(),
    );
  });

  it("oturum yoksa giriş ister ve istek atmaz", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    const route = routes.find((r) => r.path === "profile");
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>{route?.element}</MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByText("Oturum gerekli")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});
