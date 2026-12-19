import { render } from "@testing-library/react-native";

import type { CampusEvent, CampusLocation } from "../api";
import { CampusMap } from "../components/CampusMap";

// Her Marker'a verilen özellikler kaydedilir; gerçek harita testte yok.
const mockMarkerProps: Record<string, unknown>[] = [];
jest.mock("react-native-maps", () => {
  const { View } = jest.requireActual<typeof import("react-native")>("react-native");
  const MapView = ({ children }: { children?: unknown }) => children as never;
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
