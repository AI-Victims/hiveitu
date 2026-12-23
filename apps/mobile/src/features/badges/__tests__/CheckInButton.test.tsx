import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";
import { AccessibilityInfo, Alert, type AlertButton, Animated, Linking } from "react-native";

import { BADGES, CHECKINS, activityBadge, checkIn, collection, fail, ok } from "../__fixtures__/badges";
import { CheckInButton } from "../components/CheckInButton";
import { LocationError, readCurrentPosition } from "../location";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

jest.mock("../location", () => {
  const actual = jest.requireActual<typeof import("../location")>("../location");
  return { ...actual, readCurrentPosition: jest.fn() };
});
const mockRead = readCurrentPosition as jest.MockedFunction<typeof readCurrentPosition>;

const POSITION = { latitude: 41.1, longitude: 29.03, accuracy_m: 15 };

let queryClient: QueryClient;
let demoMode: boolean;

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}

async function renderButton() {
  return render(<CheckInButton locationId={2} locationName="İTÜ Stadyumu" />, { wrapper });
}

function lastAlert(): { title: string; message?: string; buttons?: AlertButton[] } {
  const spy = Alert.alert as jest.Mock;
  const [title, message, buttons] = spy.mock.calls[spy.mock.calls.length - 1];
  return { title, message, buttons };
}

function button() {
  return screen.getByRole("button", { name: "İTÜ Stadyumu için check-in yap" });
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
  queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
  demoMode = false;
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === BADGES) return ok(collection({ demo_mode: demoMode }));
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.POST.mockResolvedValue(ok(checkIn(), 201));
  mockRead.mockResolvedValue(POSITION);
});

afterEach(() => {
  queryClient.clear();
  jest.restoreAllMocks();
});

test("düğme görünür, basılmadan konum okunmaz ve istek gitmez (NFR-10)", async () => {
  await renderButton();

  expect(button()).toBeOnTheScreen();
  expect(screen.getByText("Check-in yap")).toBeOnTheScreen();
  expect(mockRead).not.toHaveBeenCalled();
  expect(mockClient.POST).not.toHaveBeenCalled();
});

test("basınca konum bir kez okunur, check-in yapılır ve kazanılan rozetler kutlanır", async () => {
  mockClient.POST.mockResolvedValue(
    ok(
      checkIn({
        new_badges: [
          checkIn().new_badges[0],
          activityBadge(5, "Kampüs Gezgini", { earned_at: "2026-12-18T07:00:00Z" }),
        ],
      }),
      201,
    ),
  );
  await renderButton();

  await fireEvent.press(button());

  expect(await screen.findByText("2 yeni rozet!")).toBeOnTheScreen();
  expect(mockRead).toHaveBeenCalledTimes(1);
  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, {
    body: { location_id: 2, latitude: 41.1, longitude: 29.03, accuracy_m: 15 },
  });
  expect(screen.getByText("Check-in yapıldı")).toBeOnTheScreen();
  expect(screen.getByText("İTÜ Stadyumu")).toBeOnTheScreen();
  expect(screen.getByText("Kampüs Gezgini")).toBeOnTheScreen();
  expect(Alert.alert).not.toHaveBeenCalled();
});

test("kutlama 'Kapat' ile kapanır ve düğme yeniden kullanılabilir", async () => {
  await renderButton();
  await fireEvent.press(button());
  expect(await screen.findByText("Yeni rozet!")).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole("button", { name: "Kapat" }));

  await waitFor(() => expect(screen.queryByText("Yeni rozet!")).toBeNull());
  expect(button()).toBeEnabled();
});

test("yeni rozet kazandırmayan check-in'de kutlama yok, uyarı gösterilir", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn({ new_badges: [] }), 201));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().title).toBe("Check-in yapıldı");
  expect(lastAlert().message).toBe("İTÜ Stadyumu için check-in kaydedildi.");
  expect(screen.queryByText(/yeni rozet/i)).toBeNull();
});

