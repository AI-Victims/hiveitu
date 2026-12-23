import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { StyleSheet, View } from "react-native";

import { createStyles, themeFor, useTheme } from "@/theme";

import type { Badge } from "../api";
import { badgeLook } from "../look";

interface Props {
  badge: Badge;
  size: number;
  /** Kazanılmamış rozeti kilitsiz ve renkli çizer ("Sıradaki rozet" kutusu). */
  preview?: boolean;
}

/**
 * Petek şeklinde rozet madalyonu (#463). Kazanılan rozet kategorisinin renginde, kazanılmayan gri
 * ve kilitlidir. Süs amaçlıdır: rozetin adını ve durumunu çevresindeki öğe okutur.
 */
export function BadgeMedal({ badge, size, preview = false }: Props) {
  const theme = useTheme();
  const styles = useStyles();
  const { palette, icon } = badgeLook(badge);
  const locked = !badge.earned_at && !preview;
  const tone = themeFor(`${palette}-${theme.isDark ? "dark" : "light"}`).colors;
  const fill = locked ? theme.colors.border : tone.primary;
  const ink = locked ? theme.colors.textSecondary : tone.primaryContrast;
  const lockSize = Math.round(size * 0.3);

  return (
    <View
      style={[styles.medal, { width: size, height: size }]}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      <MaterialCommunityIcons name="hexagon" size={size} color={fill} style={styles.layer} />
      {/* İnce iç çerçeve: iki petek arasında kalan şerit. */}
      <MaterialCommunityIcons
        name="hexagon"
        size={Math.round(size * 0.84)}
        color={ink}
        style={[styles.layer, styles.ring]}
      />
      <MaterialCommunityIcons name="hexagon" size={Math.round(size * 0.78)} color={fill} style={styles.layer} />
      <MaterialCommunityIcons name={icon} size={Math.round(size * 0.4)} color={ink} />
      {locked ? (
        <View
          testID="badge-lock"
          style={[styles.lock, { width: lockSize, height: lockSize, borderRadius: lockSize / 2 }]}
        >
          <MaterialCommunityIcons
            name="lock"
            size={Math.round(lockSize * 0.65)}
            color={theme.colors.textSecondary}
          />
        </View>
      ) : null}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    medal: {
      alignItems: "center",
      justifyContent: "center",
    },
    layer: {
      position: "absolute",
    },
    ring: {
      opacity: 0.45,
    },
    lock: {
      position: "absolute",
      right: 0,
      bottom: 0,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.surface,
    },
  }),
);
