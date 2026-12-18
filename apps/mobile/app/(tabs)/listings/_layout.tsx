import { Stack } from "expo-router";

import { theme } from "@/theme";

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
