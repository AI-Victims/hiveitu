import { Modal, Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { createStyles, useTheme } from "@/theme";

import { AppearanceControls } from "./AppearanceControls";

/**
 * Görünüm penceresi (#362): açık/koyu mod anahtarı ve isimsiz dört renk paleti kutusu.
 * Seçim hemen uygulanır ve cihazda saklanır.
 */
export function AppearanceSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();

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
          <AppearanceControls />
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
