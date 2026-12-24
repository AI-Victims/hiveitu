import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, renderRouter, screen, waitFor, within } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { StyleSheet } from "react-native";

import { COMPOSE_BUTTON_CLEARANCE } from "@/components/ComposeButton";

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
    opacity,
    zIndex,
    testID,
  }: {
    accessibilityLabel?: string;
    onPress?: () => void;
    pinColor?: string;
    opacity?: number;
    zIndex?: number;
    testID?: string;
  }) =>
    React.createElement(Pressable, {
      accessibilityRole: "button",
      accessibilityLabel,
      onPress,
      testID,
      accessibilityHint: pinColor,
      style: { opacity: opacity ?? 1, zIndex: zIndex ?? 0 },
    });
  return { __esModule: true, default: MapView, Marker };
});

// Check-in düğmesi rozet feature'ının; kendi testleri orada. Burada yalnızca hangi lokasyon için
// çizildiği görülsün diye basit bir düğmeyle değiştirilir.
jest.mock("@/features/badges", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const { Pressable } = jest.requireActual<typeof import("react-native")>("react-native");
  return {
    CheckInButton: ({ locationId, locationName }: { locationId: number; locationName: string }) =>
      React.createElement(Pressable, {
        accessibilityRole: "button",
        accessibilityLabel: `${locationName} için check-in yap`,
        testID: `checkin-${locationId}`,
      }),
  };
});

type Query = { cursor?: string; happening_now?: boolean; from?: string; to?: string };
type EventsPage = { items: CampusEvent[]; next_cursor: string | null };
type EventsResult = { data?: EventsPage; error?: unknown; response: { status: number } };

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
  // Test saati 18 Aralık 09:30: Kod Gecesi şu an sürüyor.
  event(10, LIBRARY, {
    title: "Kod Gecesi",
    description: "Arduino ile sabaha kadar kodlama.",
    starts_at: at(18, 9),
    ends_at: at(18, 12),
  }),
  event(11, LIBRARY, { title: "Kitap Kulübü", starts_at: at(20, 14), ends_at: at(20, 15) }),
];
const NOW_EVENTS = [UPCOMING[0]];

function ok(page: EventsPage): EventsResult {
  return { data: page, response: { status: 200 } };
}

const SERVER_ERROR: EventsResult = {
  error: { error: { code: "INTERNAL", message: "Etkinlikler alınamadı.", details: {} } },
  response: { status: 500 },
};

