import * as SecureStore from "expo-secure-store";

import { ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, createTokenStore } from "../secureStore";

// Testteki ve izole yüklenen modüllerdeki sahte SecureStore aynı depoyu görür.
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

const items = mockItems;
const getItemAsync = SecureStore.getItemAsync as jest.Mock;
const setItemAsync = SecureStore.setItemAsync as jest.Mock;
const deleteItemAsync = SecureStore.deleteItemAsync as jest.Mock;

beforeEach(() => {
  items.clear();
  jest.clearAllMocks();
});

test("anahtar adları SecureStore'un kabul ettiği karakterlerden oluşur", () => {
  for (const key of [ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY]) {
    expect(key).toMatch(/^[A-Za-z0-9._-]+$/);
  }
  expect(ACCESS_TOKEN_KEY).not.toBe(REFRESH_TOKEN_KEY);
});

test("uygulama yeniden açıldığında saklanan token'ları SecureStore'dan okur", async () => {
  items.set(ACCESS_TOKEN_KEY, "access-1");
  items.set(REFRESH_TOKEN_KEY, "refresh-1");
  const store = createTokenStore();

  await expect(store.getAccessToken()).resolves.toBe("access-1");
  await expect(store.getRefreshToken()).resolves.toBe("refresh-1");
});

test("token yoksa null döner", async () => {
  const store = createTokenStore();

  await expect(store.getAccessToken()).resolves.toBeNull();
  await expect(store.getRefreshToken()).resolves.toBeNull();
});

test("SecureStore her anahtar için yalnızca bir kez okunur, eşzamanlı ilk çağrılar dahil", async () => {
  items.set(ACCESS_TOKEN_KEY, "access-1");
  items.set(REFRESH_TOKEN_KEY, "refresh-1");
  const store = createTokenStore();

  await Promise.all([store.getAccessToken(), store.getAccessToken(), store.getRefreshToken()]);
  await store.getAccessToken();
  await store.getRefreshToken();

  expect(getItemAsync).toHaveBeenCalledTimes(2);
});

test("setTokens ikisini de SecureStore'a yazar ve sonraki okumalar yeni değerleri döner", async () => {
  items.set(ACCESS_TOKEN_KEY, "access-1");
  items.set(REFRESH_TOKEN_KEY, "refresh-1");
  const store = createTokenStore();

  await store.setTokens({ accessToken: "access-2", refreshToken: "refresh-2" });

  expect(items.get(ACCESS_TOKEN_KEY)).toBe("access-2");
  expect(items.get(REFRESH_TOKEN_KEY)).toBe("refresh-2");
  await expect(store.getAccessToken()).resolves.toBe("access-2");
  await expect(store.getRefreshToken()).resolves.toBe("refresh-2");
  expect(getItemAsync).not.toHaveBeenCalled();
});

test("ilk okuma sürerken yazılan token'lar eski okumayla ezilmez", async () => {
  items.set(ACCESS_TOKEN_KEY, "access-old");
  items.set(REFRESH_TOKEN_KEY, "refresh-old");
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  getItemAsync.mockImplementation(async (key: string) => {
    const value = items.get(key) ?? null;
    await gate;
    return value;
  });
  const store = createTokenStore();

  const firstRead = store.getAccessToken();
  await store.setTokens({ accessToken: "access-new", refreshToken: "refresh-new" });
  release();

  await expect(firstRead).resolves.toBe("access-new");
  await expect(store.getRefreshToken()).resolves.toBe("refresh-new");
});

test("clearTokens iki anahtarı da siler ve okumalar null döner", async () => {
  items.set(ACCESS_TOKEN_KEY, "access-1");
  items.set(REFRESH_TOKEN_KEY, "refresh-1");
  const store = createTokenStore();
  await store.getAccessToken();

  await store.clearTokens();

  expect(deleteItemAsync).toHaveBeenCalledWith(ACCESS_TOKEN_KEY);
  expect(deleteItemAsync).toHaveBeenCalledWith(REFRESH_TOKEN_KEY);
  expect(items.size).toBe(0);
  await expect(store.getAccessToken()).resolves.toBeNull();
  await expect(store.getRefreshToken()).resolves.toBeNull();
});

test("setTokens SecureStore'a yazamazsa hata çağırana döner", async () => {
  setItemAsync.mockRejectedValueOnce(new Error("keychain kilitli"));
  const store = createTokenStore();

  await expect(
    store.setTokens({ accessToken: "access-2", refreshToken: "refresh-2" }),
  ).rejects.toThrow("keychain kilitli");
});
