import { semanticColors, spacing, typography } from "@hiveitu/tokens";
import { StyleSheet, Text, View } from "react-native";

// Geçici açılış ekranı (#6 adım 1). Sekmeler adım 6–7'de gelir.
export default function Index() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        HiveITU
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    padding: spacing[4],
    backgroundColor: semanticColors.background,
  },
  title: {
    color: semanticColors.primary,
    fontSize: typography.fontSize.xl,
    fontWeight: "700",
  },
});
