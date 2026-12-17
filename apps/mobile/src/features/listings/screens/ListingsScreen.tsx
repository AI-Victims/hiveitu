import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği T-07 ekler.
export default function ListingsScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        İlanlar
      </Text>
      <Text style={styles.body}>Sosyal ilanlar burada olacak.</Text>
    </View>
  );
}
