import { StyleSheet, Text, useWindowDimensions, View } from "react-native";

import { createStyles, useTheme } from "@/theme";

import type { Badge } from "../api";
import { BadgeMedal } from "./BadgeMedal";

/** Telefonun yazı boyutu bu orandan büyükse iki sütuna inilir; adlar bölünmesin. */
const LARGE_FONT_SCALE = 1.3;

interface Props {
  badges: Badge[];
  columns: 3 | 4;
  /** Kutucukta görünen kısa metin. */
  caption: (badge: Badge) => string;
  /** Ekran okuyucunun adla birlikte okuduğu tam cümle. */
  detail: (badge: Badge) => string;
}

export function BadgeGrid({ badges, columns, caption, detail }: Props) {
  const theme = useTheme();
  const styles = useStyles();
  const { fontScale } = useWindowDimensions();
  const perRow = fontScale * theme.textScale > LARGE_FONT_SCALE ? 2 : columns;

  return (
    <View style={styles.grid}>
      {badges.map((badge) => (
        <View
          key={`${badge.kind}-${badge.location_id ?? badge.threshold}`}
          accessible
          accessibilityLabel={`${badge.name}, ${detail(badge)}`}
          style={[styles.tile, { width: `${100 / perRow}%` }]}
        >
          <BadgeMedal badge={badge} size={columns === 4 ? 64 : 76} />
          <Text style={[styles.name, !badge.earned_at && styles.nameLocked]}>{badge.name}</Text>
          <Text style={styles.caption}>{caption(badge)}</Text>
        </View>
      ))}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    grid: {
      flexDirection: "row",
      flexWrap: "wrap",
      rowGap: theme.spacing[4],
      marginTop: theme.spacing[3],
    },
    tile: {
      alignItems: "center",
      gap: theme.spacing[1],
      paddingHorizontal: theme.spacing[1],
    },
    name: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
      textAlign: "center",
    },
    nameLocked: {
      color: theme.colors.textSecondary,
    },
    caption: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.xs,
      textAlign: "center",
    },
  }),
);
