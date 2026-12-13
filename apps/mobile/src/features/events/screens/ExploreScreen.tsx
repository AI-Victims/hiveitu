import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği T-08 ekler.
export default function ExploreScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Keşfet
      </Text>
      <Text style={styles.body}>Kampüs haritası ve etkinlikler burada olacak.</Text>
    </View>
  );
}
