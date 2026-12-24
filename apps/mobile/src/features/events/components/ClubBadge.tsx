import { StyleSheet, Text, View } from "react-native";

import { createStyles, themeFor, useTheme } from "@/theme";

import type { CampusEvent } from "../api";
import { clubInitials, clubPalette } from "../clubLook";

/** Kulübün renginde baş harfli kutu. Süstür: satırın okunan adında kulübün adı zaten var. */
export function ClubBadge({ club }: { club: CampusEvent["club"] }) {
  const styles = useStyles();
  const mode = useTheme().isDark ? "dark" : "light";
  const tone = themeFor(`${clubPalette(club.id)}-${mode}`).colors;
  return (
    <View testID="club-badge" style={[styles.box, { backgroundColor: tone.primary }]}>
      {/* Kutu sabit boyutlu: cihazın büyük yazı ayarı harfleri taşırmasın. */}
      <Text style={[styles.initials, { color: tone.primaryContrast }]} allowFontScaling={false}>
        {clubInitials(club.name)}
      </Text>
    </View>
  );
}

const SIZE = 48;

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    box: {
      width: SIZE,
      height: SIZE,
      borderRadius: theme.spacing[2],
      alignItems: "center",
      justifyContent: "center",
    },
    initials: {
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