function serve({
  events = UPCOMING,
  nowEvents = NOW_EVENTS,
  eventsFail = false,
  eventsHandler,
}: {
  events?: CampusEvent[];
  nowEvents?: CampusEvent[];
  eventsFail?: boolean;
  /** Sayfalama ve gecikme senaryoları için `/events` yanıtını tamamen belirler. */
  eventsHandler?: (query: Query) => Promise<EventsResult> | EventsResult;
} = {}) {
  mockClient.GET.mockImplementation(async (path: string, init: { params: { query: Query } }) => {
    if (path === "/api/v1/locations") {
      return { data: { items: [LIBRARY, STADIUM], next_cursor: null }, response: { status: 200 } };
    }
    if (path === "/api/v1/events") {
      if (eventsHandler) return eventsHandler(init.params.query);
      if (eventsFail) return SERVER_ERROR;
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

test("haritada 'Hafta' yaklaşanların hepsidir: panel etkinliğin gününü yazar ve okur (#465)", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik"));

  const panel = within(screen.getByTestId("location-panel"));
  expect(panel.getByText("Bugün · 09:00–12:00")).toBeOnTheScreen();
  expect(panel.getByText("20 Aralık Pazar · 14:00–15:00")).toBeOnTheScreen();
  expect(
    panel.getByLabelText("Kitap Kulübü. 20 Aralık Pazar · 14:00–15:00. Robotik Kulübü"),
  ).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole("radio", { name: "Şu an gerçekleşenler" }));
  expect(await panel.findByText("09:00–12:00")).toBeOnTheScreen();
});

test("lokasyon panelinde haritadaki '+' düğmesi için boşluk ayrılmaz; liste kesilmesin (#392)", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik"));
  await screen.findByText("Kod Gecesi");
  // Liste panelin alt kenarına kadar iner.
  expect(panelPaddingBottom()).toBe(0);

  await fireEvent.press(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok"));
  await screen.findByText("Bu lokasyonda yaklaşan etkinlik yok.");
  // Boş durum metninin altında küçük bir pay kalır ama düğme boşluğu değil.
  expect(panelPaddingBottom()).toBeGreaterThan(0);
  expect(panelPaddingBottom()).toBeLessThan(COMPOSE_BUTTON_CLEARANCE / 2);
});

test("seçili lokasyonun kartında o lokasyon için check-in düğmesi görünür (FR-34)", async () => {
  serve();
  await renderScreen();

  await screen.findByLabelText("İTÜ Stadyumu, etkinlik yok");
  expect(screen.queryByRole("button", { name: /için check-in yap$/ })).toBeNull();

  await fireEvent.press(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok"));

  expect(await screen.findByRole("button", { name: "İTÜ Stadyumu için check-in yap" })).toBeOnTheScreen();
  expect(screen.getByTestId("checkin-2")).toBeOnTheScreen();
});

test("takvim etkinlikleri güne göre gruplar", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await screen.findByRole("header", { name: "Bugün" })).toBeOnTheScreen();
  expect(screen.getByRole("header", { name: "20 Aralık Pazar" })).toBeOnTheScreen();
  expect(screen.getByText("Kod Gecesi")).toBeOnTheScreen();
  expect(screen.getByText("Kitap Kulübü")).toBeOnTheScreen();
  expect(screen.queryByTestId("campus-map")).toBeNull();
});

test("'Şu an' seçicisi yalnızca sürenleri gösterir ve happening_now ile sorar", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");

  await fireEvent.press(screen.getByRole("radio", { name: "Şu an gerçekleşenler" }));

  await waitFor(() => expect(screen.queryByText("Kitap Kulübü")).toBeNull());
  expect(screen.getByText("Kod Gecesi")).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/events", {
    params: { query: { limit: 100, happening_now: true } },
  });
  expect(screen.getByRole("radio", { name: "Şu an gerçekleşenler" })).toBeChecked();
});

test("filtre açıkken haritadaki sayılar da yalnızca süren etkinliklere göre", async () => {
  serve();
  await renderScreen();
  await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik");

  await fireEvent.press(screen.getByRole("radio", { name: "Şu an gerçekleşenler" }));

  expect(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 1 etkinlik")).toBeOnTheScreen();
});

test("süren etkinlik yoksa takvimde bunu söyler", async () => {
  serve({ nowEvents: [] });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await fireEvent.press(screen.getByRole("radio", { name: "Şu an gerçekleşenler" }));

  expect(await screen.findByRole("header", { name: "Şu an gerçekleşen etkinlik yok" })).toBeOnTheScreen();
});

test("seçili haftada etkinlik yoksa takvimde bunu söyler", async () => {
  serve({ events: [] });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await screen.findByRole("header", { name: "Seçili haftada etkinlik yok" })).toBeOnTheScreen();
});

test("takvim haftayı from/to ile ister; oklarla haftalar arasında gezilir (#371)", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await screen.findByRole("header", { name: "14 – 20 Aralık 2026" })).toBeOnTheScreen();
  expect(eventsCalls()).toContainEqual({
    limit: 100,
    from: new Date(2026, 11, 14).toISOString(),
    to: new Date(2026, 11, 21).toISOString(),
  });
  expect(screen.queryByRole("button", { name: "Bu hafta" })).toBeNull();

  await fireEvent.press(screen.getByRole("button", { name: "Önceki hafta" }));

  expect(await screen.findByRole("header", { name: "7 – 13 Aralık 2026" })).toBeOnTheScreen();
  expect(eventsCalls()).toContainEqual({
    limit: 100,
    from: new Date(2026, 11, 7).toISOString(),
    to: new Date(2026, 11, 14).toISOString(),
  });
  await fireEvent.press(screen.getByRole("button", { name: "Bu hafta" }));
  expect(await screen.findByRole("header", { name: "14 – 20 Aralık 2026" })).toBeOnTheScreen();
});

