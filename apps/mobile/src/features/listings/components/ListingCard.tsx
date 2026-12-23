import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import type { ComponentProps } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles, useTheme } from "@/theme";

import type { Listing } from "../api";
import { categoryLabel, formatListingTime, freeSpotsText, occupancyText } from "../form";
import { ListingCover } from "./ListingCover";

/** Listede bir ilan. Katılımcı isimleri listede yok (API); detaya dokunarak gidilir. */
export function ListingCard({ listing, now, onPress }: { listing: Listing; now: Date; onPress: () => void }) {
  const styles = useStyles();
  const time = formatListingTime(listing.starts_at, now);
  const occupancy = occupancyText(listing);
  const cancelled = listing.status === "cancelled";
  const filled = Math.min(100, Math.round((listing.participant_count / Math.max(1, listing.capacity)) * 100));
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
      <View>
        <ListingCover category={listing.category} dimmed={cancelled} />
        <Text style={styles.category}>{categoryLabel(listing.category)}</Text>
      </View>
      <View style={styles.body}>
        <Text style={[styles.title, cancelled && styles.cancelledTitle]} numberOfLines={2}>
          {listing.title}
        </Text>
        <MetaRow icon="clock-outline" text={time} />
        <MetaRow icon="map-marker-outline" text={listing.place} numberOfLines={1} />
        {cancelled ? null : (
          <View style={styles.track}>
            <View style={[styles.fill, { width: `${filled}%` }]} />
          </View>
        )}
        <View style={styles.badges}>
          <Text style={styles.occupancy}>{occupancy}</Text>
          {cancelled ? (
            <Text style={[styles.badge, styles.badgeCancelled]}>İptal edildi</Text>
          ) : (
            <Text style={styles.free}>{freeSpotsText(listing)}</Text>
          )}
          {listing.can_manage ? <Text style={[styles.badge, styles.badgeOwner]}>Senin ilanın</Text> : null}
          {listing.is_participant ? <Text style={[styles.badge, styles.badgeJoined]}>Katıldın</Text> : null}
        </View>
      </View>
    </Pressable>
  );
}

function MetaRow({
  icon,
  text,
  numberOfLines,
}: {
  icon: ComponentProps<typeof MaterialCommunityIcons>["name"];
  text: string;
  numberOfLines?: number;
}) {
  const theme = useTheme();
  const styles = useStyles();
  return (
    <View style={styles.metaRow}>
      <MaterialCommunityIcons name={icon} size={theme.fontSize.md} color={theme.colors.textSecondary} />
      <Text style={styles.meta} numberOfLines={numberOfLines}>
        {text}
      </Text>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    card: {
      overflow: "hidden",
      borderRadius: theme.spacing[4],
      borderWidth: 1,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    body: {
      padding: theme.spacing[4],
      gap: theme.spacing[1],
    },
    pressed: {
      opacity: 0.7,
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.semibold,
    },
    cancelledTitle: {
      color: theme.colors.textSecondary,
      textDecorationLine: "line-through",
    },
    category: {
      position: "absolute",
      left: theme.spacing[3],
      top: theme.spacing[3],
      paddingHorizontal: theme.spacing[3],
      paddingVertical: theme.spacing[1],
      borderRadius: theme.spacing[4],
      overflow: "hidden",
      backgroundColor: theme.colors.surface,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
    metaRow: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[2],
    },
    meta: {
      flex: 1,
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    track: {
      height: theme.spacing[2],
      marginTop: theme.spacing[2],
      borderRadius: theme.spacing[1],
      overflow: "hidden",
      backgroundColor: theme.colors.border,
    },
    fill: {
      height: "100%",
      backgroundColor: theme.colors.primary,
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
    free: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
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
