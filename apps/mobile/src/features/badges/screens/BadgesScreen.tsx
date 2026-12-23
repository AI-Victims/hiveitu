import { router } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, RefreshControl, ScrollView, Text, View } from "react-native";

import { type Badge, useBadges } from "../api";
import { BadgeGrid } from "../components/BadgeGrid";
import { LoadState } from "../components/LoadState";
import { NextBadgeCard } from "../components/NextBadgeCard";
import { useSharedStyles } from "../components/styles";
import {
  activityBadgeCaption,
  activityBadgeDetail,
  DEMO_BANNER,
  locationBadgeCaption,
  locationBadgeDetail,
} from "../format";

function earnedCount(badges: Badge[]): number {
  return badges.filter((badge) => badge.earned_at).length;
}

/**
 * Rozetlerim (FR-34): sıradaki rozet, aktivite rozetleri ilerlemeyle, lokasyon rozetleri kazanılıp
 * kazanılmadığıyla; hepsi madalyon olarak (#463). Check-in buradan iki dokunuşta yapılır (NFR-07).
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
      <NextBadgeCard collection={data} />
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
        <BadgeGrid
          badges={data.activity_badges}
          columns={4}
          caption={(badge) => activityBadgeCaption(badge, data.visited_count)}
          detail={(badge) => activityBadgeDetail(badge, data.visited_count)}
        />
      </View>

      <View testID="badges-locations">
        <Text style={shared.sectionTitle} accessibilityRole="header">
          {`Lokasyon rozetleri (${earnedCount(data.location_badges)}/${data.location_badges.length})`}
        </Text>
        <BadgeGrid
          badges={data.location_badges}
          columns={3}
          caption={locationBadgeCaption}
          detail={locationBadgeDetail}
        />
      </View>
    </ScrollView>
  );
}
