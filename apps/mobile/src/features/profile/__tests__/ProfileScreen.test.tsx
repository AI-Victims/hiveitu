import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react-native";
import { router, Stack } from "expo-router";
import { renderRouter, screen as routerScreen } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { Alert, StyleSheet, type AlertButton } from "react-native";

import type { Profile } from "../api";
import ProfileScreen from "../screens/ProfileScreen";

type Result = { data?: unknown; error?: unknown; response: { status: number } };

const mockClient = { GET: jest.fn(), PUT: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

const mockSignOut = jest.fn();
jest.mock("@/features/auth", () => ({ useSignOut: () => mockSignOut }));

function ok(data: unknown): Result {
  return { data, response: { status: 200 } };
}

function fail(status: number, code: string, message: string): Result {
  return { error: { error: { code, message, details: {} } }, response: { status } };
}

const ME = {
  id: 42,
  email: "ayse@itu.edu.tr",
  full_name: "Ayşe Yılmaz",
  roles: ["student"],
  email_verified: true,
};

function profile(overrides: Partial<Profile> = {}): Profile {
  return {
    id: 42,
    full_name: "Ayşe Yılmaz",
    hide_location_badges: false,
    badges: [
      {
        kind: "location",
        name: "Merkez Kütüphane",
        location_id: 3,
        category: "library",
        threshold: null,
        earned_at: new Date(2026, 11, 7, 9, 5).toISOString(),
        is_demo: false,
      },
      {
        kind: "activity",
        name: "Kaşif",
        location_id: null,
        category: null,
        threshold: 5,
        earned_at: new Date(2026, 11, 8, 14, 30).toISOString(),
        is_demo: true,
      },
    ],
    communities: [{ id: 1, code: "YZK", name: "Yapay Zekâ Kulübü" }],
    active_listings: [
      {
        id: 9,
        category: "sport",
        title: "Akşam halı saha",
        place: "Stadyum",
        starts_at: new Date(2026, 11, 20, 19, 0).toISOString(),
        capacity: 10,
        participant_count: 8,
      },
    ],
    ...overrides,
  } as Profile;
}

function serve(current: { profile: Profile }) {
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === "/api/v1/users/me") return ok(ME);
    if (path === "/api/v1/profiles/{user_id}") return ok(current.profile);
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.PUT.mockImplementation(async (_path: string, init: { body: { hide_location_badges: boolean } }) => {
    current.profile = { ...current.profile, hide_location_badges: init.body.hide_location_badges };
    return ok({ hide_location_badges: init.body.hide_location_badges });
  });
}

async function renderScreen() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  // Sekme odağı (`useFocusEffect`) için gezinme bağlamı gerekir. `Stack`, sekmeler gibi ekranı
  // başka sayfaya geçince de mount'lu tutar; `other` geri dönüş testleri için.
  return renderRouter(
    {
      _layout: () => <Stack screenOptions={{ headerShown: false }} />,
      index: ProfileScreen,
      other: () => null,
      "profile/badges": () => null,
    },
    { initialUrl: "/", wrapper },
  );
}

beforeEach(() => {
  jest.clearAllMocks();
  mockSignOut.mockResolvedValue(undefined);
});

