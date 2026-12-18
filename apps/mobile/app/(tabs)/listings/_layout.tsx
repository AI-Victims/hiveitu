import { Stack } from "expo-router";

import { theme } from "@/theme";

/**
 * Detaya doğrudan açılınca (bildirim, profil) yığının altında liste olsun; geri tuşu listeye döner.
 * https://docs.expo.dev/router/advanced/router-settings/
 */
export const unstable_settings = { initialRouteName: "index" };

/** İlanlar sekmesinin içindeki yığın: liste, detay ve yeni ilan. Liste kendi başlığını çizer. */
export default function ListingsLayout() {
  return (
    <Stack
      screenOptions={{
        headerTintColor: theme.colors.primary,
        headerStyle: { backgroundColor: theme.colors.surface },
        headerBackTitle: "İlanlar",
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="index" options={{ headerShown: false }} />
    </Stack>
  );
}
