import { useEffect, useRef } from "react";
import MapView, { Marker } from "react-native-maps";
import { StyleSheet } from "react-native";

import { createStyles, useTheme } from "@/theme";

import type { CampusEvent, CampusLocation } from "../api";

/**
 * Ayazağa kampüsünün tamamı ilk açılışta görünür: seed'deki 23 lokasyonun ortası, kenarlarda pay
 * bırakarak (en doğudaki Vadi Yurtları dahil).
 */
export const AYAZAGA_REGION = {
  latitude: 41.10486,
  longitude: 29.02714,
  latitudeDelta: 0.012,
  longitudeDelta: 0.022,
};

/** Listeden seçilen lokasyona yaklaşırken görünen alan (#371). */
const FOCUS_DELTA = { latitudeDelta: 0.004, longitudeDelta: 0.007 };

/** Etkinliği olmayan pinin saydamlığı. */
const IDLE_PIN_OPACITY = 0.45;

export function markerLabel(location: CampusLocation, eventCount: number): string {
  return eventCount > 0
    ? `${location.name}, ${eventCount} etkinlik`
    : `${location.name}, etkinlik yok`;
}

/**
 * Lokasyon pinleri. Etkinliği olan lokasyonlar vurgulu renkte; pine dokunmak lokasyonu seçer.
 * Expo Go'da iOS Apple Maps, Android Google Maps kullanır (API anahtarı gerekmez).
 * Android pin renginin yalnızca tonunu çizer (lacivert ile gri neredeyse aynı mavi olur); bu yüzden
 * etkinliksiz pinler ayrıca soluk, seçili ve etkinlikli pinler üstte.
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
  const theme = useTheme();
  const styles = useStyles();
  const mapRef = useRef<MapView>(null);
  // Seçilen lokasyon (pin ya da "Lokasyon seçin" listesi) haritada ortalanır.
  const selected = locations.find((location) => location.id === selectedId);
  useEffect(() => {
    if (!selected) return;
    mapRef.current?.animateToRegion?.(
      { latitude: selected.latitude, longitude: selected.longitude, ...FOCUS_DELTA },
      300,
    );
  }, [selected]);
  return (
    <MapView
      ref={mapRef}
      style={styles.map}
      initialRegion={AYAZAGA_REGION}
      // Verilmezse harita telefonun ayarına uyar, uygulamanın seçimine değil (#392).
      userInterfaceStyle={theme.isDark ? "dark" : "light"}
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
            // Yerel bilgi balonu (title/description) bilerek yok: balon arkadaki
            // iğnelere dokunmayı engelliyordu. Seçili konum alt panelde gösterilir.
            pinColor={
              selected
                ? theme.colors.secondary
                : count > 0
                  ? theme.colors.primary
                  : theme.colors.textSecondary
            }
            opacity={selected || count > 0 ? 1 : IDLE_PIN_OPACITY}
            zIndex={selected ? 2 : count > 0 ? 1 : 0}
            accessibilityLabel={markerLabel(location, count)}
            onPress={() => onSelect(location.id)}
          />
        );
      })}
    </MapView>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    map: {
      flex: 1,
    },
  }),
);
