import { Modal, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import type { DarkVariant, ThemeMode } from "@/lib/themePreference";
import { createStyles, useTheme, useThemePreference } from "@/theme";

const MODES: { value: ThemeMode; label: string }[] = [
  { value: "light", label: "Kapalı" },
  { value: "dark", label: "Açık" },
  { value: "system", label: "Cihaz ayarını kullan" },
];

const VARIANTS: { value: DarkVariant; label: string; hint: string }[] = [
  { value: "dim", label: "Lacivert", hint: "İTÜ lacivertine çalan koyu ton" },
  { value: "dark", label: "Siyah", hint: "Tam siyah, OLED ekranda pil dostu" },
];

/**
 * Görünüm penceresi (#362): X'teki "Görünüm" ayarı gibi koyu modu (kapalı / açık / cihaz) ve
 * koyu temayı (lacivert / siyah) seçtirir. Seçim hemen uygulanır ve cihazda saklanır.
 */
export function AppearanceSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const { preference, setPreference } = useThemePreference();

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <Pressable
          style={[StyleSheet.absoluteFill, styles.scrim]}
          accessibilityRole="button"
          accessibilityLabel="Görünüm penceresini kapat"
          onPress={onClose}
        />
        <View
          style={[styles.sheet, { paddingBottom: insets.bottom + theme.spacing[4] }]}
          accessibilityViewIsModal
        >
          <View style={styles.grabber} />
          <Text style={styles.title} accessibilityRole="header">
            Görünüm
          </Text>

          <Text style={styles.sectionTitle}>Koyu mod</Text>
          <View accessibilityRole="radiogroup">
            {MODES.map(({ value, label }) => (
              <Option
                key={value}
                label={label}
                selected={preference.mode === value}
                onPress={() => setPreference({ ...preference, mode: value })}
              />
            ))}
          </View>

          <View style={styles.divider} />
          <Text style={styles.sectionTitle}>Koyu tema</Text>
          <View accessibilityRole="radiogroup">
            {VARIANTS.map(({ value, label, hint }) => (
              <Option
                key={value}
                label={label}
                hint={hint}
                selected={preference.darkVariant === value}
                onPress={() => setPreference({ ...preference, darkVariant: value })}
              />
            ))}
          </View>

          <Pressable
            style={styles.done}
            accessibilityRole="button"
            accessibilityLabel="Tamam"
            onPress={onClose}
          >
            <Text style={styles.doneText}>Tamam</Text>
          </Pressable>
        </View>
      </View>
    </Modal>
  );
}

function Option({
  label,
  hint,
  selected,
  onPress,
}: {
  label: string;
  hint?: string;
  selected: boolean;
  onPress: () => void;
}) {
  const styles = useStyles();
  const theme = useTheme();
  return (
    <Pressable
      style={styles.option}
      accessibilityRole="radio"
      accessibilityLabel={label}
      accessibilityHint={hint}
      accessibilityState={{ checked: selected }}
      onPress={onPress}
    >
      <View style={styles.optionText}>
        <Text style={styles.optionLabel}>{label}</Text>
        {hint ? <Text style={styles.optionHint}>{hint}</Text> : null}
      </View>
      <MaterialCommunityIcons
        name={selected ? "radiobox-marked" : "radiobox-blank"}
        size={24}
        style={{ color: selected ? theme.colors.primary : theme.colors.textSecondary }}
        accessibilityElementsHidden
        importantForAccessibility="no"
      />
    </Pressable>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    backdrop: {
      flex: 1,
      justifyContent: "flex-end",
    },
    scrim: {
      backgroundColor: theme.colors.scrim,
      opacity: theme.scrimOpacity,
    },
    sheet: {
      backgroundColor: theme.colors.background,
      borderTopLeftRadius: theme.spacing[5],
      borderTopRightRadius: theme.spacing[5],
      paddingHorizontal: theme.spacing[4],
      paddingTop: theme.spacing[2],
      borderTopWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
    },
    grabber: {
      alignSelf: "center",
      width: theme.spacing[6] + theme.spacing[2],
      height: theme.spacing[1],
      borderRadius: theme.spacing[1],
      backgroundColor: theme.colors.border,
      marginBottom: theme.spacing[3],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
      textAlign: "center",
      marginBottom: theme.spacing[3],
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
    option: {
      minHeight: theme.minTouchTarget + theme.spacing[1],
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
    },
    optionText: { flex: 1 },
    optionLabel: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    optionHint: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.xs,
    },
    done: {
      minHeight: theme.minTouchTarget,
      marginTop: theme.spacing[4],
      borderRadius: theme.minTouchTarget / 2,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.primary,
    },
    doneText: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
