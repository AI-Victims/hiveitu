import type { UnauthorizedReason } from "@hiveitu/shared";
import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { act, fireEvent, renderRouter, screen, waitFor, within } from "expo-router/testing-library";
import { StyleSheet } from "react-native";

import { createQueryClient } from "../src/lib/queryClient";
import { tokenStore } from "../src/lib/secureStore";
import { THEME_PREFERENCE_KEY } from "../src/lib/themePreference";
import { themeFor } from "../src/theme";

// Bu dosyadaki testler uygulamanın tamamını render eder; CI yoğunken Jest'in varsayılan
// 5 sn sınırı kod hatası olmadan aşılabiliyor (#418).
jest.setTimeout(15000);

// Sahte SecureStore: native modül yerine bellekte bir Map.
const mockItems = new Map<string, string>();
// Dersler sekmesi WebView açar; testte yerel modül yok, yer tutucu yeterli.
jest.mock("react-native-webview", () => {
  const { View } = jest.requireActual<typeof import("react-native")>("react-native");
  return { __esModule: true, WebView: View, default: View };
});

jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async (key: string) => mockItems.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => {
    mockItems.set(key, value);
  }),
  deleteItemAsync: jest.fn(async (key: string) => {
    mockItems.delete(key);
  }),
}));

// Gerçek istemci kurulmaz; oturum kapanma olayı testten tetiklenir. Sekme rozeti okunmamış
// sayısını `getApi()` ile sorar.
const mockSessionEndedListeners = new Set<(reason: UnauthorizedReason) => void>();
const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("../src/lib/api", () => ({
  onSessionEnded: (listener: (reason: UnauthorizedReason) => void) => {
    mockSessionEndedListeners.add(listener);
    return () => {
      mockSessionEndedListeners.delete(listener);
    };
  },
  getApi: () => mockClient,
}));

// Kök düzenin sorgu istemcisi modül düzeyinde tekil; testler arasında temizlenebilsin diye
// aynı istemci döner. Hata testinde yeniden deneme beklenmesin.
jest.mock("../src/lib/queryClient", () => {
  const { QueryClient } = jest.requireActual("@tanstack/react-query");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return { createQueryClient: () => client };
});

// Jest paket klasöründen (apps/mobile) çalışır; renderRouter yolu oraya göre çözer.
const APP_DIR = "./app";
const TABS = ["Keşfet", "Dersler", "İlanlar", "Bildirimler"];
/** Sekme başına [pasif (çizgi), aktif (dolu)] ikon (#362). */
const TAB_ICONS = {
  Keşfet: ["compass-outline", "compass"],
  Dersler: ["school-outline", "school"],
  İlanlar: ["bullhorn-outline", "bullhorn"],
  Bildirimler: ["bell-outline", "bell"],
} as const;
const light = themeFor("kehribar-light").colors;

// tokenStore modül düzeyinde tekil (bellek önbelleği); her test onu kendisi ayarlar.
beforeEach(async () => {
  mockSessionEndedListeners.clear();
  await tokenStore.clearTokens();
  mockItems.delete(THEME_PREFERENCE_KEY);
  createQueryClient().clear();
  jest.clearAllMocks();
  serveUnread(0);
});

/** Okunmamış sayısı; `null` ise sunucu hata döner. Liste boş, okundu işaretleme sayıyı sıfırlar. */
function serveUnread(count: number | null) {
  let current = count;
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === "/api/v1/notifications/unread-count") {
      if (current === null) {
        return { error: { error: { code: "INTERNAL_ERROR", message: "Hata" } }, response: { status: 500 } };
      }
      return { data: { count: current }, response: { status: 200 } };
    }
    if (path === "/api/v1/users/me") {
      return {
        data: { id: 1, email: "ayse@itu.edu.tr", full_name: "Ayşe Yılmaz", email_verified: true, roles: [] },
        response: { status: 200 },
      };
    }
    if (path === "/api/v1/profiles/{user_id}") {
      return {
        data: {
          id: 1,
          full_name: "Ayşe Yılmaz",
          hide_location_badges: false,
          badges: [{}, {}, {}],
          communities: [{}, {}],
          active_listings: [],
        },
        response: { status: 200 },
      };
    }
    if (path === "/api/v1/notifications") {
      return { data: { items: [], next_cursor: null }, response: { status: 200 } };
    }
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.POST.mockImplementation(async () => {
    current = 0;
    return { response: { status: 204 } };
  });
}

async function signedInBefore() {
  await tokenStore.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
}

/** İkonun fonttaki karakteri; ikonlar ekranda bu metinle çizilir. */
function glyphOf(icon: keyof typeof MaterialCommunityIcons.glyphMap) {
  return String.fromCodePoint(Number(MaterialCommunityIcons.glyphMap[icon]));
}

