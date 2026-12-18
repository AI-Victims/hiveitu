/**
 * FR-05 / NFR-02 (#9): uygulama kapatılıp açıldığında oturum SecureStore'dan geri gelir.
 * Yeniden açılış, yeni bir token deposu ve yeni bir `SessionProvider` ile canlandırılır.
 */
import { render, screen } from "@testing-library/react-native";
import { Text } from "react-native";

import { createTokenStore } from "@/lib/secureStore";
import { SessionProvider, useSession } from "@/lib/session";

const mockItems = new Map<string, string>();
jest.mock("expo-secure-store", () => ({
  WHEN_UNLOCKED_THIS_DEVICE_ONLY: 6,
  getItemAsync: jest.fn(async (key: string) => mockItems.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => {
    mockItems.set(key, value);
  }),
  deleteItemAsync: jest.fn(async (key: string) => {
    mockItems.delete(key);
  }),
}));

jest.mock("@/lib/api", () => ({ onSessionEnded: () => () => undefined }));

function Status() {
  return <Text testID="status">{useSession().status}</Text>;
}

async function openApp() {
  const tokens = createTokenStore();
  await render(
    <SessionProvider tokens={tokens}>
      <Status />
    </SessionProvider>,
  );
  return tokens;
}

beforeEach(() => mockItems.clear());

test("girişten sonra uygulama yeniden açılınca girişli kalır", async () => {
  const first = await openApp();
  await first.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
  await screen.unmount();

  await openApp();
  expect(await screen.findByText("signedIn")).toBeOnTheScreen();
});

test("çıkıştan sonra uygulama yeniden açılınca giriş istenir", async () => {
  const first = await openApp();
  await first.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
  await first.clearTokens();
  await screen.unmount();

  await openApp();
  expect(await screen.findByText("signedOut")).toBeOnTheScreen();
});
