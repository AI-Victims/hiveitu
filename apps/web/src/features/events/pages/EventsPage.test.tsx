/* @vitest-environment jsdom */
import { createTheme } from "@mui/material/styles";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { HAPPENING_NOW_REFRESH_MS } from "../api";
import { hasSession } from "../../auth";
import {
  FOREIGN_CLUB,
  LIBRARY,
  LOCATIONS,
  MANAGED_CLUB,
  MED,
  STADIUM,
  localIso,
  makeEvent,
  toEventLocation,
} from "../testFixtures";
import type { ClubOut, EventOut, LocationOut } from "../types";
import { MAP_EDGE_PADDING_PX, SELECTED_PIN_RADIUS } from "../components/CampusMap";
import { EventsPage } from "./EventsPage";

vi.mock("../../../app/api", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
    PATCH: vi.fn(),
  },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

vi.mock("leaflet/dist/leaflet.css", () => ({}));

vi.mock("react-leaflet", () => ({
  MapContainer: ({
    children,
    boundsOptions,
    zoomSnap,
  }: {
    children?: ReactNode;
    boundsOptions?: { padding?: [number, number] };
    zoomSnap?: number;
  }) => (
    <div
      data-testid="campus-map"
      data-padding={boundsOptions?.padding?.join(",")}
      data-zoom-snap={zoomSnap}
    >
      {children}
    </div>
  ),
  TileLayer: ({ url, attribution }: { url: string; attribution?: string }) => (
    <div data-testid="tile-layer" data-url={url} data-attribution={attribution} />
  ),
  CircleMarker: ({
    children,
    eventHandlers,
    pathOptions,
  }: {
    children?: ReactNode;
    eventHandlers?: { click?: () => void };
    pathOptions?: { fillColor?: string };
  }) => (
    <button
      type="button"
      data-testid="map-pin"
      data-color={pathOptions?.fillColor}
      onClick={() => eventHandlers?.click?.()}
    >
      {children}
    </button>
  ),
  Tooltip: ({ children }: { children?: ReactNode }) => <span>{children}</span>,
}));

type Query = Record<string, unknown>;

interface ApiSetup {
  clubs?: ClubOut[];
  locations?: LocationOut[];
  events?: (query: Query) => { items: EventOut[]; next_cursor: string | null } | "error";
}

const defaultTheme = createTheme();

function setupApi({ clubs = [], locations = LOCATIONS, events }: ApiSetup = {}) {
  const impl = (path: string, init?: { params?: { query?: Query } }) => {
    const query = init?.params?.query ?? {};
    if (path === "/api/v1/clubs") {
      return Promise.resolve({ data: { items: clubs, next_cursor: null } });
    }
    if (path === "/api/v1/locations") {
      return Promise.resolve({ data: { items: locations, next_cursor: null } });
    }
    if (path === "/api/v1/events") {
      const result = events ? events(query) : { items: [], next_cursor: null };
      if (result === "error") {
        return Promise.resolve({
          error: { error: { code: "INVALID_RANGE", message: "Invalid range" } },
          response: { status: 422 },
        });
      }
      return Promise.resolve({ data: result });
    }
    return Promise.reject(new Error(`unexpected path ${path}`));
  };
  vi.mocked(api.GET).mockImplementation(impl as never);
}

/** `api.GET` aşırı yüklü olduğundan çağrı listesini düz bir demet dizisi olarak oku. */
function getCalls(): Array<[string, unknown]> {
  return vi.mocked(api.GET).mock.calls as unknown as Array<[string, unknown]>;
}

function eventCalls(): Query[] {
  return getCalls()
    .filter(([path]) => path === "/api/v1/events")
    .map(([, init]) => ((init as { params?: { query?: Query } } | undefined)?.params?.query ?? {}));
}

