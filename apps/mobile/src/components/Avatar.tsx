import { StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

/** Ad soyaddan baş harfler: "Ayşe Nur Yılmaz" → "AY". */
export function initialsOf(fullName: string | undefined): string {
  const words = (fullName ?? "").trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "?";
  const first = words[0][0];
  const last = words.length > 1 ? words[words.length - 1][0] : "";
  return (first + last).toLocaleUpperCase("tr-TR");
}

/**
 * Profil fotoğrafı yerine baş harfli yuvarlak (#362). Sunucuda henüz profil fotoğrafı yok;
 * gelince bu bileşen görsel gösterir. Ekran okuyucudan gizlidir: çevresindeki düğme okunur.
 */
export function Avatar({ name, size = 36 }: { name: string | undefined; size?: number }) {
  const styles = useStyles();
  return (
    <View
      style={[styles.circle, { width: size, height: size, borderRadius: size / 2 }]}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      <Text style={[styles.text, { fontSize: size * 0.4 }]}>{initialsOf(name)}</Text>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    circle: {
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.primary,
    },
    text: {
      color: theme.colors.primaryContrast,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
