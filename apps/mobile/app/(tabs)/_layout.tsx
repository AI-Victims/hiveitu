import MaterialIcons from "@expo/vector-icons/MaterialIcons";
import { Tabs } from "expo-router";

import { useUnreadCount } from "@/features/notifications";
import { theme } from "@/theme";

/** Sekme sırası, Türkçe başlıklar ve ikonlar. `name` = `app/(tabs)/` altındaki route dosyası. */
const TABS = [
  { name: "index", title: "Keşfet", icon: "explore" },
  { name: "listings", title: "İlanlar", icon: "campaign" },
  { name: "courses", title: "Dersler", icon: "school" },
  { name: "notifications", title: "Bildirimler", icon: "notifications" },
  { name: "profile", title: "Profil", icon: "person" },
] as const;

const BADGE_MAX = 99;

/**
 * Sekme yapısı (HOT). İkonlar ekran okuyucudan gizlenir; sekme yalnızca başlığıyla okunur.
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
      {TABS.map(({ name, title, icon }) => {
        const badged = name === "notifications" && unreadCount > 0;
        return (
          <Tabs.Screen
            key={name}
            name={name}
            options={{
              title,
              tabBarIcon: ({ color, size }) => (
                <MaterialIcons
                  name={icon}
                  style={{ color }}
                  size={size}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                />
              ),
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
