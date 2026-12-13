import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği T-10 ekler.
export default function NotificationsScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Bildirimler
      </Text>
      <Text style={styles.body}>Bildirimlerin burada görünecek.</Text>
    </View>
  );
}
