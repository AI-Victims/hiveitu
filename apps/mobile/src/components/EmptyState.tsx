import { Image, type ImageSourcePropType, Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

/**
 * Web'deki SVG'lerin aynısı (`apps/web/src/components/empty-state`); React Native SVG açamadığı
 * için PNG. Yalnızca native ekranların çizimleri var, ders ekranları WebView'dedir.
 */
export const EMPTY_ILLUSTRATIONS = {
  listings: require("./empty-state/listings.png"),
  notifications: require("./empty-state/notifications.png"),
  events: require("./empty-state/events.png"),
} satisfies Record<string, ImageSourcePropType>;

interface EmptyStateProps {
  illustration: keyof typeof EMPTY_ILLUSTRATIONS;
  title: string;
  description?: string;
  /** Yalnızca kullanıcının yapabileceği bir işlem varsa verilir. */
  action?: { label: string; onPress: () => void };
}

/**
 * Tam sayfa boş ekran (#464): çizim, başlık, açıklama ve isteğe bağlı düğme.
 * Hata ve yükleniyor durumları için kullanılmaz. Çizim süstür, ekran okuyucu atlar.
 */
export function EmptyState({ illustration, title, description, action }: EmptyStateProps) {
  const styles = useStyles();
  return (
    <View style={styles.container}>
      <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
        <Image
          testID={`empty-illustration-${illustration}`}
          source={EMPTY_ILLUSTRATIONS[illustration]}
          style={styles.image}
          resizeMode="contain"
        />
      </View>
      <View style={styles.texts}>
        <Text style={styles.title} accessibilityRole="header">
          {title}
        </Text>
        {description ? <Text style={styles.description}>{description}</Text> : null}
      </View>
      {action ? (
        <Pressable
          style={({ pressed }) => [styles.button, pressed && styles.pressed]}
          accessibilityRole="button"
          accessibilityLabel={action.label}
          onPress={action.onPress}
        >
          <Text style={styles.buttonText}>{action.label}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const IMAGE_WIDTH = 224;
/** Kısa açıklamalarda son kelime tek başına alt satıra düşmesin. */
const TEXT_MAX_WIDTH = 300;

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    container: {
      alignItems: "center",
      gap: theme.spacing[4],
      paddingVertical: theme.spacing[5],
      paddingHorizontal: theme.spacing[4],
    },
    image: {
      width: IMAGE_WIDTH,
      height: (IMAGE_WIDTH * 192) / 280,
    },
    texts: {
      maxWidth: TEXT_MAX_WIDTH,
      gap: theme.spacing[1],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
      textAlign: "center",
    },
    description: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
    button: {
      minHeight: theme.minTouchTarget,
      justifyContent: "center",
      paddingHorizontal: theme.spacing[5],
      paddingVertical: theme.spacing[2],
      borderRadius: theme.spacing[2],
      backgroundColor: theme.colors.primary,
    },
    pressed: {
      opacity: 0.85,
    },
    buttonText: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
      textAlign: "center",
    },
  }),
);
