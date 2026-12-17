import type { UnauthorizedReason } from "@hiveitu/shared";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";

import { createQueryClient } from "../src/lib/queryClient";
import { tokenStore } from "../src/lib/secureStore";

// Sahte SecureStore: native modül yerine bellekte bir Map.
const mockItems = new Map<string, string>();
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
const TABS = ["Keşfet", "İlanlar", "Dersler", "Bildirimler", "Profil"];

// tokenStore modül düzeyinde tekil (bellek önbelleği); her test onu kendisi ayarlar.
beforeEach(async () => {
  mockSessionEndedListeners.clear();
  await tokenStore.clearTokens();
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

test("girişliyken 5 sekme Türkçe etiketleriyle görünür ve Keşfet açılır", async () => {
  await signedInBefore();
  await renderRouter(APP_DIR);

  for (const name of TABS) {
    expect(await screen.findByRole("button", { name })).toBeOnTheScreen();
  }
  expect(screen.getByRole("header", { name: "Keşfet" })).toBeOnTheScreen();
  expect(screen.queryByRole("header", { name: "Giriş yap" })).toBeNull();
  expect(screen).toHavePathname("/");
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
