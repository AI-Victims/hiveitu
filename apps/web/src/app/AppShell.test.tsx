/* @vitest-environment jsdom */
import Campaign from "@mui/icons-material/Campaign";
import CampaignOutlined from "@mui/icons-material/CampaignOutlined";
import Notifications from "@mui/icons-material/Notifications";
import NotificationsOutlined from "@mui/icons-material/NotificationsOutlined";
import School from "@mui/icons-material/School";
import SchoolOutlined from "@mui/icons-material/SchoolOutlined";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "./AppShell";
import { AppThemeProvider, THEME_PREFERENCE_KEY } from "./themePreference";

function TestBadge() {
  return <span data-testid="nav-badge">3 okunmamış</span>;
}

vi.mock("./featureRoutes", () => ({
  featureRoutes: [
    // Sıra `navOrder`'a göre: Bildirimler (40) İlanlar'dan (30) sonra gelir.
    {
      path: "notifications",
      element: <div />,
      navLabel: "Bildirimler",
      navBadge: TestBadge,
      navIcon: NotificationsOutlined,
      navIconActive: Notifications,
      navOrder: 40,
      navTab: true,
    },
    {
      path: "courses",
      element: <div />,
      navLabel: "Dersler",
      navIcon: SchoolOutlined,
      navIconActive: School,
      navOrder: 20,
      navTab: true,
      navAuth: "signedIn",
    },
    {
      path: "listings",
      element: <div />,
      navLabel: "İlanlar",
      navIcon: CampaignOutlined,
      navIconActive: Campaign,
      navOrder: 30,
      navTab: true,
    },
    { path: "listings/new", element: <div /> },
    { path: "auth/login", element: <div />, navLabel: "Giriş", navOrder: 5, navAuth: "signedOut" },
    { path: "profile", element: <div />, navLabel: "Profil", navOrder: 90, navAuth: "signedIn" },
    {
      path: "moderation",
      element: <div />,
      navLabel: "Moderasyon",
      navOrder: 200,
      navAuth: "signedIn",
      navRoles: ["community_moderator", "admin"],
    },
  ],
}));

const mockUser = vi.hoisted(() => ({ roles: [] as string[] }));
const mockApi = vi.hoisted(() => ({
  GET: vi.fn(async (path: string) => {
    if (path === "/api/v1/users/me") {
      return {
        data: {
          id: 7,
          email: "ayse@itu.edu.tr",
          full_name: "Ayşe Yılmaz",
          email_verified: true,
          roles: mockUser.roles,
        },
      };
    }
    if (path === "/api/v1/profiles/{user_id}") {
      return {
        data: {
          id: 7,
          full_name: "Ayşe Yılmaz",
          hide_location_badges: false,
          badges: [{}, {}, {}],
          communities: [{}],
          active_listings: [],
        },
      };
    }
    return { data: undefined };
  }),
  logout: vi.fn(async () => {
    window.localStorage.removeItem("hiveitu.access_token");
    window.localStorage.removeItem("hiveitu.refresh_token");
    window.dispatchEvent(new Event("hiveitu:auth-changed"));
  }),
}));
vi.mock("./api", () => ({ api: mockApi }));

function signIn() {
  window.localStorage.setItem("hiveitu.access_token", "a");
  window.localStorage.setItem("hiveitu.refresh_token", "r");
}

function renderShell(initialPath = "/listings") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <AppThemeProvider>
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[initialPath]}>
          <AppShell />
        </MemoryRouter>
      </QueryClientProvider>
    </AppThemeProvider>,
  );
}

function mainNav() {
  return within(screen.getByRole("navigation", { name: "Ana menü", hidden: true }));
}

beforeEach(() => {
  mockUser.roles = [];
  window.localStorage.clear();
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
});

