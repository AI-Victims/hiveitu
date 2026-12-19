import { router } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, RefreshControl, ScrollView, Text, View } from "react-native";

import { type Badge, useBadges } from "../api";
import { LoadState } from "../components/LoadState";
import { useSharedStyles } from "../components/styles";
import { activityBadgeDetail, DEMO_BANNER, locationBadgeDetail } from "../format";

function earnedCount(badges: Badge[]): number {
  return badges.filter((badge) => badge.earned_at).length;
}

/**
 * Rozetlerim (FR-34): aktivite rozetleri ilerlemeyle, lokasyon rozetleri kazanılıp
 * kazanılmadığıyla. Check-in buradan iki dokunuşta yapılır (NFR-07).
 */
export default function BadgesScreen() {
  const shared = useSharedStyles();
  const badges = useBadges();
  const [refreshing, setRefreshing] = useState(false);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await badges.refetch();
    } finally {
      setRefreshing(false);
    }
  }, [badges]);

  if (!badges.data) {
    return <LoadState error={badges.error} onRetry={() => void badges.refetch()} />;
  }

  const data = badges.data;
  return (
    <ScrollView
      testID="badges-scroll"
      style={shared.container}
      contentContainerStyle={shared.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
    >
      {data.demo_mode ? (
        <View style={shared.banner}>
          <Text style={shared.bannerText}>{DEMO_BANNER}</Text>
        </View>
      ) : null}

      <Text style={shared.body}>
        {data.visited_count > 0
          ? `${data.visited_count} lokasyonda check-in yaptınız.`
          : "Henüz check-in yapmadınız. İlk rozetiniz için bir kampüs noktasında check-in yapın."}
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Check-in yap"
        style={shared.primaryButton}
        onPress={() => router.push("/profile/check-in")}
      >
        <Text style={shared.primaryButtonText}>Check-in yap</Text>
      </Pressable>

      <View testID="badges-activity">
        <Text style={shared.sectionTitle} accessibilityRole="header">
          {`Aktivite rozetleri (${earnedCount(data.activity_badges)}/${data.activity_badges.length})`}
        </Text>
        {data.activity_badges.map((badge) => (
          <View key={`activity-${badge.threshold}`} style={shared.row}>
            <View style={shared.rowText}>
              <Text style={shared.rowTitle}>{badge.name}</Text>
              <Text style={shared.secondary}>{activityBadgeDetail(badge, data.visited_count)}</Text>
            </View>
          </View>
        ))}
      </View>

      <View testID="badges-locations">
        <Text style={shared.sectionTitle} accessibilityRole="header">
          {`Lokasyon rozetleri (${earnedCount(data.location_badges)}/${data.location_badges.length})`}
        </Text>
        {data.location_badges.map((badge) => (
          <View key={`location-${badge.location_id}`} style={shared.row}>
            <View style={shared.rowText}>
              <Text style={shared.rowTitle}>{badge.name}</Text>
              <Text style={shared.secondary}>{locationBadgeDetail(badge)}</Text>
            </View>
          </View>
        ))}
      </View>
    </ScrollView>
  );
}