test("rozetler, topluluklar ve aktif ilanlar profilde görünür (kabul kriteri)", async () => {
  serve({ profile: profile() });
  await renderScreen();

  expect(await screen.findByRole("header", { name: "Ayşe Yılmaz" })).toBeOnTheScreen();
  expect(screen.getByText("ayse@itu.edu.tr")).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/profiles/{user_id}", {
    params: { path: { user_id: 42 } },
  });

  const badges = screen.getByTestId("profile-badges");
  expect(within(badges).getByRole("header", { name: "Rozetler (2)" })).toBeOnTheScreen();
  expect(within(badges).getByText("Merkez Kütüphane")).toBeOnTheScreen();
  expect(within(badges).getByText("Konum rozeti · 07.12.2026")).toBeOnTheScreen();
  expect(within(badges).getByText("Kaşif")).toBeOnTheScreen();
  expect(within(badges).getByText("Aktivite rozeti · 08.12.2026 · Demo")).toBeOnTheScreen();

  const communities = screen.getByTestId("profile-communities");
  expect(within(communities).getByRole("header", { name: "Topluluklar (1)" })).toBeOnTheScreen();
  expect(within(communities).getByText("YZK · Yapay Zekâ Kulübü")).toBeOnTheScreen();

  const listings = screen.getByTestId("profile-listings");
  expect(within(listings).getByRole("header", { name: "Aktif ilanlar (1)" })).toBeOnTheScreen();
  expect(within(listings).getByText("Akşam halı saha")).toBeOnTheScreen();
  expect(within(listings).getByText("Spor · Stadyum · 20.12.2026 19:00")).toBeOnTheScreen();
  expect(within(listings).getByText("8/10 katılımcı")).toBeOnTheScreen();
});

test("rozetler bölümündeki 'Rozetlerim' düğmesi rozet koleksiyonunu açar (#30)", async () => {
  serve({ profile: profile() });
  await renderScreen();

  const badges = within(await screen.findByTestId("profile-badges"));
  await fireEvent.press(badges.getByRole("button", { name: "Rozetlerim ve check-in" }));

  await waitFor(() => expect(routerScreen).toHavePathname("/profile/badges"));
});

test("boş bölümlerde açıklayıcı metin görünür", async () => {
  serve({ profile: profile({ badges: [], communities: [], active_listings: [] }) });
  await renderScreen();

  expect(await screen.findByText("Henüz rozet kazanmadınız.")).toBeOnTheScreen();
  expect(screen.getByText("Henüz bir topluluğa üye değilsiniz.")).toBeOnTheScreen();
  expect(screen.getByText("Aktif ilanınız yok.")).toBeOnTheScreen();
});

test("konum rozetlerini gizle anahtarı ayarı kaydeder", async () => {
  serve({ profile: profile() });
  await renderScreen();

  const toggle = await screen.findByRole("switch", { name: "Konum rozetlerimi gizle" });
  expect(toggle).not.toBeChecked();
  // Anahtar yerine Rozetler başlığında küçük bir düğme (#373).
  expect(within(toggle).getByText("Herkese açık")).toBeOnTheScreen();

  await fireEvent.press(toggle);

  expect(mockClient.PUT).toHaveBeenCalledWith("/api/v1/profiles/me/settings", {
    body: { hide_location_badges: true },
  });
  // Router içinde ekran bir sonraki render'da güncellenir; anahtar zaten ekranda olduğu için beklenir.
  await waitFor(() =>
    expect(screen.getByRole("switch", { name: "Konum rozetlerimi gizle" })).toBeChecked(),
  );
  expect(screen.getByText("Yalnızca sen")).toBeOnTheScreen();
  // Kullanıcı kendi profilinde gizlediği rozetleri görmeye devam eder (FR-48).
  expect(screen.getByText("Merkez Kütüphane")).toBeOnTheScreen();
});

test("ayar kaydedilemezse anahtar eski haline döner ve hata gösterilir", async () => {
  serve({ profile: profile() });
  await renderScreen();
  const toggle = await screen.findByRole("switch", { name: "Konum rozetlerimi gizle" });
  mockClient.PUT.mockImplementationOnce(async () => fail(422, "VALIDATION_ERROR", "Geçersiz istek."));

  await fireEvent.press(toggle);

  expect(await screen.findByText("Geçersiz istek.")).toBeOnTheScreen();
  expect(screen.getByRole("switch", { name: "Konum rozetlerimi gizle" })).not.toBeChecked();
});

