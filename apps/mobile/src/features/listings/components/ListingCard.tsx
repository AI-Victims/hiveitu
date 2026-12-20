import { Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

import type { Listing } from "../api";
import { categoryLabel, formatListingTime, occupancyText } from "../form";

/** Listede bir ilan. Katılımcı isimleri listede yok (API); detaya dokunarak gidilir. */
export function ListingCard({ listing, now, onPress }: { listing: Listing; now: Date; onPress: () => void }) {
  const styles = useStyles();
  const time = formatListingTime(listing.starts_at, now);
  const occupancy = occupancyText(listing);
  const cancelled = listing.status === "cancelled";
  const label = [
    listing.title,
    categoryLabel(listing.category),
    time,
    listing.place,
    occupancy,
    cancelled ? "iptal edildi" : null,
    listing.can_manage ? "senin ilanın" : null,
    listing.is_participant ? "katıldın" : null,
  ]
    .filter(Boolean)
    .join(", ");

  return (
    <Pressable
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
    >
      <View style={styles.titleRow}>
        <Text style={[styles.title, cancelled && styles.cancelledTitle]} numberOfLines={2}>
          {listing.title}
        </Text>
        <Text style={styles.category}>{categoryLabel(listing.category)}</Text>
      </View>
      <Text style={styles.meta}>{time}</Text>
      <Text style={styles.meta} numberOfLines={1}>
        {listing.place}
      </Text>
      <View style={styles.badges}>
        <Text style={styles.occupancy}>{occupancy}</Text>
        {cancelled ? <Text style={[styles.badge, styles.badgeCancelled]}>İptal edildi</Text> : null}
        {listing.can_manage ? <Text style={[styles.badge, styles.badgeOwner]}>Senin ilanın</Text> : null}
        {listing.is_participant ? <Text style={[styles.badge, styles.badgeJoined]}>Katıldın</Text> : null}
      </View>
    </Pressable>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    card: {
      minHeight: theme.minTouchTarget,
      paddingHorizontal: theme.spacing[4],
      paddingVertical: theme.spacing[3],
      gap: theme.spacing[1],
      backgroundColor: theme.colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
    },
    pressed: {
      opacity: 0.7,
    },
    titleRow: {
      flexDirection: "row",
      alignItems: "flex-start",
      gap: theme.spacing[2],
    },
    title: {
      flex: 1,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    cancelledTitle: {
      color: theme.colors.textSecondary,
      textDecorationLine: "line-through",
    },
    category: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
    meta: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    badges: {
      flexDirection: "row",
      flexWrap: "wrap",
      alignItems: "center",
      gap: theme.spacing[2],
      marginTop: theme.spacing[1],
    },
    occupancy: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.medium,
    },
    badge: {
      paddingHorizontal: theme.spacing[2],
      paddingVertical: theme.spacing[1] / 2,
      borderRadius: theme.spacing[2],
      overflow: "hidden",
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
    badgeCancelled: {
      backgroundColor: theme.colors.error,
      color: theme.colors.primaryContrast,
    },
    badgeOwner: {
      backgroundColor: theme.colors.secondary,
      color: theme.colors.secondaryContrast,
    },
    badgeJoined: {
      backgroundColor: theme.colors.success,
      color: theme.colors.primaryContrast,
    },
  }),
);
