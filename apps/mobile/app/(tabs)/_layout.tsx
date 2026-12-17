import { Tabs } from "expo-router";

import { theme } from "@/theme";

/** Sekme sırası ve Türkçe başlıklar. `name` = `app/(tabs)/` altındaki route dosyası. */
const TABS = [
  { name: "index", title: "Keşfet" },
  { name: "listings", title: "İlanlar" },
  { name: "courses", title: "Dersler" },
  { name: "notifications", title: "Bildirimler" },
  { name: "profile", title: "Profil" },
] as const;

/**
 * Sekme yapısı (HOT). İkonlar ve başlık stilleri ayrı PR'da (M-02) eklenecek.
 * Erişilebilirlik etiketi açıkça başlığa eşitlenir; yoksa iOS'ta İngilizce
 * "Keşfet, tab, 1 of 5" okunur.
 */
export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.textSecondary,
        tabBarStyle: { minHeight: theme.minTouchTarget, backgroundColor: theme.colors.surface },
      }}
    >
      {TABS.map(({ name, title }) => (
        <Tabs.Screen key={name} name={name} options={{ title, tabBarAccessibilityLabel: title }} />
      ))}
    </Tabs>
  );
}
