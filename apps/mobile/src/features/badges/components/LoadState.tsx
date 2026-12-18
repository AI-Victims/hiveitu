import { ActivityIndicator, Pressable, Text, View } from "react-native";

import { theme } from "@/theme";

import { errorMessage } from "../errors";
import { shared } from "./styles";

/** Koleksiyon gelmeden önceki yükleniyor ve hata görünümü (ikisi de iki ekranda aynı). */
export function LoadState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  if (!error) {
    return (
      <View style={shared.center}>
        <ActivityIndicator color={theme.colors.primary} accessibilityLabel="Rozetler yükleniyor" />
      </View>
    );
  }
  return (
    <View style={shared.center}>
      <Text style={shared.errorText} accessibilityRole="alert">
        {errorMessage(error)}
      </Text>
      <Pressable accessibilityRole="button" style={shared.secondaryButton} onPress={onRetry}>
        <Text style={shared.secondaryButtonText}>Tekrar dene</Text>
      </Pressable>
    </View>
  );
}
