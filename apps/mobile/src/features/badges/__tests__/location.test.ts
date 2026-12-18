import * as Location from "expo-location";

import { LocationError, readCurrentPosition } from "../location";

jest.mock("expo-location", () => ({
  Accuracy: { Balanced: 3 },
  hasServicesEnabledAsync: jest.fn(),
  requestForegroundPermissionsAsync: jest.fn(),
  getCurrentPositionAsync: jest.fn(),
}));

const mocked = Location as jest.Mocked<typeof Location>;

function permission(granted: boolean, canAskAgain = true) {
  return { granted, canAskAgain, status: granted ? "granted" : "denied", expires: "never" } as never;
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
