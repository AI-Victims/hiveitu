import { StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

import type { CampusEvent } from "../api";
import { timeRange } from "../schedule";

function isOngoing(event: CampusEvent, now: Date): boolean {
  return new Date(event.starts_at) <= now && now < new Date(event.ends_at);
}

/** Takvim ve lokasyon panelindeki tek etkinlik satırı. */
export function EventRow({
  event,
  now,
  showLocation = true,
}: {
  event: CampusEvent;
  now: Date;
  showLocation?: boolean;
}) {
  const styles = useStyles();
  const ongoing = isOngoing(event, now);
  const time = timeRange(event);
  const place = showLocation ? `${event.location.name} · ${event.club.name}` : event.club.name;
  const description = event.description.trim();

  return (
    <View
      style={styles.row}
      accessible
      accessibilityLabel={`${event.title}. ${time}. ${place}${description ? `. ${description}` : ""}${ongoing ? ". Şu an sürüyor" : ""}`}
    >
      <View style={styles.header}>
        <Text style={styles.title}>{event.title}</Text>
        {ongoing ? <Text style={styles.badge}>Şu an</Text> : null}
      </View>
      <Text style={styles.meta}>{time}</Text>
      <Text style={styles.meta}>{place}</Text>
      {description ? <Text style={styles.description}>{description}</Text> : null}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    row: {
      minHeight: theme.minTouchTarget,
      paddingVertical: theme.spacing[3],
      paddingHorizontal: theme.spacing[4],
      gap: theme.spacing[1],
      backgroundColor: theme.colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
    },
    header: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[2],
    },
    title: {
      flexShrink: 1,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    badge: {
      overflow: "hidden",
      paddingHorizontal: theme.spacing[2],
      paddingVertical: theme.spacing[1],
      borderRadius: theme.spacing[2],
      backgroundColor: theme.colors.secondary,
      color: theme.colors.secondaryContrast,
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
    meta: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    description: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
    },
  }),
);
