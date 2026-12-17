import type { UnauthorizedReason } from "@hiveitu/shared";
import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { Pressable, Text } from "react-native";

import type { TokenStore } from "../secureStore";
import { SessionProvider, useSession, type SessionProviderProps } from "../session";

function fakeTokens(initial: { accessToken: string | null; refreshToken: string | null }) {
  let state = { ...initial };
  const store: TokenStore & { read: () => typeof state } = {
    getAccessToken: jest.fn(async () => state.accessToken),
    getRefreshToken: jest.fn(async () => state.refreshToken),
    setTokens: jest.fn(async (pair) => {
      state = { ...pair };
    }),
    clearTokens: jest.fn(async () => {
      state = { accessToken: null, refreshToken: null };
    }),
    read: () => state,
  };
  return store;
}

/** `onSessionEnded` yerine geçen, testten tetiklenebilen abonelik. */
function fakeSubscription() {
  const listeners = new Set<(reason: UnauthorizedReason) => void>();
  return {
    subscribe: jest.fn((listener: (reason: UnauthorizedReason) => void) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    }),
    end: (reason: UnauthorizedReason) => {
      for (const listener of [...listeners]) listener(reason);
    },
    count: () => listeners.size,
  };
}

const EXPIRED: UnauthorizedReason = { status: 401, code: "SESSION_EXPIRED" };

function Probe() {
  const { status, lastEndedReason, signIn, signOut } = useSession();
  return (
    <>
      <Text testID="status">{status}</Text>
      <Text testID="reason">{lastEndedReason?.code ?? "yok"}</Text>
      <Pressable onPress={() => signIn({ accessToken: "a-2", refreshToken: "r-2" })}>
        <Text>giriş</Text>
      </Pressable>
      <Pressable onPress={() => signOut().catch(() => undefined)}>
        <Text>çıkış</Text>
      </Pressable>
    </>
  );
}

async function renderSession(props: Omit<SessionProviderProps, "children">) {
  const result = await render(
    <SessionProvider {...props}>
      <Probe />
    </SessionProvider>,
  );
  return result;
}

test("saklı refresh token yoksa oturumsuz başlar", async () => {
  const sub = fakeSubscription();
  await renderSession({
    tokens: fakeTokens({ accessToken: null, refreshToken: null }),
    subscribe: sub.subscribe,
  });
  expect(await screen.findByText("signedOut")).toBeOnTheScreen();
});

test("açılışta SecureStore'da refresh token varsa girişli başlar", async () => {
  const sub = fakeSubscription();
  await renderSession({
    tokens: fakeTokens({ accessToken: "a-1", refreshToken: "r-1" }),
    subscribe: sub.subscribe,
  });
  expect(await screen.findByText("signedIn")).toBeOnTheScreen();
});

test("yalnızca access token varsa (yenilenemez) oturumsuz başlar", async () => {
  const sub = fakeSubscription();
  await renderSession({
    tokens: fakeTokens({ accessToken: "a-1", refreshToken: null }),
    subscribe: sub.subscribe,
  });
  expect(await screen.findByText("signedOut")).toBeOnTheScreen();
});

test("token okunamazsa yükleniyor durumunda kalmaz, oturumsuz olur", async () => {
  const sub = fakeSubscription();
  const tokens = fakeTokens({ accessToken: null, refreshToken: null });
  (tokens.getRefreshToken as jest.Mock).mockRejectedValueOnce(new Error("keychain"));
  await renderSession({ tokens, subscribe: sub.subscribe });
  expect(await screen.findByText("signedOut")).toBeOnTheScreen();
});

test("sunucu oturumu kapatınca oturumsuz duruma geçer ve onSignedOut çağrılır", async () => {
  const sub = fakeSubscription();
  const onSignedOut = jest.fn();
  await renderSession({
    tokens: fakeTokens({ accessToken: "a-1", refreshToken: "r-1" }),
    subscribe: sub.subscribe,
    onSignedOut,
  });
  await screen.findByText("signedIn");

  await act(async () => {
    sub.end(EXPIRED);
  });

  expect(screen.getByText("signedOut")).toBeOnTheScreen();
  expect(onSignedOut).toHaveBeenCalledTimes(1);
});

