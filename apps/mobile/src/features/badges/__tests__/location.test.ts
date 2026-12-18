import * as Location from "expo-location";

import { LocationError, POSITION_TIMEOUT_MS, readCurrentPosition } from "../location";

jest.mock("expo-location", () => ({
  Accuracy: { Balanced: 3 },
  hasServicesEnabledAsync: jest.fn(),
  requestForegroundPermissionsAsync: jest.fn(),
  getCurrentPositionAsync: jest.fn(),
}));

const mocked = Location as jest.Mocked<typeof Location>;

function permission(granted: boolean, canAskAgain = true, extra: object = {}) {
  return { granted, canAskAgain, status: granted ? "granted" : "denied", expires: "never", ...extra } as never;
}

beforeEach(() => {
  jest.clearAllMocks();
  mocked.hasServicesEnabledAsync.mockResolvedValue(true);
  mocked.requestForegroundPermissionsAsync.mockResolvedValue(permission(true));
  mocked.getCurrentPositionAsync.mockResolvedValue({
    coords: { latitude: 41.1036, longitude: 29.0211, accuracy: 18.5 },
    timestamp: 0,
  } as never);
});

async function failure(): Promise<LocationError> {
  try {
    await readCurrentPosition();
  } catch (error) {
    if (error instanceof LocationError) return error;
    throw error;
  }
  throw new Error("hata beklenirdi");
}

test("izin verilince konumu bir kez, ön planda ve orta doğrulukla okur (NFR-10)", async () => {
  await expect(readCurrentPosition()).resolves.toEqual({
    latitude: 41.1036,
    longitude: 29.0211,
    accuracy_m: 18.5,
  });
  expect(mocked.requestForegroundPermissionsAsync).toHaveBeenCalledTimes(1);
  expect(mocked.getCurrentPositionAsync).toHaveBeenCalledTimes(1);
  expect(mocked.getCurrentPositionAsync).toHaveBeenCalledWith({ accuracy: 3 });
});

test("cihaz doğruluk bildirmezse doğruluk boş gönderilir", async () => {
  mocked.getCurrentPositionAsync.mockResolvedValue({
    coords: { latitude: 41.1, longitude: 29.02, accuracy: null },
    timestamp: 0,
  } as never);

  await expect(readCurrentPosition()).resolves.toEqual({
    latitude: 41.1,
    longitude: 29.02,
    accuracy_m: null,
  });
});

test("konum servisleri kapalıysa izin istemez", async () => {
  mocked.hasServicesEnabledAsync.mockResolvedValue(false);

  expect((await failure()).kind).toBe("services_off");
  expect(mocked.requestForegroundPermissionsAsync).not.toHaveBeenCalled();
  expect(mocked.getCurrentPositionAsync).not.toHaveBeenCalled();
});

test("izin reddedilirse konum okunmaz; tekrar sorulabiliyorsa 'denied'", async () => {
  mocked.requestForegroundPermissionsAsync.mockResolvedValue(permission(false, true));

  expect((await failure()).kind).toBe("denied");
  expect(mocked.getCurrentPositionAsync).not.toHaveBeenCalled();
});

test("izin kalıcı olarak reddedildiyse 'blocked' (ayarlardan açılmalı)", async () => {
  mocked.requestForegroundPermissionsAsync.mockResolvedValue(permission(false, false));

  expect((await failure()).kind).toBe("blocked");
  expect(mocked.getCurrentPositionAsync).not.toHaveBeenCalled();
});

test("konum alınamazsa 'unavailable'", async () => {
  mocked.getCurrentPositionAsync.mockRejectedValue(new Error("timeout"));

  expect((await failure()).kind).toBe("unavailable");
});

test.each([
  ["Android'de yaklaşık konum", { android: { accuracy: "coarse" } }],
  ["iOS'ta kesin konum kapalı", { ios: { scope: "whenInUse", accuracy: "reduced" } }],
])("%s izniyle konum okunmaz; 'imprecise' (kesin konum gerekir)", async (_name, extra) => {
  mocked.requestForegroundPermissionsAsync.mockResolvedValue(permission(true, true, extra));

  expect((await failure()).kind).toBe("imprecise");
  expect(mocked.getCurrentPositionAsync).not.toHaveBeenCalled();
});

test.each([
  ["Android'de kesin konum", { android: { accuracy: "fine" } }],
  ["iOS'ta kesin konum açık", { ios: { scope: "whenInUse", accuracy: "full" } }],
])("%s izniyle konum okunur", async (_name, extra) => {
  mocked.requestForegroundPermissionsAsync.mockResolvedValue(permission(true, true, extra));

  await expect(readCurrentPosition()).resolves.toMatchObject({ latitude: 41.1036 });
});

describe("zaman sınırı", () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  test("konum 20 sn içinde gelmezse 'unavailable' ve düğme takılı kalmaz", async () => {
    expect(POSITION_TIMEOUT_MS).toBe(20_000);
    mocked.getCurrentPositionAsync.mockReturnValue(new Promise(() => undefined));

    const result = failure();
    await jest.advanceTimersByTimeAsync(POSITION_TIMEOUT_MS - 1);
    let settled = false;
    void result.then(() => (settled = true));
    await Promise.resolve();
    expect(settled).toBe(false);

    await jest.advanceTimersByTimeAsync(1);
    expect((await result).kind).toBe("unavailable");
  });

  test("konum zamanında gelirse sayaç temizlenir", async () => {
    await expect(readCurrentPosition()).resolves.toMatchObject({ latitude: 41.1036 });
    expect(jest.getTimerCount()).toBe(0);
  });
});
