import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import type { ComponentProps } from "react";
import { StyleSheet, Text, View } from "react-native";

import { createStyles, useTheme } from "@/theme";

import type { CampusEvent } from "../api";
import { timeRange, timeRangeWithDay } from "../schedule";
import { ClubBadge } from "./ClubBadge";

function isOngoing(event: CampusEvent, now: Date): boolean {
  return new Date(event.starts_at) <= now && now < new Date(event.ends_at);
}

/** Takvim ve lokasyon panelindeki tek etkinlik satırı. */
export function EventRow({
  event,
  now,
  withDay = false,
  showLocation = true,
}: {
  event: CampusEvent;
  now: Date;
  /** Takvimde gün başlığı zaten var; haritada yaklaşanların günü satırda yazılır. */
  withDay?: boolean;
  showLocation?: boolean;
}) {
  const styles = useStyles();
  const ongoing = isOngoing(event, now);
  const time = withDay ? timeRangeWithDay(event, now) : timeRange(event);
  const place = showLocation ? `${event.location.name} · ${event.club.name}` : event.club.name;
  const description = event.description.trim();

  return (
    <View
      style={styles.row}
      accessible
      accessibilityLabel={`${event.title}. ${time}. ${place}${description ? `. ${description}` : ""}${ongoing ? ". Şu an sürüyor" : ""}`}
    >
      <ClubBadge club={event.club} />
      <View style={styles.body}>
        <View style={styles.header}>
          <Text style={styles.title}>{event.title}</Text>
          {ongoing ? <Text style={styles.badge}>Şu an</Text> : null}
        </View>
        <Detail icon="clock-outline" text={time} />
        {showLocation ? <Detail icon="map-marker-outline" text={event.location.name} /> : null}
        <Text style={styles.meta}>{event.club.name}</Text>
        {description ? <Text style={styles.description}>{description}</Text> : null}
      </View>
    </View>
  );
}

function Detail({
  icon,
  text,
}: {
  icon: ComponentProps<typeof MaterialCommunityIcons>["name"];
  text: string;
}) {
  const styles = useStyles();
  const theme = useTheme();
  return (
    <View style={styles.detail}>
      <MaterialCommunityIcons
        name={icon}
        size={theme.fontSize.md}
        style={{ color: theme.colors.textSecondary }}
      />
      <Text style={[styles.meta, styles.detailText]}>{text}</Text>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    row: {
      minHeight: theme.minTouchTarget,
      paddingVertical: theme.spacing[3],
      paddingHorizontal: theme.spacing[4],
      flexDirection: "row",
      gap: theme.spacing[3],
      backgroundColor: theme.colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
    },
    body: {
      flex: 1,
      gap: theme.spacing[1],
    },
    detail: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[1],
    },
    detailText: { flexShrink: 1 },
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
