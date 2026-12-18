import { Stack } from "expo-router";

import { theme } from "@/theme";

/**
 * Rozetlere ya da check-in'e doğrudan açılınca yığının altında profil olsun; geri tuşu profile döner.
 * https://docs.expo.dev/router/advanced/router-settings/
 */
export const unstable_settings = { initialRouteName: "index" };

/** Profil sekmesinin içindeki yığın: profil, Rozetlerim ve check-in. Profil kendi başlığını çizer. */
export default function ProfileLayout() {
  return (
    <Stack
      screenOptions={{
        headerTintColor: theme.colors.primary,
        headerStyle: { backgroundColor: theme.colors.surface },
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="index" options={{ headerShown: false }} />
      <Stack.Screen name="badges" options={{ title: "Rozetlerim", headerBackTitle: "Profil" }} />
      <Stack.Screen name="check-in" options={{ title: "Check-in", headerBackTitle: "Geri" }} />
    </Stack>
  );
}
