import { render, waitFor } from "@testing-library/react-native";

import type { ThemePreferenceStore } from "@/lib/themePreference";
import { ThemeProvider } from "@/theme";

import type { CampusEvent, CampusLocation } from "../api";
import { CampusMap } from "../components/CampusMap";

// Haritaya ve her Marker'a verilen özellikler kaydedilir; gerçek harita testte yok.
const mockMarkerProps: Record<string, unknown>[] = [];
const mockMapProps: Record<string, unknown>[] = [];
jest.mock("react-native-maps", () => {
  const { View } = jest.requireActual<typeof import("react-native")>("react-native");
  const MapView = (props: Record<string, unknown>) => {
    mockMapProps.push(props);
    return props.children as never;
  };
  const Marker = (props: Record<string, unknown>) => {
    mockMarkerProps.push(props);
    return <View testID={props.testID as string} />;
  };
  return { __esModule: true, default: MapView, Marker };
});

const LOCATION: CampusLocation = {
  id: 1,
  code: "merkezi-derslik-a",
  name: "Merkezî Derslik A",
  category: "academic",
  latitude: 41.105,
  longitude: 29.024,
  checkin_radius_m: 60,
};

test("iğnelerde yerel bilgi balonu yok: arkadaki iğnelere dokunmayı engellemesin (#366)", async () => {
  const events = new Map<number, CampusEvent[]>([[LOCATION.id, [{} as CampusEvent]]]);
  await render(
    <CampusMap
      locations={[LOCATION]}
      eventsByLocation={events}
      selectedId={LOCATION.id}
      onSelect={() => undefined}
    />,
  );
  expect(mockMarkerProps.length).toBeGreaterThan(0);
  for (const props of mockMarkerProps) {
    expect(props.title).toBeUndefined();
    expect(props.description).toBeUndefined();
    // Bilgi ekran okuyucuya yine verilir.
    expect(props.accessibilityLabel).toEqual(expect.stringContaining("Merkezî Derslik A"));
  }
});

test.each(["dark", "light"] as const)(
  "harita telefonun değil uygulamanın görünüm seçimine uyar: %s (#392)",
  async (mode) => {
    mockMapProps.length = 0;
    const store: ThemePreferenceStore = {
      load: async () => ({ mode, palette: "civit" }),
      save: async () => undefined,
    };
    await render(
      <ThemeProvider store={store}>
        <CampusMap
          locations={[LOCATION]}
          eventsByLocation={new Map()}
          selectedId={null}
          onSelect={() => undefined}
        />
      </ThemeProvider>,
    );
    await waitFor(() => expect(mockMapProps.at(-1)?.userInterfaceStyle).toBe(mode));
  },
);