test("signIn token'ları saklar ve girişli duruma geçer", async () => {
  const sub = fakeSubscription();
  const tokens = fakeTokens({ accessToken: null, refreshToken: null });
  await renderSession({ tokens, subscribe: sub.subscribe });
  await screen.findByText("signedOut");

  await fireEvent.press(screen.getByText("giriş"));

  expect(await screen.findByText("signedIn")).toBeOnTheScreen();
  expect(tokens.read()).toEqual({ accessToken: "a-2", refreshToken: "r-2" });
});

test("signOut token'ları siler, oturumsuz duruma geçer ve onSignedOut çağrılır", async () => {
  const sub = fakeSubscription();
  const onSignedOut = jest.fn();
  const tokens = fakeTokens({ accessToken: "a-1", refreshToken: "r-1" });
  await renderSession({ tokens, subscribe: sub.subscribe, onSignedOut });
  await screen.findByText("signedIn");

  await fireEvent.press(screen.getByText("çıkış"));

  expect(await screen.findByText("signedOut")).toBeOnTheScreen();
  expect(tokens.read()).toEqual({ accessToken: null, refreshToken: null });
  expect(onSignedOut).toHaveBeenCalledTimes(1);
});

test("açılış okuması sürerken oturum kapanırsa eski okuma girişli yapmaz", async () => {
  const sub = fakeSubscription();
  const tokens = fakeTokens({ accessToken: "a-1", refreshToken: "r-1" });
  let release: () => void = () => {};
  (tokens.getRefreshToken as jest.Mock).mockImplementationOnce(
    () =>
      new Promise<string>((resolve) => {
        release = () => resolve("r-1");
      }),
  );
  await renderSession({ tokens, subscribe: sub.subscribe });
  expect(screen.getByText("loading")).toBeOnTheScreen();

  await act(async () => {
    sub.end(EXPIRED);
  });
  await act(async () => {
    release();
  });

  expect(screen.getByText("signedOut")).toBeOnTheScreen();
});

test("kaldırılınca oturum kapanma aboneliğini bırakır", async () => {
  const sub = fakeSubscription();
  const { unmount } = await renderSession({
    tokens: fakeTokens({ accessToken: null, refreshToken: null }),
    subscribe: sub.subscribe,
  });
  await screen.findByText("signedOut");
  expect(sub.count()).toBe(1);

  await act(async () => {
    unmount();
  });

  expect(sub.count()).toBe(0);
});

test("useSession provider dışında kullanılırsa açık bir hata verir", async () => {
  jest.spyOn(console, "error").mockImplementation(() => {});
  await expect(render(<Probe />)).rejects.toThrow(/SessionProvider/);
});

test("açılışta yalnızca refresh token varsa oturum kapalı sayılır ve depo temizlenir", async () => {
  const tokens = fakeTokens({ accessToken: null, refreshToken: "r-1" });
  await renderSession({ tokens, subscribe: fakeSubscription().subscribe });

  expect(screen.getByTestId("status")).toHaveTextContent("signedOut");
  expect(tokens.clearTokens).toHaveBeenCalled();
  expect(tokens.read()).toEqual({ accessToken: null, refreshToken: null });
});

test("sunucunun oturum kapatma nedeni saklanır ve yeni girişte sıfırlanır", async () => {
  const subscription = fakeSubscription();
  await renderSession({
    tokens: fakeTokens({ accessToken: "a-1", refreshToken: "r-1" }),
    subscribe: subscription.subscribe,
  });

  await act(async () => subscription.end(EXPIRED));
  expect(screen.getByTestId("reason")).toHaveTextContent("SESSION_EXPIRED");

  await fireEvent.press(screen.getByText("giriş"));
  expect(screen.getByTestId("reason")).toHaveTextContent("yok");
});

test("clearTokens hata verse de signOut oturumu kapatır", async () => {
  const tokens = fakeTokens({ accessToken: "a-1", refreshToken: "r-1" });
  (tokens.clearTokens as jest.Mock).mockRejectedValueOnce(new Error("keychain"));
  await renderSession({ tokens, subscribe: fakeSubscription().subscribe });

  await fireEvent.press(screen.getByText("çıkış"));

  expect(screen.getByTestId("status")).toHaveTextContent("signedOut");
});
