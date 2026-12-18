import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import type { ReactNode } from "react";

import type { CampusEvent, CampusLocation } from "../api";
import ExploreScreen from "../screens/ExploreScreen";

const mockClient = { GET: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

// Testte gerçek harita yok: MapView bir kap, her Marker dokunulabilir bir düğme olur.
jest.mock("react-native-maps", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const { Pressable, View } = jest.requireActual<typeof import("react-native")>("react-native");
  const MapView = ({ children, accessibilityLabel }: { children?: ReactNode; accessibilityLabel?: string }) =>
    React.createElement(View, { testID: "campus-map", accessibilityLabel }, children);
  const Marker = ({
    accessibilityLabel,
    onPress,
    pinColor,
    testID,
  }: {
    accessibilityLabel?: string;
    onPress?: () => void;
    pinColor?: string;
    testID?: string;
  }) =>
    React.createElement(Pressable, {
      accessibilityRole: "button",
      accessibilityLabel,
      onPress,
      testID,
      accessibilityHint: pinColor,
    });
  return { __esModule: true, default: MapView, Marker };
});

type Query = { cursor?: string; happening_now?: boolean };

function at(day: number, hour: number): string {
  return new Date(2026, 11, day, hour, 0).toISOString();
}

const LIBRARY: CampusLocation = {
  id: 1,
  code: "mustafa-inan-kutuphanesi",
  name: "Mustafa İnan Kütüphanesi",
  category: "library",
  latitude: 41.103665,
  longitude: 29.021151,
  checkin_radius_m: 60,
};
const STADIUM: CampusLocation = {
  id: 2,
  code: "stadyum",
  name: "İTÜ Stadyumu",
  category: "sports",
  latitude: 41.1,
  longitude: 29.03,
  checkin_radius_m: 120,
};

function event(id: number, location: CampusLocation, overrides: Partial<CampusEvent> = {}): CampusEvent {
  return {
    id,
    title: `Etkinlik ${id}`,
    description: "",
    starts_at: at(18, 10),
    ends_at: at(18, 12),
    status: "active",
    club: { id: 3, name: "Robotik Kulübü" },
    location: {
      id: location.id,
      name: location.name,
      latitude: location.latitude,
      longitude: location.longitude,
    },
    can_manage: false,
    created_at: at(1, 9),
    updated_at: at(1, 9),
    ...overrides,
  };
}

const UPCOMING = [
  event(10, LIBRARY, { title: "Kod Gecesi", starts_at: at(18, 10), ends_at: at(18, 12) }),
  event(11, LIBRARY, { title: "Kitap Kulübü", starts_at: at(20, 14), ends_at: at(20, 15) }),
];
const NOW_EVENTS = [UPCOMING[0]];

function serve({
  events = UPCOMING,
  nowEvents = NOW_EVENTS,
  eventsFail = false,
}: { events?: CampusEvent[]; nowEvents?: CampusEvent[]; eventsFail?: boolean } = {}) {
  mockClient.GET.mockImplementation(async (path: string, init: { params: { query: Query } }) => {
    if (path === "/api/v1/locations") {
      return { data: { items: [LIBRARY, STADIUM], next_cursor: null }, response: { status: 200 } };
    }
    if (path === "/api/v1/events") {
      if (eventsFail) {
        return {
          error: { error: { code: "INTERNAL", message: "Etkinlikler alınamadı.", details: {} } },
          response: { status: 500 },
        };
      }
      const items = init.params.query.happening_now ? nowEvents : events;
      return { data: { items, next_cursor: null }, response: { status: 200 } };
    }
    throw new Error(`beklenmeyen GET ${path}`);
  });
}

let queryClient: QueryClient;

async function renderScreen() {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderRouter({ index: ExploreScreen }, { initialUrl: "/", wrapper });
}

beforeEach(() => {
  jest.clearAllMocks();
  // Takvim başlıkları "bugün"e göre; saat gerçek zamanla ilerler, yalnızca başlangıcı sabit.
  jest.useFakeTimers({ now: new Date(2026, 11, 18, 9, 30), advanceTimers: true });
});

afterEach(() => {
  queryClient.clear();
  jest.useRealTimers();
});

test("harita her lokasyon için bir pin çizer; etkinliği olanı sayısıyla belirtir", async () => {
  serve();
  await renderScreen();

  expect(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik")).toBeOnTheScreen();
  expect(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok")).toBeOnTheScreen();
  // Etkinliği olan pin vurgulu renkte (mock'ta ipucu olarak taşınır).
  expect(screen.getByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik").props.accessibilityHint).not.toBe(
    screen.getByLabelText("İTÜ Stadyumu, etkinlik yok").props.accessibilityHint,
  );
});

test("pine dokununca o lokasyonun etkinlikleri altta listelenir", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik"));

  expect(await screen.findByText("Kod Gecesi")).toBeOnTheScreen();
  expect(screen.getByText("Kitap Kulübü")).toBeOnTheScreen();

  await fireEvent.press(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok"));

  expect(await screen.findByText("Bu lokasyonda yaklaşan etkinlik yok.")).toBeOnTheScreen();
  expect(screen.queryByText("Kod Gecesi")).toBeNull();
});

test("takvim etkinlikleri güne göre gruplar", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await screen.findByText("Bugün")).toBeOnTheScreen();
  expect(screen.getByText("20 Aralık Pazar")).toBeOnTheScreen();
  expect(screen.getByText("Kod Gecesi")).toBeOnTheScreen();
  expect(screen.getByText("Kitap Kulübü")).toBeOnTheScreen();
  expect(screen.queryByTestId("campus-map")).toBeNull();
});

test("'Şu an gerçekleşenler' filtresi yalnızca sürenleri gösterir ve happening_now ile sorar", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");

  await fireEvent.press(screen.getByRole("switch", { name: "Şu an gerçekleşenler" }));

  await waitFor(() => expect(screen.queryByText("Kitap Kulübü")).toBeNull());
  expect(screen.getByText("Kod Gecesi")).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/events", {
    params: { query: { limit: 100, happening_now: true } },
  });
  expect(screen.getByRole("switch", { name: "Şu an gerçekleşenler" })).toBeChecked();
});

test("filtre açıkken haritadaki sayılar da yalnızca süren etkinliklere göre", async () => {
  serve();
  await renderScreen();
  await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik");

  await fireEvent.press(screen.getByRole("switch", { name: "Şu an gerçekleşenler" }));

  expect(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 1 etkinlik")).toBeOnTheScreen();
});

test("süren etkinlik yoksa takvimde bunu söyler", async () => {
  serve({ nowEvents: [] });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await fireEvent.press(screen.getByRole("switch", { name: "Şu an gerçekleşenler" }));

  expect(await screen.findByText("Şu an süren etkinlik yok.")).toBeOnTheScreen();
});

test("yaklaşan etkinlik yoksa takvimde bunu söyler", async () => {
  serve({ events: [] });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await screen.findByText("Yaklaşan etkinlik yok.")).toBeOnTheScreen();
});

test("etkinlikler alınamazsa hata ve 'Tekrar dene' gösterilir", async () => {
  serve({ eventsFail: true });
  await renderScreen();

  expect(await screen.findByText("Etkinlikler alınamadı.")).toBeOnTheScreen();

  serve();
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik")).toBeOnTheScreen();
});