test("istek sürerken ekrandan çıkılırsa kazanılan rozet uyarıyla bildirilir", async () => {
  let respond: (value: unknown) => void = () => undefined;
  mockClient.POST.mockReturnValue(
    new Promise((resolve) => {
      respond = resolve;
    }),
  );
  await renderButton();
  await fireEvent.press(button());
  await waitFor(() => expect(mockClient.POST).toHaveBeenCalled());

  await screen.unmount();
  await act(async () => respond(ok(checkIn(), 201)));

  await waitFor(() => expect(Alert.alert).toHaveBeenCalledTimes(1));
  expect(lastAlert().title).toBe("Check-in yapıldı");
  expect(lastAlert().message).toBe("Kazandığınız rozetler: İTÜ Stadyumu");
});

test("konum okunurken ekrandan çıkılırsa kazanılan rozet uyarıyla bildirilir", async () => {
  let locate: (value: typeof POSITION) => void = () => undefined;
  mockRead.mockReturnValue(
    new Promise((resolve) => {
      locate = resolve;
    }),
  );
  await renderButton();
  await fireEvent.press(button());
  await waitFor(() => expect(mockRead).toHaveBeenCalled());

  await screen.unmount();
  await act(async () => locate(POSITION));

  await waitFor(() => expect(Alert.alert).toHaveBeenCalledTimes(1));
  expect(lastAlert().message).toBe("Kazandığınız rozetler: İTÜ Stadyumu");
});

test.each([
  [true, 0],
  [false, 1],
])("hareketi azalt %s iken giriş animasyonu %i kez başlar", async (reduced, times) => {
  jest.spyOn(AccessibilityInfo, "isReduceMotionEnabled").mockResolvedValue(reduced);
  const spring = jest.spyOn(Animated, "spring");
  await renderButton();

  await fireEvent.press(button());

  expect(await screen.findByText("Yeni rozet!")).toBeOnTheScreen();
  // Ayarın yanıtı işlensin; yoksa "başlamadı" sonucu erken olur.
  await act(async () => undefined);
  expect(AccessibilityInfo.isReduceMotionEnabled).toHaveBeenCalled();
  expect(spring).toHaveBeenCalledTimes(times);
});

test("bugün aynı yerde ikinci check-in tekrar olarak bildirilir", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn({ is_repeat: true, new_badges: [] })));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().title).toBe("Bugün zaten check-in yaptınız");
  expect(lastAlert().message).toBe("İTÜ Stadyumu için bugünkü check-in'iniz kayıtlı. Yarın tekrar gelebilirsiniz.");
  expect(screen.queryByText(/yeni rozet/i)).toBeNull();
});

test("yarıçap dışındaysa sunucunun mesafe mesajı gösterilir", async () => {
  mockClient.POST.mockResolvedValue(
    fail(422, "OUTSIDE_CHECKIN_RADIUS", "Bu noktaya yaklaşık 340 m uzaktasınız. Check-in için en fazla 120 m yakında olmalısınız.", {
      distance_m: 340,
      checkin_radius_m: 120,
    }),
  );
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().title).toBe("Check-in yapılamadı");
  expect(lastAlert().message).toBe(
    "Bu noktaya yaklaşık 340 m uzaktasınız. Check-in için en fazla 120 m yakında olmalısınız.",
  );
});

test("kaldırılmış lokasyonda Türkçe mesaj gösterilir", async () => {
  mockClient.POST.mockResolvedValue(fail(404, "LOCATION_NOT_FOUND", "Location not found"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().message).toBe("Bu kampüs lokasyonu artık yok.");
});

test("demo hesabında konum okunmadan, konumsuz check-in yapılır (FR-35)", async () => {
  demoMode = true;
  mockClient.POST.mockResolvedValue(ok(checkIn({ is_demo: true }), 201));
  await renderButton();

  await fireEvent.press(button());

  expect(await screen.findByText("Check-in yapıldı (demo)")).toBeOnTheScreen();
  expect(mockRead).not.toHaveBeenCalled();
  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, { body: { location_id: 2 } });
  expect(screen.getByText("Yeni rozet!")).toBeOnTheScreen();
});

