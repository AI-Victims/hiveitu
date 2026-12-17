import { Tabs } from "expo-router";

import { useUnreadCount } from "@/features/notifications";
import { theme } from "@/theme";

/** Sekme sırası ve Türkçe başlıklar. `name` = `app/(tabs)/` altındaki route dosyası. */
const TABS = [
  { name: "index", title: "Keşfet" },
  { name: "listings", title: "İlanlar" },
  { name: "courses", title: "Dersler" },
  { name: "notifications", title: "Bildirimler" },
  { name: "profile", title: "Profil" },
] as const;

const BADGE_MAX = 99;

/**
 * Sekme yapısı (HOT). İkonlar ve başlık stilleri ayrı PR'da (M-02) eklenecek.
 * Erişilebilirlik etiketi açıkça başlığa eşitlenir; yoksa iOS'ta İngilizce
 * "Keşfet, tab, 1 of 5" okunur.
 *
 * Bildirimler sekmesindeki rozet okunmamış sayısıdır (ADR-0009 §2: native kabuk sorar ve
 * gösterir). Bildirimler ekranıyla aynı sorgudur; ek istek yoktur, okundu işaretleyince güncellenir.
 */
export default function TabsLayout() {
  const unread = useUnreadCount();
  const unreadCount = unread.data ?? 0;

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.textSecondary,
        tabBarStyle: { minHeight: theme.minTouchTarget, backgroundColor: theme.colors.surface },
        tabBarBadgeStyle: {
          backgroundColor: theme.colors.error,
          color: theme.colors.primaryContrast,
        },
      }}
    >
      {TABS.map(({ name, title }) => {
        const badged = name === "notifications" && unreadCount > 0;
        return (
          <Tabs.Screen
            key={name}
            name={name}
            options={{
              title,
              tabBarAccessibilityLabel: badged ? `${title}, ${unreadCount} okunmamış` : title,
              tabBarBadge: badged
                ? unreadCount > BADGE_MAX
                  ? `${BADGE_MAX}+`
                  : unreadCount
                : undefined,
            }}
          />
        );
      })}
    </Tabs>
  );
}
