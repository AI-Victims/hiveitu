import { Stack } from "expo-router";

import { AppHeader } from "@/components/AppHeader";
import { useTheme } from "@/theme";

/**
 * Detaya doğrudan açılınca (bildirim, profil) yığının altında liste olsun; geri tuşu listeye döner.
 * https://docs.expo.dev/router/advanced/router-settings/
 */
export const unstable_settings = { initialRouteName: "index" };

/** İlanlar sekmesinin içindeki yığın: liste, detay ve yeni ilan. Listenin üstünde X tarzı üst çubuk (#362) durur. */
export default function ListingsLayout() {
  const theme = useTheme();
  return (
    <Stack
      screenOptions={{
        headerTintColor: theme.colors.primary,
        headerStyle: { backgroundColor: theme.colors.background },
        headerTitleStyle: { color: theme.colors.textPrimary },
        headerShadowVisible: false,
        headerBackTitle: "İlanlar",
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="index" options={{ header: () => <AppHeader title="İlanlar" /> }} />
    </Stack>
  );
}