test("'Bugün' seçicisi günün aralığını ister; hafta gezinmesi gizlenir (#371)", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");

  await fireEvent.press(screen.getByRole("radio", { name: "Bugün" }));

  expect(screen.getByRole("radio", { name: "Bugün" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Hafta" })).not.toBeChecked();
  await waitFor(() =>
    expect(eventsCalls()).toContainEqual({
      limit: 100,
      from: new Date(2026, 11, 18).toISOString(),
      to: new Date(2026, 11, 19).toISOString(),
    }),
  );
  expect(screen.queryByRole("button", { name: "Önceki hafta" })).toBeNull();
});

test("haritada 'Lokasyon seçin' listesi sayı rozetiyle açılır; seçim panelde gösterilir (#371)", async () => {
  serve();
  await renderScreen();
  await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik");
  // Haritada "Hafta" yaklaşan etkinlikleri ister (web ile aynı).
  expect(eventsCalls()).toContainEqual({ limit: 100 });

  await fireEvent.press(screen.getByRole("button", { name: "Lokasyon seçin" }));

  const list = await screen.findByTestId("location-picker");
  // Sayı rozeti görsel; ekran okuyucu satırın adında sayıyı duyar.
  expect(within(list).getByText("2", { includeHiddenElements: true })).toBeTruthy();
  expect(within(list).getByRole("button", { name: "Mustafa İnan Kütüphanesi, 2 etkinlik" })).toBeOnTheScreen();
  await fireEvent.press(within(list).getByRole("button", { name: "İTÜ Stadyumu" }));

  await waitFor(() => expect(screen.queryByTestId("location-picker")).toBeNull());
  expect(screen.getByRole("header", { name: "İTÜ Stadyumu" })).toBeOnTheScreen();
  expect(screen.getByText("Bu lokasyonda yaklaşan etkinlik yok.")).toBeOnTheScreen();
});

test("etkinlikler alınamazsa hata ve 'Tekrar dene' gösterilir", async () => {
  serve({ eventsFail: true });
  await renderScreen();

  expect(await screen.findByText("Etkinlikler alınamadı.")).toBeOnTheScreen();

  serve();
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik")).toBeOnTheScreen();
});

function panelPaddingBottom(): number {
  const style = StyleSheet.flatten(screen.getByTestId("location-panel").props.style);
  return Number(style.paddingBottom ?? 0);
}

function eventsCalls(): Query[] {
  return mockClient.GET.mock.calls
    .filter(([path]) => path === "/api/v1/events")
    .map(([, init]) => (init as { params: { query: Query } }).params.query);
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

test("Android pinin yalnızca tonunu çizer: etkinliksiz pin soluk, seçili pin en üstte", async () => {
  serve();
  await renderScreen();

  const library = await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik");
  expect(library).toHaveStyle({ opacity: 1, zIndex: 1 });
  expect(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok")).toHaveStyle({ opacity: 0.45, zIndex: 0 });

  await fireEvent.press(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok"));

  expect(screen.getByLabelText("İTÜ Stadyumu, etkinlik yok")).toHaveStyle({ opacity: 1, zIndex: 2 });
});

test("etkinlik açıklaması lokasyon panelinde ve takvimde görünür", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByLabelText("Mustafa İnan Kütüphanesi, 2 etkinlik"));
  expect(await screen.findByText("Arduino ile sabaha kadar kodlama.")).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole("tab", { name: "Takvim" }));
  expect(await screen.findByText("Arduino ile sabaha kadar kodlama.")).toBeOnTheScreen();
  expect(
    screen.getByLabelText(
      "Kod Gecesi. 09:00–12:00. Mustafa İnan Kütüphanesi · Robotik Kulübü. Arduino ile sabaha kadar kodlama.. Şu an sürüyor",
      { exact: false },
    ),
  ).toBeOnTheScreen();
});

test("süren etkinlik takvimde 'Şu an' etiketiyle işaretlenir", async () => {
  serve();
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));

  expect(await within(screen.getByTestId("events-calendar")).findByText("Şu an")).toBeOnTheScreen();
  expect(screen.getByLabelText(/^Kod Gecesi\..*Şu an sürüyor$/)).toBeOnTheScreen();
  expect(screen.getByLabelText(/^Kitap Kulübü\./)).not.toHaveAccessibleName(/Şu an sürüyor/);
});

