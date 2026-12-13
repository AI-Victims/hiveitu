import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği #12 (T-11.3) ekler.
export default function CoursesScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Dersler
      </Text>
      <Text style={styles.body}>Ders kataloğu burada açılacak.</Text>
    </View>
  );
}
