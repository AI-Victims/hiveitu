import { Stack } from "expo-router";

import { AppHeader } from "@/components/AppHeader";
import { useTheme } from "@/theme";

/**
 * Rozetlere ya da check-in'e doğrudan açılınca yığının altında profil olsun; geri tuşu profile döner.
 * https://docs.expo.dev/router/advanced/router-settings/
 */
export const unstable_settings = { initialRouteName: "index" };

/** Profil sekmesinin içindeki yığın: profil, Rozetlerim ve check-in. Profilin üstünde X tarzı üst çubuk (#362) durur. */
export default function ProfileLayout() {
  const theme = useTheme();
  return (
    <Stack
      screenOptions={{
        headerTintColor: theme.colors.primary,
        headerStyle: { backgroundColor: theme.colors.background },
        headerTitleStyle: { color: theme.colors.textPrimary },
        headerShadowVisible: false,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="index" options={{ header: () => <AppHeader title="Profil" /> }} />
      <Stack.Screen name="badges" options={{ title: "Rozetlerim", headerBackTitle: "Profil" }} />
      <Stack.Screen name="check-in" options={{ title: "Check-in", headerBackTitle: "Geri" }} />
    </Stack>
  );
}
