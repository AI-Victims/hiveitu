import { appearancePaletteNames, colorPalettes, type ThemePaletteName } from "@hiveitu/tokens";
import { Pressable, StyleSheet, Switch, Text, View } from "react-native";

import { createStyles, useTheme, useThemePreference } from "@/theme";

/**
 * Paylaşılan görünüm kontrolleri: açık/koyu mod anahtarı ve isimsiz dört renk paleti kutusu.
 * Görünüm penceresi ve hızlı geçiş paneli aynı tercih state'ine bağlanır.
 */
export function AppearanceControls() {
  const styles = useStyles();
  const theme = useTheme();
  const { preference, setPreference } = useThemePreference();
  const schemeMode = theme.isDark ? "dark" : "light";

  const selectPalette = (palette: ThemePaletteName) => {
    setPreference({ ...preference, palette });
  };

  return (
    <View>
      <View style={styles.modeRow}>
        <Text style={styles.modeLabel}>Koyu mod</Text>
        <Switch
          value={theme.isDark}
          onValueChange={(dark) => setPreference({ ...preference, mode: dark ? "dark" : "light" })}
          accessibilityLabel="Koyu mod"
          trackColor={{ false: theme.colors.border, true: theme.colors.primary }}
          thumbColor={theme.isDark ? theme.colors.primaryContrast : theme.colors.surface}
          ios_backgroundColor={theme.colors.border}
        />
      </View>

      <View style={styles.divider} />
      <Text style={styles.sectionTitle}>Renk teması</Text>
      <View style={styles.paletteGrid} accessibilityRole="radiogroup" accessibilityLabel="Renk teması">
        {appearancePaletteNames.map((id) => {
          const palette = colorPalettes[id];
          const scheme = palette[schemeMode];
          const previewColors = [
            scheme.background,
            scheme.surfaceElevated,
            scheme.textSecondary,
            scheme.primary,
          ];
          const selected = preference.palette === id;
          return (
            <Pressable
              key={id}
              style={[styles.paletteOption, selected && styles.paletteOptionSelected]}
              accessibilityRole="radio"
              accessibilityLabel={palette.label}
              accessibilityState={{ checked: selected }}
              onPress={() => selectPalette(id)}
            >
              <View
                style={styles.previewRow}
                accessibilityElementsHidden
                importantForAccessibility="no"
              >
                {previewColors.map((color, index) => (
                  <View
                    key={`${color}-${index}`}
                    style={[
                      styles.previewCircle,
                      index > 0 && styles.previewCircleOverlap,
                      { backgroundColor: color },
                    ]}
                  />
                ))}
              </View>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    modeRow: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
    },
    modeLabel: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    sectionTitle: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
      marginTop: theme.spacing[2],
      marginBottom: theme.spacing[1],
    },
    divider: {
      height: StyleSheet.hairlineWidth,
      backgroundColor: theme.colors.border,
      marginVertical: theme.spacing[2],
    },
    paletteGrid: {
      flexDirection: "row",
      flexWrap: "wrap",
      gap: theme.spacing[2],
      marginBottom: theme.spacing[2],
    },
    paletteOption: {
      flexBasis: "47%",
      flexGrow: 1,
      height: theme.minTouchTarget + theme.spacing[6],
      borderRadius: theme.spacing[3],
      alignItems: "center",
      justifyContent: "center",
      borderWidth: 2,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    paletteOptionSelected: {
      borderColor: theme.colors.primary,
      backgroundColor: theme.colors.surfaceElevated,
    },
    previewRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
    },
    previewCircle: {
      width: 40,
      height: 40,
      borderRadius: 20,
    },
    previewCircleOverlap: {
      marginLeft: -12,
    },
  }),
);
