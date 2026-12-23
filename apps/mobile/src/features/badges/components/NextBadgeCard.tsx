import { StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

import type { BadgeCollection } from "../api";
import { nextActivityBadge, nextBadgeProgress } from "../format";
import { BadgeMedal } from "./BadgeMedal";

/** Sıradaki aktivite rozeti ve ilerleme; hepsi kazanıldıysa bunu söyler (#463). */
export function NextBadgeCard({ collection }: { collection: BadgeCollection }) {
  const styles = useStyles();
  if (collection.activity_badges.length === 0) return null;

  const next = nextActivityBadge(collection.activity_badges, collection.visited_count);
  if (!next) {
    return (
      <View testID="badges-next" style={styles.card}>
        <Text style={[styles.title, styles.body]}>Bütün aktivite rozetlerini kazandınız.</Text>
      </View>
    );
  }

  const { badge, visited, threshold } = next;
  return (
    <View testID="badges-next" style={styles.card}>
      <BadgeMedal badge={badge} size={60} preview />
      <View style={styles.body}>
        <Text style={styles.title}>{`Sıradaki: ${badge.name}`}</Text>
        <View
          accessible
          accessibilityRole="progressbar"
          accessibilityLabel={`${badge.name} ilerlemesi`}
          accessibilityValue={{ min: 0, max: threshold, now: visited }}
          style={styles.track}
        >
          <View style={[styles.fill, { width: `${(100 * visited) / threshold}%` }]} />
        </View>
        <Text style={styles.progress}>{nextBadgeProgress(next)}</Text>
      </View>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    card: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      padding: theme.spacing[3],
      borderRadius: theme.spacing[3],
      borderWidth: 1,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    body: {
      flex: 1,
      gap: theme.spacing[2],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
    track: {
      height: theme.spacing[2],
      borderRadius: theme.spacing[1],
      overflow: "hidden",
      backgroundColor: theme.colors.border,
    },
    fill: {
      height: "100%",
      borderRadius: theme.spacing[1],
      backgroundColor: theme.colors.primary,
    },
    progress: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
  }),
);