describe("AppShell sol menü (masaüstü)", () => {
  it("rozeti yalnızca navBadge verilen öğede, etiketin yanında çizer", () => {
    renderShell();

    const notifications = mainNav().getByRole("link", { name: /Bildirimler/, hidden: true });
    expect(within(notifications).getByTestId("nav-badge")).toBeTruthy();
    expect(notifications.textContent).toBe("Bildirimler3 okunmamış");

    const listings = mainNav().getByRole("link", { name: "İlanlar", hidden: true });
    expect(within(listings).queryByTestId("nav-badge")).toBeNull();
  });

  it("öğeleri navOrder'a göre sıralar ve seçili sayfayı işaretler", () => {
    renderShell("/listings/12");

    const names = mainNav()
      .getAllByRole("link", { hidden: true })
      .map((link) => link.textContent)
      .filter((text) => text !== "HiveITU" && text !== "HiveITUH");
    expect(names).toEqual(["Giriş", "İlanlar", "Bildirimler3 okunmamış"]);

    const listings = mainNav().getByRole("link", { name: "İlanlar", hidden: true });
    expect(listings.getAttribute("aria-current")).toBe("page");
  });

  it("navLabel olmayan route'ları menüye koymaz", () => {
    renderShell();
    expect(screen.queryByRole("link", { name: /listings\/new/, hidden: true })).toBeNull();
  });

  it("oturumsuzken Giriş görünür, Profil ve Oluştur görünmez", () => {
    renderShell();
    expect(mainNav().getByRole("link", { name: "Giriş", hidden: true })).toBeTruthy();
    expect(mainNav().queryByRole("link", { name: "Profil", hidden: true })).toBeNull();
    expect(screen.queryByRole("button", { name: "Oluştur", hidden: true })).toBeNull();
  });

  it("girişliyken Profil, Oluştur menüsü ve profil kartı görünür", async () => {
    signIn();
    renderShell();

    expect(mainNav().getByRole("link", { name: "Profil", hidden: true })).toBeTruthy();
    expect(mainNav().queryByRole("link", { name: "Giriş", hidden: true })).toBeNull();
    expect(await mainNav().findByText("@ayse")).toBeTruthy();

    fireEvent.click(mainNav().getByRole("button", { name: "Oluştur", hidden: true }));
    const menu = await screen.findByRole("menu");
    const actions = within(menu)
      .getAllByRole("menuitem")
      .map((item) => [item.textContent, item.getAttribute("href")]);
    expect(actions).toEqual([
      ["İlan ver", "/listings/new"],
      ["Etkinlik oluştur", "/events/new"],
      ["Dilekçe yaz", "/petitions/new"],
    ]);
  });

  it("yönetim bağlantısını yalnızca yetkili role gösterir", async () => {
    signIn();
    renderShell();
    expect(await mainNav().findByText("@ayse")).toBeTruthy();
    expect(mainNav().queryByRole("link", { name: "Moderasyon", hidden: true })).toBeNull();
    cleanup();

    mockUser.roles = ["community_moderator"];
    signIn();
    renderShell();
    expect(await mainNav().findByRole("link", { name: "Moderasyon", hidden: true })).toBeTruthy();
  });

  it("profil kartı menüsünden çıkış yapılır ve Giriş geri gelir", async () => {
    signIn();
    renderShell();

    fireEvent.click(mainNav().getByRole("button", { name: "Hesap menüsü", hidden: true }));
    // #367: kullanıcı adı menüde yazmaz; ayırıcıdan sonra kırmızı "Çıkış yap".
    fireEvent.click(await screen.findByRole("menuitem", { name: "Çıkış yap" }));

    await waitFor(() => expect(mockApi.logout).toHaveBeenCalled());
    expect(await mainNav().findByRole("link", { name: "Giriş", hidden: true })).toBeTruthy();
  });

  it("oturum açıkken sağ sütunda Bugün ve Son bildirimler kutuları var (#367)", async () => {
    signIn();
    renderShell();

    const rail = screen.getByLabelText("Özet");
    expect(rail.tagName).toBe("ASIDE");
    expect(within(rail).getByRole("heading", { name: "Bugün", hidden: true })).toBeTruthy();
    expect(
      within(rail).getByRole("heading", { name: "Son bildirimler", hidden: true }),
    ).toBeTruthy();
    expect(within(rail).getByRole("link", { name: "Tüm etkinlikler", hidden: true })).toBeTruthy();
  });

  it("oturum yokken sağ sütun çizilmez (#367)", () => {
    renderShell();
    expect(screen.queryByLabelText("Özet")).toBeNull();
  });
});

