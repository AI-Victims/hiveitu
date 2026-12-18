/**
 * Leaflet haritası. Leaflet modül yüklenirken `window`'a eriştiği için bu dosya yalnızca
 * `React.lazy` ile (tarayıcıda) yüklenir. Pinler yalnızca `GET /locations` noktalarıdır.
 */
import "leaflet/dist/leaflet.css";

import { useTheme } from "@mui/material/styles";
import type { LatLngTuple } from "leaflet";
import { CircleMarker, MapContainer, TileLayer, Tooltip } from "react-leaflet";

import type { LocationOut } from "../types";

// OSM karo sunucusu artık alt alan adı ({s}) yerine tek adresi öneriyor.
const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> katkıcıları';
const SINGLE_LOCATION_ZOOM = 17;
const PIN_RADIUS = 8;
export const SELECTED_PIN_RADIUS = 12;
/** Kenardaki pinler yarım kesilmesin: sınırlara sığdırırken bırakılan boşluk (px). */
export const MAP_EDGE_PADDING_PX = 24;
/** Dar ekranda tam sayı zoom kampüsü gereğinden küçük gösterir; ara zoom düzeyine izin ver. */
const ZOOM_SNAP = 0.25;

export interface CampusMapProps {
  locations: LocationOut[];
  eventCounts: Map<number, number>;
  selectedId: number | null;
  onSelect: (locationId: number) => void;
}

export default function CampusMap({ locations, eventCounts, selectedId, onSelect }: CampusMapProps) {
  const theme = useTheme();
  const positions: LatLngTuple[] = locations.map((location) => [
    location.latitude,
    location.longitude,
  ]);
  const single = positions.length === 1 ? positions[0] : undefined;
  const view = single ? { center: single, zoom: SINGLE_LOCATION_ZOOM } : { bounds: positions };

  return (
    <MapContainer
      {...view}
      boundsOptions={{ padding: [MAP_EDGE_PADDING_PX, MAP_EDGE_PADDING_PX] }}
      zoomSnap={ZOOM_SNAP}
      scrollWheelZoom={false}
      style={{ height: "100%", width: "100%" }}
    >
      <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
      {locations.map((location) => {
        const hasEvents = (eventCounts.get(location.id) ?? 0) > 0;
        const selected = location.id === selectedId;
        const fill = hasEvents ? theme.palette.primary.main : theme.palette.grey[500];
        return (
          <CircleMarker
            key={location.id}
            center={[location.latitude, location.longitude]}
            radius={selected ? SELECTED_PIN_RADIUS : PIN_RADIUS}
            pathOptions={{
              color: selected ? theme.palette.secondary.main : fill,
              fillColor: fill,
              fillOpacity: selected ? 0.9 : 0.6,
              weight: selected ? 3 : 2,
            }}
            eventHandlers={{ click: () => onSelect(location.id) }}
          >
            <Tooltip>{location.name}</Tooltip>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