test("konum izni reddedilirse istek gitmez ve neden gerektiği söylenir", async () => {
  mockRead.mockRejectedValue(new LocationError("denied"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(mockClient.POST).not.toHaveBeenCalled();
  expect(lastAlert().title).toBe("Konum izni gerekiyor");
  expect(lastAlert().message).toBe(
    "Check-in için konum izni gerekiyor. Konumunuz yalnızca check-in anında bir kez okunur ve saklanmaz.",
  );
});

test("izin kalıcı reddedildiyse ayarları açma seçeneği sunulur", async () => {
  const openSettings = jest.spyOn(Linking, "openSettings").mockResolvedValue(undefined);
  mockRead.mockRejectedValue(new LocationError("blocked"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  const buttons = lastAlert().buttons ?? [];
  expect(buttons.map((b) => b.text)).toEqual(["Vazgeç", "Ayarları aç"]);
  buttons[1].onPress?.();
  expect(openSettings).toHaveBeenCalledTimes(1);
});

test("yaklaşık konum izninde kesin konum istenir ve ayarları açma seçeneği sunulur", async () => {
  const openSettings = jest.spyOn(Linking, "openSettings").mockResolvedValue(undefined);
  mockRead.mockRejectedValue(new LocationError("imprecise"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().title).toBe("Kesin konum gerekiyor");
  expect(lastAlert().message).toBe(
    "Check-in için kesin konum izni gerekiyor. Ayarlardan uygulamaya kesin konum izni verin.",
  );
  expect(mockClient.POST).not.toHaveBeenCalled();
  const buttons = lastAlert().buttons ?? [];
  expect(buttons.map((b) => b.text)).toEqual(["Vazgeç", "Ayarları aç"]);
  buttons[1].onPress?.();
  expect(openSettings).toHaveBeenCalledTimes(1);
});

test("demo modu önbellekte eski kalsa da check-in güncel durumu kullanır", async () => {
  queryClient.setQueryData(["badges", "collection"], collection({ demo_mode: true }));
  demoMode = false;
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(mockClient.POST).toHaveBeenCalled());
  expect(mockRead).toHaveBeenCalledTimes(1);
  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, {
    body: { location_id: 2, latitude: 41.1, longitude: 29.03, accuracy_m: 15 },
  });
});

test("konum servisleri kapalıysa açılması istenir", async () => {
  mockRead.mockRejectedValue(new LocationError("services_off"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().message).toBe("Konum servisleri kapalı. Check-in için cihazın konumunu açın.");
});

test("konum alınamazsa tekrar denemesi söylenir", async () => {
  mockRead.mockRejectedValue(new LocationError("unavailable"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(lastAlert().message).toBe("Konumunuz alınamadı. Açık bir alanda tekrar deneyin.");
});

test("rozet bilgisi alınamazsa (ağ) check-in yapılmaz, bağlantı mesajı gösterilir", async () => {
  mockClient.GET.mockRejectedValue(new TypeError("Network request failed"));
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  expect(mockClient.POST).not.toHaveBeenCalled();
  expect(lastAlert().message).toBe("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.");
});

test("aynı karedeki çift dokunuş tek check-in yapar; sürerken düğme kapalıdır", async () => {
  let release!: () => void;
  mockClient.POST.mockImplementation(
    () => new Promise((resolve) => (release = () => resolve(ok(checkIn(), 201)))),
  );
  await renderButton();

  await act(async () => {
    void fireEvent.press(button());
    void fireEvent.press(button());
  });

  await waitFor(() => expect(mockClient.POST).toHaveBeenCalledTimes(1));
  expect(screen.getByRole("button", { name: "İTÜ Stadyumu için check-in yap" })).toBeDisabled();
  expect(screen.getByLabelText("Check-in yapılıyor")).toBeOnTheScreen();

  await act(async () => release());
  await waitFor(() => expect(button()).toBeEnabled());
  expect(mockClient.POST).toHaveBeenCalledTimes(1);

  await fireEvent.press(button());
  await waitFor(() => expect(mockClient.POST).toHaveBeenCalledTimes(2));
});

test("konum okunurken de düğme kapalıdır ve ikinci basış yeni okuma başlatmaz", async () => {
  let release!: () => void;
  mockRead.mockImplementation(
    () => new Promise((resolve) => (release = () => resolve(POSITION))),
  );
  await renderButton();

  await fireEvent.press(button());

  await waitFor(() => expect(button()).toBeDisabled());
  expect(mockClient.POST).not.toHaveBeenCalled();
  await fireEvent.press(button());
  expect(mockRead).toHaveBeenCalledTimes(1);

  await act(async () => release());
  await waitFor(() => expect(mockClient.POST).toHaveBeenCalledTimes(1));
  await waitFor(() => expect(button()).toBeEnabled());
});
