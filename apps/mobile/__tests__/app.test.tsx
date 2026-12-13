import type { UnauthorizedReason } from "@hiveitu/shared";
import { act, renderRouter, screen } from "expo-router/testing-library";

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

// Gerçek istemci kurulmaz; oturum kapanma olayı testten tetiklenir.
const mockSessionEndedListeners = new Set<(reason: UnauthorizedReason) => void>();
jest.mock("../src/lib/api", () => ({
  onSessionEnded: (listener: (reason: UnauthorizedReason) => void) => {
    mockSessionEndedListeners.add(listener);
    return () => {
      mockSessionEndedListeners.delete(listener);
    };
  },
}));

// Jest paket klasöründen (apps/mobile) çalışır; renderRouter yolu oraya göre çözer.
const APP_DIR = "./app";
const TABS = ["Keşfet", "İlanlar", "Dersler", "Bildirimler", "Profil"];

// tokenStore modül düzeyinde tekil (bellek önbelleği); her test onu kendisi ayarlar.
beforeEach(async () => {
  mockSessionEndedListeners.clear();
  await tokenStore.clearTokens();
});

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
