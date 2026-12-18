import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, renderRouter, screen, waitFor, within } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { Alert } from "react-native";

import {
  BADGES,
  CHECKINS,
  EARNED_AT,
  activityBadge,
  checkIn,
  collection,
  fail,
  locationBadge,
  ok,
} from "../__fixtures__/badges";
import type { BadgeCollection } from "../api";
import { readCurrentPosition } from "../location";
import BadgesScreen from "../screens/BadgesScreen";
import CheckInScreen from "../screens/CheckInScreen";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

jest.mock("../location", () => {
  const actual = jest.requireActual<typeof import("../location")>("../location");
  return { ...actual, readCurrentPosition: jest.fn() };
});
const mockRead = readCurrentPosition as jest.MockedFunction<typeof readCurrentPosition>;

let queryClient: QueryClient;
let current: BadgeCollection;

function serve(badges: () => unknown = () => ok(current)) {
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === BADGES) return badges();
    throw new Error(`beklenmeyen GET ${path}`);
  });
}

async function renderScreens(initialUrl = "/profile/badges") {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderRouter(
    { "profile/badges": BadgesScreen, "profile/check-in": CheckInScreen },
    { initialUrl, wrapper },
  );
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
  queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
  current = collection();
  serve();
  mockClient.POST.mockResolvedValue(ok(checkIn(), 201));
  mockRead.mockResolvedValue({ latitude: 41.1, longitude: 29.03, accuracy_m: 10 });
});

afterEach(() => {
  queryClient.clear();
  jest.restoreAllMocks();
});

describe("Rozetlerim", () => {
  test("ziyaret sayısı, aktivite rozetlerinin ilerlemesi ve lokasyon rozetleri görünür", async () => {
    current = collection({
      visited_count: 3,
      activity_badges: [
        activityBadge(1, "İlk Adım", { earned_at: EARNED_AT }),
        activityBadge(5, "Kampüs Gezgini"),
        activityBadge(10, "Kampüs Kâşifi"),
        activityBadge(23, "Ayazağa Ustası"),
      ],
    });
    await renderScreens();

    expect(await screen.findByText("3 lokasyonda check-in yaptınız.")).toBeOnTheScreen();

    const activity = within(screen.getByTestId("badges-activity"));
    expect(activity.getByText("Aktivite rozetleri (1/4)")).toBeOnTheScreen();
    expect(activity.getByText("İlk Adım")).toBeOnTheScreen();
    expect(activity.getByText("Kazanıldı · 07.12.2026")).toBeOnTheScreen();
    expect(activity.getByText("3/5 lokasyon")).toBeOnTheScreen();
    expect(activity.getByText("3/10 lokasyon")).toBeOnTheScreen();
    expect(activity.getByText("3/23 lokasyon")).toBeOnTheScreen();

    const locations = within(screen.getByTestId("badges-locations"));
    expect(locations.getByText("Lokasyon rozetleri (1/3)")).toBeOnTheScreen();
    expect(locations.getByText("Mustafa İnan Kütüphanesi")).toBeOnTheScreen();
    expect(locations.getByText("Kütüphane · Kazanıldı · 07.12.2026")).toBeOnTheScreen();
    expect(locations.getByText("Spor · Henüz check-in yapılmadı")).toBeOnTheScreen();
    expect(locations.getByText("Yemek · Henüz check-in yapılmadı")).toBeOnTheScreen();
  });

  test("demo ile kazanılan rozet işaretlenir ve demo hesabında bant görünür", async () => {
    current = collection({
      demo_mode: true,
      location_badges: [locationBadge(1, "Mustafa İnan Kütüphanesi", { earned_at: EARNED_AT, is_demo: true })],
    });
    await renderScreens();

    expect(await screen.findByText("Kütüphane · Kazanıldı · 07.12.2026 · Demo")).toBeOnTheScreen();
    expect(
      screen.getByText("Demo modu açık: check-in, konumunuz okunmadan seçtiğiniz lokasyonda yapılır."),
    ).toBeOnTheScreen();
  });

  test("demo hesabı değilse demo bandı görünmez", async () => {
    await renderScreens();

    await screen.findByText("1 lokasyonda check-in yaptınız.");
    expect(screen.queryByText(/Demo modu açık/)).toBeNull();
  });

  test("hiç check-in yoksa yönlendiren metin görünür", async () => {
    current = collection({
      visited_count: 0,
      location_badges: [locationBadge(2, "İTÜ Stadyumu")],
      activity_badges: [activityBadge(1, "İlk Adım")],
    });
    await renderScreens();

    expect(
      await screen.findByText("Henüz check-in yapmadınız. İlk rozetiniz için bir kampüs noktasında check-in yapın."),
    ).toBeOnTheScreen();
  });

  test("yüklenemezse hata ve tekrar dene görünür; tekrar deneyince koleksiyon gelir", async () => {
    let failing = true;
    serve(() => (failing ? fail(500, "INTERNAL_ERROR", "") : ok(current)));
    await renderScreens();

    expect(await screen.findByText("Rozetler yüklenemedi.")).toBeOnTheScreen();
    failing = false;
    await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

    expect(await screen.findByText("1 lokasyonda check-in yaptınız.")).toBeOnTheScreen();
  });
});

