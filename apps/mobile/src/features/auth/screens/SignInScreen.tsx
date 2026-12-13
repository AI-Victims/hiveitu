import { Text, View } from "react-native";

import { placeholderStyles as styles } from "@/theme";

// Boş ekran (#6). İçeriği #9 (T-01) ekler.
export default function SignInScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Giriş yap
      </Text>
      <Text style={styles.body}>@itu.edu.tr adresinle giriş burada olacak.</Text>
    </View>
  );
}
