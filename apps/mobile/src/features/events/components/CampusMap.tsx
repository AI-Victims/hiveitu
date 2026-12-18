import MapView, { Marker } from "react-native-maps";
import { StyleSheet } from "react-native";

import { theme } from "@/theme";

import type { CampusEvent, CampusLocation } from "../api";

/** Ayazağa kampüsünün tamamı ilk açılışta görünür. */
export const AYAZAGA_REGION = {
  latitude: 41.1045,
  longitude: 29.0235,
  latitudeDelta: 0.014,
  longitudeDelta: 0.014,
};

export function markerLabel(location: CampusLocation, eventCount: number): string {
  return eventCount > 0
    ? `${location.name}, ${eventCount} etkinlik`
    : `${location.name}, etkinlik yok`;
}

/**
 * Lokasyon pinleri. Etkinliği olan lokasyonlar vurgulu renkte; pine dokunmak lokasyonu seçer.
 * Expo Go'da iOS Apple Maps, Android Google Maps kullanır (API anahtarı gerekmez).
 */
export function CampusMap({
  locations,
  eventsByLocation,
  selectedId,
  onSelect,
}: {
  locations: CampusLocation[];
  eventsByLocation: Map<number, CampusEvent[]>;
  selectedId: number | null;
  onSelect: (locationId: number) => void;
}) {
  return (
    <MapView
      style={styles.map}
      initialRegion={AYAZAGA_REGION}
      accessibilityLabel="Ayazağa kampüs haritası"
    >
      {locations.map((location) => {
        const count = eventsByLocation.get(location.id)?.length ?? 0;
        const selected = location.id === selectedId;
        return (
          <Marker
            key={location.id}
            testID={`marker-${location.id}`}
            identifier={String(location.id)}
            coordinate={{ latitude: location.latitude, longitude: location.longitude }}
            title={location.name}
            description={count > 0 ? `${count} etkinlik` : undefined}
            pinColor={
              selected
                ? theme.colors.secondary
                : count > 0
                  ? theme.colors.primary
                  : theme.colors.textSecondary
            }
            accessibilityLabel={markerLabel(location, count)}
            onPress={() => onSelect(location.id)}
          />
        );
      })}
    </MapView>
  );
}

const styles = StyleSheet.create({
  map: {
    flex: 1,
  },
});