function renderEventsPage() {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/events"]}>
        <Routes>
          <Route path="/events" element={<EventsPage />} />
          <Route path="/events/new" element={<div>Yeni etkinlik sayfası</div>} />
          <Route path="/events/:eventId" element={<div>Detay sayfası</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const MONDAY = new Date(2026, 11, 21);
const NEXT_MONDAY = new Date(2026, 11, 28);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  // 23 Aralık 2026 Çarşamba 12:00 (yerel saat)
  vi.setSystemTime(new Date(2026, 11, 23, 12, 0));
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("EventsPage", () => {
  it("asks for login when there is no session", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderEventsPage();

    expect(screen.getByText("Oturum gerekli")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("requests the current Monday–Monday week and groups events by day", async () => {
    const monday = makeEvent({
      id: 1,
      title: "Algoritma Atölyesi",
      starts_at: localIso(2026, 11, 21, 10, 0),
      ends_at: localIso(2026, 11, 21, 12, 0),
      club: { id: 10, name: "İTÜ ACM" },
      location: toEventLocation(LIBRARY),
    });
    const wednesday = makeEvent({
      id: 2,
      title: "Robot Yarışması",
      starts_at: localIso(2026, 11, 23, 18, 30),
      ends_at: localIso(2026, 11, 23, 20, 0),
      club: { id: 11, name: "İTÜ Robotik" },
      location: toEventLocation(STADIUM),
    });
    const thursday = makeEvent({
      id: 3,
      title: "Satranç Turnuvası",
      starts_at: localIso(2026, 11, 24, 14, 0),
      ends_at: localIso(2026, 11, 24, 17, 0),
    });
    setupApi({
      events: (query) =>
        query.cursor === "c2"
          ? { items: [thursday], next_cursor: null }
          : { items: [monday, wednesday], next_cursor: "c2" },
    });

    renderEventsPage();

    expect(await screen.findByRole("heading", { name: "Pazartesi, 21 Aralık" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Çarşamba, 23 Aralık" })).toBeTruthy();
    expect(await screen.findByRole("heading", { name: "Perşembe, 24 Aralık" })).toBeTruthy();
    expect(screen.getByText("21 – 27 Aralık 2026")).toBeTruthy();

    expect(eventCalls()).toEqual([
      { limit: 100, from: MONDAY.toISOString(), to: NEXT_MONDAY.toISOString() },
      {
        limit: 100,
        from: MONDAY.toISOString(),
        to: NEXT_MONDAY.toISOString(),
        cursor: "c2",
      },
    ]);

    const robotLink = screen.getByRole("link", { name: /Robot Yarışması/ });
    expect(robotLink.getAttribute("href")).toBe("/events/2");
    expect(robotLink.textContent).toContain("18:30–20:00");
    expect(robotLink.textContent).toContain("İTÜ Robotik");
    expect(robotLink.textContent).toContain("İTÜ Stadyumu");
    expect(screen.getByRole("link", { name: /Algoritma Atölyesi/ }).textContent).toContain(
      "10:00–12:00",
    );
  });

  it("navigates between weeks and shows the empty message", async () => {
    setupApi({ events: () => ({ items: [], next_cursor: null }) });

    renderEventsPage();

    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Sonraki hafta" }));
    expect(await screen.findByText("28 Aralık 2026 – 3 Ocak 2027")).toBeTruthy();
    await waitFor(() => {
      expect(eventCalls()).toContainEqual({
        limit: 100,
        from: NEXT_MONDAY.toISOString(),
        to: new Date(2027, 0, 4).toISOString(),
      });
    });
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Önceki hafta" }));
    fireEvent.click(screen.getByRole("button", { name: "Önceki hafta" }));
    expect(await screen.findByText("14 – 20 Aralık 2026")).toBeTruthy();
    await waitFor(() => {
      expect(eventCalls()).toContainEqual({
        limit: 100,
        from: new Date(2026, 11, 14).toISOString(),
        to: MONDAY.toISOString(),
      });
    });

    fireEvent.click(screen.getByRole("button", { name: "Bu hafta" }));
    expect(await screen.findByText("21 – 27 Aralık 2026")).toBeTruthy();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
  });

  it("switches to happening-now events without a week range", async () => {
    const live = makeEvent({
      id: 7,
      title: "Canlı Konser",
      starts_at: localIso(2026, 11, 23, 11, 0),
      ends_at: localIso(2026, 11, 23, 13, 0),
    });
    setupApi({
      events: (query) =>
        query.happening_now === true
          ? { items: [live], next_cursor: null }
          : { items: [], next_cursor: null },
    });

    renderEventsPage();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();

    fireEvent.click(screen.getByLabelText("Şu an gerçekleşenler"));

    expect(await screen.findByRole("link", { name: /Canlı Konser/ })).toBeTruthy();
    expect(eventCalls()).toContainEqual({ limit: 100, happening_now: true });
    expect(screen.queryByRole("button", { name: "Sonraki hafta" })).toBeNull();
  });

  it("refreshes happening-now events every minute, but not the weekly calendar", async () => {
    vi.useFakeTimers({ toFake: ["Date", "setInterval", "clearInterval"] });
    vi.setSystemTime(new Date(2026, 11, 23, 12, 0));
    setupApi({ events: () => ({ items: [], next_cursor: null }) });
    const liveCalls = () => eventCalls().filter((query) => query.happening_now === true).length;
    const weekCalls = () => eventCalls().filter((query) => query.from !== undefined).length;

    renderEventsPage();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    await act(async () => {
      vi.advanceTimersByTime(HAPPENING_NOW_REFRESH_MS);
    });
    expect(weekCalls()).toBe(1);

    fireEvent.click(screen.getByLabelText("Şu an gerçekleşenler"));
    await waitFor(() => expect(liveCalls()).toBe(1));

    await act(async () => {
      vi.advanceTimersByTime(HAPPENING_NOW_REFRESH_MS - 1);
    });
    expect(liveCalls()).toBe(1);
    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    await waitFor(() => expect(liveCalls()).toBe(2));
  });

  it("shows today's events with the 'Bugün' pill (#367)", async () => {
    const today = makeEvent({
      id: 8,
      title: "Öğle Söyleşisi",
      starts_at: localIso(2026, 11, 23, 13, 0),
      ends_at: localIso(2026, 11, 23, 14, 0),
    });
    setupApi({
      events: (query) =>
        query.from === new Date(2026, 11, 23).toISOString()
          ? { items: [today], next_cursor: null }
          : { items: [], next_cursor: null },
    });

    renderEventsPage();
    const group = screen.getByRole("radiogroup", { name: "Etkinlik zamanı" });
    expect(within(group).getByRole("radio", { name: "Hafta" }).getAttribute("aria-checked")).toBe(
      "true",
    );

    fireEvent.click(within(group).getByRole("radio", { name: "Bugün" }));

    expect(await screen.findByRole("link", { name: /Öğle Söyleşisi/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Bugünkü etkinlikler" })).toBeTruthy();
    expect(within(group).getByRole("radio", { name: "Bugün" }).getAttribute("aria-checked")).toBe(
      "true",
    );
    expect(eventCalls()).toContainEqual({
      limit: 100,
      from: new Date(2026, 11, 23).toISOString(),
      to: new Date(2026, 11, 24).toISOString(),
    });
    // Hafta gezinmesi yalnızca "Hafta" seçiliyken görünür.
    expect(screen.queryByRole("button", { name: "Sonraki hafta" })).toBeNull();
  });

  it("shows 'Bu hafta' only when another week is selected (#367)", async () => {
    setupApi({ events: () => ({ items: [], next_cursor: null }) });
    renderEventsPage();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Bu hafta" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Sonraki hafta" }));
    expect(await screen.findByRole("button", { name: "Bu hafta" })).toBeTruthy();
  });

  it("shows the happening-now empty message", async () => {
    setupApi({ events: () => ({ items: [], next_cursor: null }) });
    renderEventsPage();

    fireEvent.click(screen.getByLabelText("Şu an gerçekleşenler"));

    expect(await screen.findByText("Şu an gerçekleşen etkinlik yok")).toBeTruthy();
  });

  it("shows the create button only for users who can manage a club", async () => {
    setupApi({ clubs: [FOREIGN_CLUB, MANAGED_CLUB] });
    renderEventsPage();

    const create = await screen.findByRole("link", { name: "Etkinlik oluştur" });
    expect(create.getAttribute("href")).toBe("/events/new");
  });

  it("hides the create button when no club is manageable", async () => {
    setupApi({ clubs: [FOREIGN_CLUB] });
    renderEventsPage();

    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    await waitFor(() => {
      expect(getCalls().some(([path]) => path === "/api/v1/clubs")).toBe(true);
    });
    expect(screen.queryByRole("link", { name: "Etkinlik oluştur" })).toBeNull();
  });

  it("offers to create an event on an empty week only to users who can manage a club (#464)", async () => {
    setupApi({ clubs: [MANAGED_CLUB] });
    renderEventsPage();

    expect(
      await screen.findByRole("heading", { level: 3, name: "Seçili haftada etkinlik yok" }),
    ).toBeTruthy();
    expect(screen.getByTestId("empty-illustration-events")).toBeTruthy();
    const add = await screen.findByRole("link", { name: "Etkinlik ekle" });
    expect(add.getAttribute("href")).toBe("/events/new");

    // Geçmiş haftaya etkinlik eklenemez.
    fireEvent.click(screen.getByRole("button", { name: "Önceki hafta" }));
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Etkinlik ekle" })).toBeNull();
    cleanup();

    setupApi({ clubs: [FOREIGN_CLUB] });
    renderEventsPage();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    await waitFor(() => expect(getCalls().some(([path]) => path === "/api/v1/clubs")).toBe(true));
    expect(screen.queryByRole("link", { name: "Etkinlik ekle" })).toBeNull();
  });

  it("announces again when moving between empty weeks that were already loaded (#464)", async () => {
    setupApi();
    renderEventsPage();
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sonraki hafta" }));
    expect(await screen.findByText("Seçili haftada etkinlik yok")).toBeTruthy();
    const status = screen.getByRole("status");

    fireEvent.click(screen.getByRole("button", { name: "Önceki hafta" }));

    // Metin aynı kaldığı için ancak alan baştan kurulursa yeniden okunur.
    expect(screen.getByText("Seçili haftada etkinlik yok")).toBeTruthy();
    expect(screen.getByRole("status")).not.toBe(status);
    expect(screen.getByRole("status").textContent).toBe("");
  });

  it("does not show the empty state while loading or on errors (#464)", async () => {
    setupApi({ events: () => "error" });
    renderEventsPage();

    expect(screen.queryByTestId("empty-illustration-events")).toBeNull();
    expect(await screen.findByRole("button", { name: "Tekrar dene" })).toBeTruthy();
    expect(screen.queryByTestId("empty-illustration-events")).toBeNull();
  });

  it("maps API error codes on the calendar", async () => {
    setupApi({ events: () => "error" });
    renderEventsPage();

    expect(await screen.findByText("Tarih aralığı geçersiz.")).toBeTruthy();
  });

  it("shows the network error when the request fails", async () => {
    setupApi();
    const base = vi.mocked(api.GET).getMockImplementation();
    vi.mocked(api.GET).mockImplementation(((path: string, init?: unknown) =>
      path === "/api/v1/events"
        ? Promise.reject(new TypeError("Failed to fetch"))
        : (base as (p: string, i?: unknown) => unknown)(path, init)) as never);

    renderEventsPage();

    expect(
      await screen.findByText(
        "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
      ),
    ).toBeTruthy();
  });

  it("fits the campus with padding and fractional zoom so edge pins stay visible", async () => {
    setupApi({ events: () => ({ items: [], next_cursor: null }) });

    renderEventsPage();
    fireEvent.click(screen.getByRole("tab", { name: "Harita" }));

    const map = await screen.findByTestId("campus-map");
    expect(map.getAttribute("data-padding")).toBe(`${MAP_EDGE_PADDING_PX},${MAP_EDGE_PADDING_PX}`);
    expect(MAP_EDGE_PADDING_PX).toBeGreaterThanOrEqual(SELECTED_PIN_RADIUS);
    expect(Number(map.getAttribute("data-zoom-snap"))).toBeLessThan(1);
  });

  it("renders a pin for every campus location and lists a pin's events", async () => {
    const libraryEvent = makeEvent({
      id: 31,
      title: "Kitap Kulübü Buluşması",
      location: toEventLocation(LIBRARY),
    });
    setupApi({
      events: (query) =>
        query.from === undefined && query.happening_now === undefined
          ? { items: [libraryEvent], next_cursor: null }
          : { items: [], next_cursor: null },
    });

    renderEventsPage();
    fireEvent.click(screen.getByRole("tab", { name: "Harita" }));

    const pins = await screen.findAllByTestId("map-pin");
    expect(pins).toHaveLength(LOCATIONS.length);
    expect(eventCalls()).toContainEqual({ limit: 100 });
    expect(
      getCalls().some(
        ([path, init]) =>
          path === "/api/v1/locations" &&
          (init as { params?: { query?: Query } } | undefined)?.params?.query?.limit === 100,
      ),
    ).toBe(true);

    const tile = screen.getByTestId("tile-layer");
    expect(tile.getAttribute("data-url")).toBe("https://tile.openstreetmap.org/{z}/{x}/{y}.png");
    expect(tile.getAttribute("data-attribution")).toContain("OpenStreetMap");

    const libraryPin = await screen.findByRole("button", { name: LIBRARY.name });
    await waitFor(() => {
      expect(libraryPin.getAttribute("data-color")).toBe(defaultTheme.palette.primary.main);
    });
    const stadiumPin = screen.getByRole("button", { name: STADIUM.name });
    expect(stadiumPin.getAttribute("data-color")).not.toBe(defaultTheme.palette.primary.main);

    fireEvent.click(libraryPin);
    const panel = screen.getByRole("region", { name: "Seçili nokta" });
    const link = await within(panel).findByRole("link", { name: /Kitap Kulübü Buluşması/ });
    expect(link.getAttribute("href")).toBe("/events/31");

    fireEvent.click(stadiumPin);
    expect(await within(panel).findByText("Bu noktada etkinlik yok.")).toBeTruthy();
  });

  it("lets keyboard users choose a location from a list", async () => {
    const medEvent = makeEvent({ id: 41, title: "Yemek Şenliği", location: toEventLocation(MED) });
    setupApi({ events: () => ({ items: [medEvent], next_cursor: null }) });

    renderEventsPage();
    fireEvent.click(screen.getByRole("tab", { name: "Harita" }));

    // MUI seçici (#367): klavyeyle açılır, seçenekler listbox'ta; sayı rozet olarak gösterilir.
    const select = await screen.findByRole("combobox", { name: "Lokasyon seçin" });
    fireEvent.keyDown(select, { key: "ArrowDown" });
    const listbox = await screen.findByRole("listbox");
    await waitFor(() => {
      expect(within(listbox).getAllByRole("option").length).toBeGreaterThanOrEqual(LOCATIONS.length);
    });
    const option = within(listbox).getByRole("option", { name: `${MED.name}, 1 etkinlik` });
    // Etkinliği olmayan lokasyonda sayı yazmaz.
    expect(within(listbox).getByRole("option", { name: STADIUM.name })).toBeTruthy();
    fireEvent.click(option);
    expect(select.textContent).toBe(MED.name);

    const panel = screen.getByRole("region", { name: "Seçili nokta" });
    expect(await within(panel).findByRole("link", { name: /Yemek Şenliği/ })).toBeTruthy();
  });

  it("uses happening-now events on the map when the switch is on", async () => {
    const live = makeEvent({ id: 51, title: "Anlık Söyleşi", location: toEventLocation(STADIUM) });
    setupApi({
      events: (query) =>
        query.happening_now === true
          ? { items: [live], next_cursor: null }
          : { items: [], next_cursor: null },
    });

    renderEventsPage();
    fireEvent.click(screen.getByRole("tab", { name: "Harita" }));
    fireEvent.click(screen.getByLabelText("Şu an gerçekleşenler"));

    fireEvent.click(await screen.findByRole("button", { name: STADIUM.name }));
    const panel = screen.getByRole("region", { name: "Seçili nokta" });
    expect(await within(panel).findByRole("link", { name: /Anlık Söyleşi/ })).toBeTruthy();
    expect(eventCalls()).toContainEqual({ limit: 100, happening_now: true });
  });
});