test("profil yüklenemezse hata ve tekrar dene görünür", async () => {
  const current = { profile: profile() };
  serve(current);
  mockClient.GET.mockImplementationOnce(async () =>
    fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
  );
  await renderScreen();

  expect(await screen.findByText("Beklenmeyen bir hata oluştu.")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByRole("header", { name: "Ayşe Yılmaz" })).toBeOnTheScreen();
});

test("aşağı çekince profil yeniden yüklenir", async () => {
  const current = { profile: profile({ communities: [] }) };
  serve(current);
  await renderScreen();
  await screen.findByText("Henüz bir topluluğa üye değilsiniz.");

  current.profile = profile();
  await act(async () => {
    await screen.getByTestId("profile-scroll").props.refreshControl.props.onRefresh();
  });

  expect(await screen.findByText("YZK · Yapay Zekâ Kulübü")).toBeOnTheScreen();
});

function profileCalls() {
  return mockClient.GET.mock.calls.filter(([path]) => path === "/api/v1/profiles/{user_id}");
}

test("kimlik yüklenemeyip tekrar denenince kimliksiz profil isteği gitmez (#293 inceleme 1)", async () => {
  serve({ profile: profile() });
  mockClient.GET.mockImplementationOnce(async () =>
    fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
  );
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByRole("header", { name: "Ayşe Yılmaz" })).toBeOnTheScreen();
  expect(profileCalls().length).toBeGreaterThan(0);
  for (const [, init] of profileCalls()) expect(init.params.path.user_id).toBe(42);
});

test("profil görünürken yenileme başarısız olursa mesaj çıkar, profil kalır (#293 inceleme 3)", async () => {
  serve({ profile: profile() });
  await renderScreen();
  await screen.findByText("YZK · Yapay Zekâ Kulübü");

  mockClient.GET.mockImplementation(async (path: string) =>
    path === "/api/v1/users/me" ? ok(ME) : fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
  );
  await act(async () => {
    await screen.getByTestId("profile-scroll").props.refreshControl.props.onRefresh();
  });

  expect(await screen.findByRole("alert")).toHaveTextContent(/Beklenmeyen bir hata oluştu\./);
  expect(screen.getByText("YZK · Yapay Zekâ Kulübü")).toBeOnTheScreen();
});

test("sekmeye dönünce profil yenilenir (#293 inceleme 4)", async () => {
  const current = { profile: profile({ communities: [] }) };
  serve(current);
  await renderScreen();
  await screen.findByText("Henüz bir topluluğa üye değilsiniz.");

  current.profile = profile();
  await act(async () => router.push("/other"));
  await act(async () => router.back());

  expect(await screen.findByText("YZK · Yapay Zekâ Kulübü")).toBeOnTheScreen();
});

// --- Çıkış butonu (#319) ---

function alertButtons(): AlertButton[] {
  const spy = Alert.alert as jest.Mock;
  return spy.mock.calls[spy.mock.calls.length - 1][2] as AlertButton[];
}

async function pressSignOut() {
  await fireEvent.press(await screen.findByRole("button", { name: "Çıkış yap" }));
}