// jsdom 1024px genişlikte çalışır; dar ekran öğeleri (`md: none`) gizli sayılır ve erişilebilir
// adları hesaplanmaz. Bu yüzden burada etiketleriyle aranırlar.
describe("AppShell dar ekran", () => {
  it("alt sekmelerde yalnızca navTab öğeleri ve rozet var", () => {
    renderShell();

    const tabs = within(screen.getByLabelText("Alt menü"));
    const links = tabs.getAllByRole("link", { hidden: true });
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["/listings", "/notifications"]);
    expect(within(links[1]!).getByTestId("nav-badge")).toBeTruthy();
    expect(links[0]!.getAttribute("aria-current")).toBe("page");
  });

  it("sol üstte profil düğmesi yok; sağdaki hızlı geçiş profili gösterir", async () => {
    signIn();
    renderShell();

    expect(screen.queryByLabelText("Menüyü aç")).toBeNull();
    fireEvent.click(screen.getByLabelText("Hızlı geçiş menüsünü aç"));

    const sheet = within(await screen.findByRole("presentation"));
    expect(await sheet.findByText("Ayşe Yılmaz")).toBeTruthy();
    expect(await sheet.findByText("@ayse")).toBeTruthy();
    expect(sheet.getByLabelText("3 rozet, 1 topluluk")).toBeTruthy();
    const notifications = sheet.getByRole("link", { name: /Bildirimler/ });
    expect(within(notifications).getByTestId("nav-badge")).toBeTruthy();
    expect(sheet.getByRole("link", { name: "Profil" })).toBeTruthy();
  });

  it("sağ üstteki hızlı geçiş paneli bölümleri, temayı ve büyük metni bağlar", async () => {
    signIn();
    renderShell("/listings");

    fireEvent.click(screen.getByLabelText("Hızlı geçiş menüsünü aç"));
    expect(
      await screen.findByRole("button", { name: "Hızlı geçiş menüsünü kapat" }),
    ).toBeTruthy();

    expect(screen.getByRole("heading", { name: "Hızlı geçiş", hidden: true })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Dersler" }).getAttribute("href")).toBe("/courses");
    expect(screen.getByRole("link", { name: "Listem" }).getAttribute("href")).toBe(
      "/courses?tab=mine",
    );
    expect(screen.getByRole("link", { name: "İlanlar" }).getAttribute("aria-current")).toBe(
      "page",
    );
    expect(screen.getByRole("link", { name: "Tüm ayarlar" }).getAttribute("href")).toBe(
      "/auth/account",
    );

    fireEvent.click(screen.getByRole("switch", { name: "Koyu mod" }));
    fireEvent.click(screen.getByRole("radio", { name: "Vişne" }));
    expect(JSON.parse(window.localStorage.getItem(THEME_PREFERENCE_KEY) ?? "null")).toEqual({
      mode: "dark",
      palette: "visne",
    });

    fireEvent.click(screen.getByRole("switch", { name: "Büyük metin" }));
    expect(document.documentElement.dataset.textSize).toBe("large");
    expect(window.localStorage.getItem("hiveitu.largeText")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: "Hızlı geçiş menüsünü kapat" }));
    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Hızlı geçiş menüsünü kapat" }),
      ).toBeNull(),
    );
  });

  it("girişliyken sağ altta + düğmesi var, oturumsuzken yok", () => {
    renderShell();
    expect(screen.queryAllByLabelText("Oluştur")).toHaveLength(0);
    cleanup();

    signIn();
    renderShell();
    // Biri sol menüde (masaüstü), biri sağ altta (dar ekran).
    expect(screen.getAllByLabelText("Oluştur")).toHaveLength(2);
  });
});

describe("Görünüm", () => {
  it("ortak kontrolleri kullanır; koyu mod ve renk teması seçimi saklanır", async () => {
    renderShell();
    fireEvent.click(screen.getByRole("button", { name: "Görünüm", hidden: true }));

    const dialog = within(await screen.findByRole("dialog", { name: "Görünüm" }));
    expect((dialog.getByRole("switch", { name: "Koyu mod" }) as HTMLInputElement).checked).toBe(
      false,
    );
    expect((dialog.getByRole("radio", { name: "Kehribar" }) as HTMLInputElement).checked).toBe(true);
    for (const label of ["Taş", "Vişne", "Çivit"]) {
      expect(dialog.getByRole("radio", { name: label })).toBeTruthy();
    }
    expect(dialog.queryByRole("radio", { name: "Adaçayı" })).toBeNull();
    expect(dialog.queryByText("Kehribar")).toBeNull();

    fireEvent.click(dialog.getByRole("switch", { name: "Koyu mod" }));
    fireEvent.click(dialog.getByRole("radio", { name: "Çivit" }));

    expect(JSON.parse(window.localStorage.getItem(THEME_PREFERENCE_KEY) ?? "null")).toEqual({
      mode: "dark",
      palette: "civit",
    });
    expect((dialog.getByRole("switch", { name: "Koyu mod" }) as HTMLInputElement).checked).toBe(
      true,
    );
  });
});
