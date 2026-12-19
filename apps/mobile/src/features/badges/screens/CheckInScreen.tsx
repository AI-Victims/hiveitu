import { FlatList, Text, View } from "react-native";

import { type Badge, useBadges } from "../api";
import { CheckInButton } from "../components/CheckInButton";
import { LoadState } from "../components/LoadState";
import { useSharedStyles } from "../components/styles";
import { DEMO_BANNER, LOCATION_NOTE, locationBadgeDetail } from "../format";

/**
 * Check-in (FR-33, FR-35): lokasyonlar `GET /badges`'taki lokasyon rozetlerinden listelenir; her
 * satırın kendi düğmesi var. Konum yalnızca düğmeye basınca okunur (NFR-10).
 */
export default function CheckInScreen() {
  const shared = useSharedStyles();
  const badges = useBadges();

  if (!badges.data) {
    return <LoadState error={badges.error} onRetry={() => void badges.refetch()} />;
  }

  const data = badges.data;
  return (
    <FlatList
      testID="checkin-list"
      style={shared.container}
      contentContainerStyle={shared.content}
      data={data.location_badges}
      keyExtractor={(badge) => String(badge.location_id)}
      ListHeaderComponent={
        <View style={shared.header}>
          {data.demo_mode ? (
            <View style={shared.banner}>
              <Text style={shared.bannerText}>{DEMO_BANNER}</Text>
            </View>
          ) : null}
          <Text style={shared.secondary}>{LOCATION_NOTE}</Text>
        </View>
      }
      renderItem={({ item }) => <LocationRow badge={item} />}
    />
  );
}

function LocationRow({ badge }: { badge: Badge }) {
  const shared = useSharedStyles();
  if (badge.location_id === null) return null;
  return (
    <View style={shared.row}>
      <View style={shared.rowText}>
        <Text style={shared.rowTitle}>{badge.name}</Text>
        <Text style={shared.secondary}>{locationBadgeDetail(badge)}</Text>
      </View>
      <CheckInButton locationId={badge.location_id} locationName={badge.name} />
    </View>
  );
}
