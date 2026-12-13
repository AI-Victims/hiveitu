import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği T-10 ekler.
export default function ProfileScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Profil
      </Text>
      <Text style={styles.body}>Profil bilgilerin burada olacak.</Text>
    </View>
  );
}