/**
 * Sekmenin görünen ikonunun rengi. Sekme çubuğu aktif ve pasif ikonu üst üste çizer, seçili
 * olmayanı `opacity: 0` ile gizler. İkonlar ekran okuyucudan gizli olduğu için açıkça aranır.
 */
function visibleIconNow(title: keyof typeof TAB_ICONS) {
  const tab = within(screen.getByRole("button", { name: title }));
  const icons = [];
  for (const name of TAB_ICONS[title]) {
    for (const icon of tab.queryAllByText(glyphOf(name), { includeHiddenElements: true })) {
      if (StyleSheet.flatten(icon.parent?.props.style)?.opacity !== 0) icons.push({ name, icon });
    }
  }
  expect(icons).toHaveLength(1);
  return { name: icons[0].name, color: StyleSheet.flatten(icons[0].icon.props.style).color };
}

/** İkonlar çizilene kadar bekler. */
async function visibleIcon(title: keyof typeof TAB_ICONS) {
  let found: ReturnType<typeof visibleIconNow> | undefined;
  await waitFor(() => {
    found = visibleIconNow(title);
  });
  return found as ReturnType<typeof visibleIconNow>;
}

test("girişliyken 4 sekme Türkçe etiketleriyle görünür, Profil sekmede değil ve Keşfet açılır", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);

  for (const name of TABS) {
    expect(await screen.findByRole("button", { name })).toBeOnTheScreen();
  }
  expect(screen.queryByRole("button", { name: "Profil" })).toBeNull();
  expect(screen.getByRole("header", { name: "Keşfet" })).toBeOnTheScreen();
  expect(screen.queryByRole("header", { name: "Giriş yap" })).toBeNull();
  expect(screen).toHavePathname("/");
});

test("seçili sekmede dolu ikon ve ana renk, diğerlerinde çizgi ikon ve ikincil renk", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await screen.findByRole("button", { name: "Keşfet" });

  expect(await visibleIcon("Keşfet")).toEqual({ name: "compass", color: light.primary });
  for (const title of ["Dersler", "İlanlar", "Bildirimler"] as const) {
    expect(await visibleIcon(title)).toEqual({ name: TAB_ICONS[title][0], color: light.textSecondary });
  }

  await fireEvent.press(screen.getByRole("button", { name: "Bildirimler" }));

  await waitFor(() => expect(screen).toHavePathname("/notifications"));
  expect(await visibleIcon("Bildirimler")).toEqual({ name: "bell", color: light.primary });
  expect(await visibleIcon("Keşfet")).toEqual({ name: "compass-outline", color: light.textSecondary });
});

test("sekme ikonları ekran okuyucudan gizlidir", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await screen.findByRole("button", { name: "Keşfet" });

  for (const icon of Object.values(TAB_ICONS).map(([outline]) => outline)) {
    const glyph = glyphOf(icon);
    expect(await screen.findAllByText(glyph, { includeHiddenElements: true })).not.toHaveLength(0);
    expect(screen.queryAllByText(glyph, { includeHiddenElements: false })).toHaveLength(0);
  }
});

test("oturum yokken giriş ekranına yönlendirir, sekmeler görünmez", async () => {
  await renderRouter(APP_DIR);

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "Keşfet" })).toBeNull();
  expect(screen).toHavePathname("/sign-in");
});

test("oturumsuzken bir sekme adresi açılırsa giriş ekranı gelir", async () => {
  await renderRouter(APP_DIR, { initialUrl: "/profile" });

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  expect(screen.queryByRole("header", { name: "Profil" })).toBeNull();
});

test("sunucu oturumu kapatınca giriş ekranına döner", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await screen.findByRole("button", { name: "Keşfet" });

  await act(async () => {
    for (const listener of [...mockSessionEndedListeners]) listener({ status: 401, code: "SESSION_EXPIRED" });
  });

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "Keşfet" })).toBeNull();
});

test("okunmamış bildirim varsa Bildirimler sekmesinde sayı rozeti görünür", async () => {
  serveUnread(3);
  await signedInBefore();
  await renderRouter(APP_DIR);

  expect(
    await screen.findByRole("button", { name: "Bildirimler, 3 okunmamış" }),
  ).toBeOnTheScreen();
  expect(screen.getByText("3")).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/notifications/unread-count");
});

test("okunmamış yoksa rozet görünmez ve sekme yalnızca adıyla okunur", async () => {
  serveUnread(0);
  await signedInBefore();
  await renderRouter(APP_DIR);

  await waitFor(() =>
    expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/notifications/unread-count"),
  );
  expect(await screen.findByRole("button", { name: "Bildirimler" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: /okunmamış/ })).toBeNull();
});