describe("çıkış butonu (#319)", () => {
  beforeEach(() => {
    jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
  });

  test("onaylanırsa çıkış yapılır", async () => {
    serve({ profile: profile() });
    await renderScreen();

    await pressSignOut();

    expect(Alert.alert).toHaveBeenCalledWith(
      "Çıkış yap",
      "Çıkış yapmak istediğinize emin misiniz?",
      expect.any(Array),
    );
    expect(mockSignOut).not.toHaveBeenCalled();
    await act(async () => {
      alertButtons().find((b) => b.text === "Çıkış yap")?.onPress?.();
    });
    expect(mockSignOut).toHaveBeenCalledTimes(1);
  });

  test("vazgeçilirse çıkış yapılmaz", async () => {
    serve({ profile: profile() });
    await renderScreen();

    await pressSignOut();
    const cancel = alertButtons().find((b) => b.text === "Vazgeç");
    expect(cancel?.style).toBe("cancel");
    await act(async () => {
      cancel?.onPress?.();
    });

    expect(mockSignOut).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Çıkış yap" })).toBeEnabled();
  });

  test("çıkış sürerken buton devre dışıdır ve ikinci basış ikinci çağrı yapmaz", async () => {
    serve({ profile: profile() });
    let finish: () => void = () => undefined;
    mockSignOut.mockImplementation(() => new Promise<void>((resolve) => (finish = resolve)));
    await renderScreen();

    await pressSignOut();
    await act(async () => {
      alertButtons().find((b) => b.text === "Çıkış yap")?.onPress?.();
    });

    const button = screen.getByRole("button", { name: "Çıkış yap" });
    expect(button).toBeDisabled();
    expect(button.props.accessibilityState).toMatchObject({ disabled: true, busy: true });
    await fireEvent.press(button);
    expect(Alert.alert).toHaveBeenCalledTimes(1);
    expect(mockSignOut).toHaveBeenCalledTimes(1);

    await act(async () => finish());
    await waitFor(() => expect(screen.getByRole("button", { name: "Çıkış yap" })).toBeEnabled());
  });

  test("buton metni ortalanır (ScrollView stretch'inde sola yaslanmaz)", async () => {
    serve({ profile: profile() });
    await renderScreen();

    const button = await screen.findByRole("button", { name: "Çıkış yap" });
    expect(StyleSheet.flatten(button.props.style).alignItems).toBe("center");
  });

  test("aynı karede iki basış yalnızca bir onay penceresi açar", async () => {
    serve({ profile: profile() });
    await renderScreen();

    const button = await screen.findByRole("button", { name: "Çıkış yap" });
    // İki basış aynı karede: React yeniden çizim yapmadan `onPress` iki kez çağrılır.
    const { onClick } = button.props;
    await act(async () => {
      onClick({});
      onClick({});
    });

    expect(Alert.alert).toHaveBeenCalledTimes(1);
  });

  test("onay iki kez tetiklense de çıkış bir kez çağrılır", async () => {
    serve({ profile: profile() });
    mockSignOut.mockImplementation(() => new Promise<void>(() => undefined));
    await renderScreen();

    await pressSignOut();
    const confirm = alertButtons().find((b) => b.text === "Çıkış yap");
    await act(async () => {
      confirm?.onPress?.();
      confirm?.onPress?.();
    });

    expect(mockSignOut).toHaveBeenCalledTimes(1);
  });

  test("çıkış reddedilirse hata fırlatılmaz ve buton yeniden açılır", async () => {
    serve({ profile: profile() });
    mockSignOut.mockImplementation(() => Promise.reject(new Error("clearTokens failed")));
    await renderScreen();

    await pressSignOut();
    await act(async () => {
      alertButtons().find((b) => b.text === "Çıkış yap")?.onPress?.();
    });
    await waitFor(() => expect(screen.getByRole("button", { name: "Çıkış yap" })).toBeEnabled());
    expect(mockSignOut).toHaveBeenCalledTimes(1);
  });

  test("profil yüklenemediğinde de çıkış butonu vardır", async () => {
    serve({ profile: profile() });
    mockClient.GET.mockImplementation(async () =>
      fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
    );
    await renderScreen();

    expect(await screen.findByText("Beklenmeyen bir hata oluştu.")).toBeOnTheScreen();
    await pressSignOut();
    await act(async () => {
      alertButtons().find((b) => b.text === "Çıkış yap")?.onPress?.();
    });
    expect(mockSignOut).toHaveBeenCalledTimes(1);
  });

  test("buton Türkçedir, rolü button ve dokunma hedefi en az 44pt", async () => {
    serve({ profile: profile() });
    await renderScreen();

    const button = await screen.findByRole("button", { name: "Çıkış yap" });
    expect(button.props.accessibilityLabel).toBe("Çıkış yap");
    expect(StyleSheet.flatten(button.props.style).minHeight).toBeGreaterThanOrEqual(44);
  });
});