test("sonraki sayfa yüklenemezse listenin altından aynı cursor ile tekrar denenir", async () => {
  const second = deferred<EventsResult>();
  let secondAttempts = 0;
  serve({
    eventsHandler: (query) => {
      if (query.cursor !== "c-2") {
        const weekOnly = query.from
          ? [event(14, STADIUM, { title: "Hafta Buluşması", starts_at: at(19, 9), ends_at: at(19, 10) })]
          : [];
        return ok({ items: [...UPCOMING, ...weekOnly], next_cursor: "c-2" });
      }
      secondAttempts += 1;
      return secondAttempts === 1
        ? second.promise
        : ok({ items: [event(12, STADIUM, { title: "Bahar Şenliği", starts_at: at(20, 18), ends_at: at(20, 22) })], next_cursor: null });
    },
  });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");
  // Takvim haftanın listesini ayrı ister (#371); o liste gelince listenin sonu ikinci sayfayı ister.
  expect(await screen.findByText("Hafta Buluşması")).toBeOnTheScreen();

  await act(async () => {
    screen.getByTestId("events-calendar").props.onEndReached();
  });
  expect(await screen.findByLabelText("Daha fazla etkinlik yükleniyor")).toBeOnTheScreen();

  await act(async () => {
    second.resolve(SERVER_ERROR);
  });
  const retry = await screen.findByRole("button", { name: "Daha fazla etkinliği yeniden yükle" });

  await fireEvent.press(retry);

  expect(await screen.findByText("Bahar Şenliği")).toBeOnTheScreen();
  expect(eventsCalls().filter((query) => query.cursor === "c-2")).toHaveLength(2);
});

test("takvimde aşağı çekince etkinlikler yeniden yüklenir", async () => {
  const items = [...UPCOMING];
  serve({ eventsHandler: () => ok({ items: [...items], next_cursor: null }) });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");

  items.push(event(13, STADIUM, { title: "Satranç Turnuvası", starts_at: at(19, 13), ends_at: at(19, 17) }));
  await act(async () => {
    await screen.getByTestId("events-calendar").props.onRefresh();
  });

  expect(await screen.findByText("Satranç Turnuvası")).toBeOnTheScreen();
});

test("filtre değişip yeni liste gelmeden listenin sonu önceki filtrenin cursor'ını istemez", async () => {
  const nowPage = deferred<EventsResult>();
  serve({
    eventsHandler: (query) =>
      query.happening_now ? nowPage.promise : ok({ items: UPCOMING, next_cursor: "c-2" }),
  });
  await renderScreen();
  await fireEvent.press(await screen.findByRole("tab", { name: "Takvim" }));
  await screen.findByText("Kitap Kulübü");

  await fireEvent.press(screen.getByRole("radio", { name: "Şu an gerçekleşenler" }));
  await act(async () => {
    screen.getByTestId("events-calendar").props.onEndReached();
  });
  await act(async () => {
    nowPage.resolve(ok({ items: NOW_EVENTS, next_cursor: null }));
  });

  await waitFor(() => expect(screen.queryByText("Kitap Kulübü")).toBeNull());
  expect(eventsCalls().some((query) => query.cursor === "c-2")).toBe(false);
  // Yeni filtre için tek istek: önceki listenin "sonraki sayfa"sı yeni listeyi baştan istetmez.
  expect(eventsCalls().filter((query) => query.happening_now)).toHaveLength(1);
});