test("99'dan fazla okunmamış varsa rozette 99+ yazar", async () => {
  serveUnread(150);
  await signedInBefore();
  await renderRouter(APP_DIR);

  expect(
    await screen.findByRole("button", { name: "Bildirimler, 150 okunmamış" }),
  ).toBeOnTheScreen();
  expect(screen.getByText("99+")).toBeOnTheScreen();
});

test("okunmamış sayısı alınamazsa rozet gösterilmez, sekmeler çalışır", async () => {
  serveUnread(null);
  await signedInBefore();
  await renderRouter(APP_DIR);

  await waitFor(() =>
    expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/notifications/unread-count"),
  );
  for (const name of TABS) {
    expect(await screen.findByRole("button", { name })).toBeOnTheScreen();
  }
});

test("tümünü okundu işaretleyince sekme rozeti kalkar", async () => {
  serveUnread(2);
  await signedInBefore();
  await renderRouter(APP_DIR);

  await fireEvent.press(await screen.findByRole("button", { name: "Bildirimler, 2 okunmamış" }));
  await fireEvent.press(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 2 okunmamış" }),
  );

  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/notifications/read-all");
  expect(await screen.findByRole("button", { name: "Bildirimler" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: /Bildirimler, \d+ okunmamış/ })).toBeNull();
});

test("sol üstte profil düğmesi yok; sağdaki hızlı geçiş profili ve bağlantıları gösterir", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  expect(await screen.findByRole("header", { name: "Keşfet" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "Menüyü aç" })).toBeNull();

  await fireEvent.press(screen.getByRole("button", { name: "Hızlı geçiş menüsünü aç" }));

  expect(await screen.findByTestId("quick-access-sheet")).toBeOnTheScreen();
  expect(await screen.findByText("@ayse")).toBeOnTheScreen();
  expect(screen.getAllByText("Ayşe Yılmaz").length).toBeGreaterThan(0);
  expect(await screen.findByLabelText("3 rozet, 2 topluluk")).toBeOnTheScreen();
  expect(screen.getByText(/Rozet$/)).toBeOnTheScreen();
  // Web'deki sol menüyle aynı sıra (#370); mobilde sayfası olmayanlar ve Hesabım yok.
  const links = screen
    .getAllByRole("link")
    .filter((link) => link.props.accessibilityLabel !== "Hızlı geçiş menüsünü kapat");
  expect(links.map((link) => link.props.accessibilityLabel)).toEqual([
    "Etkinlikler",
    "Dersler",
    "İlanlar",
    "Bildirimler",
    "Topluluklar",
    "Dilekçeler",
    "Çalışma Grupları",
    "Slayt Asistanı",
    "Profil",
    "Rozetlerim",
    "Check-in",
  ]);
  expect(screen.getByRole("link", { name: "Etkinlikler" })).toBeSelected();
  expect(screen.getByRole("link", { name: "Profil" })).not.toBeSelected();
  expect(screen.queryByRole("link", { name: "Hesabım" })).toBeNull();

  await fireEvent.press(screen.getByRole("link", { name: "Profil" }));

  await waitFor(() => expect(screen).toHavePathname("/profile"));
  await waitFor(() => expect(screen.queryByTestId("quick-access-sheet")).toBeNull());
});

test("hızlı geçişteki ders bağlantıları Dersler sekmesini ilgili bölümle açar (#370)", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));
  await fireEvent.press(await screen.findByRole("link", { name: "Slayt Asistanı" }));

  await waitFor(() => expect(screen).toHavePathname("/courses"));
  expect(screen).toHaveSearchParams(expect.objectContaining({ section: "slides" }));
});

test.each([
  ["Topluluklar", "communities"],
  ["Dilekçeler", "petitions"],
])("hızlı geçişteki %s ilgili bölümü açar ve menüde seçili görünür (#491)", async (name, section) => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));
  expect(await screen.findByRole("link", { name })).not.toBeSelected();
  await fireEvent.press(screen.getByRole("link", { name }));

  await waitFor(() => expect(screen).toHavePathname("/courses"));
  expect(screen).toHaveSearchParams(expect.objectContaining({ section }));

  await waitFor(() => expect(screen.queryByTestId("quick-access-sheet")).toBeNull());
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));
  expect(await screen.findByRole("link", { name })).toBeSelected();
  expect(screen.getByRole("link", { name: "Dersler" })).not.toBeSelected();
});