describe("Check-in", () => {
  test("her lokasyon kendi check-in düğmesiyle listelenir ve konum notu görünür", async () => {
    await renderScreens("/profile/check-in");

    expect(await screen.findByRole("button", { name: "İTÜ Stadyumu için check-in yap" })).toBeOnTheScreen();
    expect(screen.getByRole("button", { name: "Mustafa İnan Kütüphanesi için check-in yap" })).toBeOnTheScreen();
    expect(screen.getByRole("button", { name: "Merkezi Yemekhane için check-in yap" })).toBeOnTheScreen();
    expect(
      screen.getByText("Konumunuz yalnızca check-in düğmesine bastığınızda bir kez okunur ve saklanmaz."),
    ).toBeOnTheScreen();
    expect(mockRead).not.toHaveBeenCalled();
  });

  test("rozet ana sayfasından check-in 3 adımda tamamlanır (FR-34, NFR-07)", async () => {
    await renderScreens();

    // 1. adım: Rozetlerim'de "Check-in yap".
    await fireEvent.press(await screen.findByRole("button", { name: "Check-in yap" }));
    await waitFor(() => expect(screen).toHavePathname("/profile/check-in"));

    // 2. adım: lokasyonun düğmesi. Sonuç hemen gösterilir.
    await fireEvent.press(await screen.findByRole("button", { name: "İTÜ Stadyumu için check-in yap" }));

    await waitFor(() => expect(Alert.alert).toHaveBeenCalledWith("Check-in yapıldı", expect.any(String)));
    expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, {
      body: { location_id: 2, latitude: 41.1, longitude: 29.03, accuracy_m: 10 },
    });
  });

  test("check-in'den sonra liste yenilenir ve rozet kazanıldı görünür", async () => {
    await renderScreens("/profile/check-in");
    await screen.findByRole("button", { name: "İTÜ Stadyumu için check-in yap" });

    current = collection({
      visited_count: 2,
      location_badges: [
        locationBadge(1, "Mustafa İnan Kütüphanesi", { earned_at: EARNED_AT }),
        locationBadge(2, "İTÜ Stadyumu", { category: "sports", earned_at: EARNED_AT }),
        locationBadge(3, "Merkezi Yemekhane", { category: "dining" }),
      ],
    });
    await fireEvent.press(screen.getByRole("button", { name: "İTÜ Stadyumu için check-in yap" }));

    expect(await screen.findByText("Spor · Kazanıldı · 07.12.2026")).toBeOnTheScreen();
  });

  test("demo hesabında demo bandı görünür ve check-in konumsuz yapılır", async () => {
    current = collection({ demo_mode: true });
    await renderScreens("/profile/check-in");

    expect(
      await screen.findByText("Demo modu açık: check-in, konumunuz okunmadan seçtiğiniz lokasyonda yapılır."),
    ).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole("button", { name: "İTÜ Stadyumu için check-in yap" }));

    await waitFor(() => expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, { body: { location_id: 2 } }));
    expect(mockRead).not.toHaveBeenCalled();
  });

  test("lokasyonlar yüklenemezse hata ve tekrar dene görünür", async () => {
    serve(() => fail(500, "INTERNAL_ERROR", ""));
    await renderScreens("/profile/check-in");

    expect(await screen.findByText("Rozetler yüklenemedi.")).toBeOnTheScreen();
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeOnTheScreen();
  });
});