test("hızlı geçişte Çıkış yap kırmızıdır (#370)", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));
  const signOut = await screen.findByRole("button", { name: "Çıkış yap" });
  expect(within(signOut).getByText("Çıkış yap")).toHaveStyle({
    color: themeFor("kehribar-light").colors.error,
  });
});

test("dışarı dokununca hızlı geçiş paneli kapanır", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));
  expect(await screen.findByTestId("quick-access-sheet")).toBeOnTheScreen();

  // Panel açıkken ekran okuyucu yalnızca paneli görür (accessibilityViewIsModal); katman gizlidir.
  await fireEvent.press(
    screen.getByRole("button", {
      name: "Hızlı geçiş menüsünü dışarıdan kapat",
      includeHiddenElements: true,
    }),
  );

  await waitFor(() => expect(screen.queryByTestId("quick-access-sheet")).toBeNull());
  expect(screen).toHavePathname("/");
});

test("Görünüm'den koyu mod ve renk teması seçilir; renkler değişir ve seçim saklanır", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hızlı geçiş menüsünü aç" }));

  expect(await screen.findByRole("header", { name: "Hızlı geçiş" })).toBeOnTheScreen();
  expect(screen.getByRole("switch", { name: "Koyu mod" })).not.toBeChecked();
  expect(screen.getByRole("radio", { name: "Kehribar" })).toBeChecked();
  for (const label of ["Taş", "Vişne", "Çivit"]) {
    expect(screen.getByRole("radio", { name: label })).toBeOnTheScreen();
  }
  expect(screen.queryByRole("radio", { name: "Adaçayı" })).toBeNull();
  expect(screen.queryByText("Kehribar")).toBeNull();

  await fireEvent(screen.getByRole("switch", { name: "Koyu mod" }), "valueChange", true);

  expect(screen.getByRole("switch", { name: "Koyu mod" })).toBeChecked();
  expect((await visibleIcon("Keşfet")).color).toBe(themeFor("kehribar-dark").colors.primary);
  await waitFor(() =>
    expect(JSON.parse(mockItems.get(THEME_PREFERENCE_KEY) ?? "null")).toEqual({
      mode: "dark",
      palette: "kehribar",
    }),
  );

  await fireEvent.press(screen.getByRole("radio", { name: "Vişne" }));
  expect((await visibleIcon("Keşfet")).color).toBe(themeFor("visne-dark").colors.primary);
  await waitFor(() =>
    expect(JSON.parse(mockItems.get(THEME_PREFERENCE_KEY) ?? "null")).toEqual({
      mode: "dark",
      palette: "visne",
    }),
  );

  await fireEvent(screen.getByRole("switch", { name: "Koyu mod" }), "valueChange", false);
  expect((await visibleIcon("Keşfet")).color).toBe(themeFor("visne-light").colors.primary);
});

test("saklanan görünüm tercihi açılışta uygulanır", async () => {
  mockItems.set(THEME_PREFERENCE_KEY, JSON.stringify({ mode: "dark", palette: "arduvaz" }));
  await signedInBefore();
  await renderRouter(APP_DIR);
  await screen.findByRole("button", { name: "Keşfet" });

  await waitFor(() =>
    expect(visibleIconNow("Keşfet").color).toBe(themeFor("arduvaz-dark").colors.primary),
  );
});

test("sağ üstteki hızlı geçiş paneli bölümleri ve paylaşılan görünüm kontrollerini gösterir", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);
  await screen.findByRole("header", { name: "Keşfet" });

  await fireEvent.press(screen.getByRole("button", { name: "Hızlı geçiş menüsünü aç" }));

  expect(await screen.findByRole("header", { name: "Hızlı geçiş" })).toBeOnTheScreen();
  expect(screen.getByRole("link", { name: "Etkinlikler" })).toBeSelected();
  expect(screen.getByRole("link", { name: "Dersler" })).not.toBeSelected();
  expect(screen.getByRole("link", { name: "Profil" })).toBeOnTheScreen();
  expect(screen.getByRole("switch", { name: "Koyu mod" })).toBeOnTheScreen();
  expect(screen.getByRole("radio", { name: "Vişne" })).toBeOnTheScreen();
  expect(screen.getByRole("switch", { name: "Büyük metin" })).toBeOnTheScreen();

  await fireEvent(screen.getByRole("switch", { name: "Koyu mod" }), "valueChange", true);
  expect((await visibleIcon("Keşfet")).color).toBe(themeFor("kehribar-dark").colors.primary);

  await fireEvent(screen.getByRole("switch", { name: "Büyük metin" }), "valueChange", true);
  await waitFor(() => {
    expect(JSON.parse(mockItems.get(THEME_PREFERENCE_KEY) ?? "{}")).toMatchObject({ largeText: true });
  });
});
