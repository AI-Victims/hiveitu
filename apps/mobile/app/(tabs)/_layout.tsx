import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { Tabs } from "expo-router";
import type { ComponentProps } from "react";

import { AppHeader } from "@/components/AppHeader";
import { ShellProvider } from "@/components/shell";
import { TabBarButton } from "@/components/TabBarButton";
import { useUnreadCount } from "@/features/notifications";
import { useTheme } from "@/theme";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

/**
 * Sekme sırası, Türkçe başlıklar ve ikonlar (#362, X tarzı). `name` = `app/(tabs)/` altındaki
 * route dosyası. Seçili sekmede dolu ikon ve tema vurgu rengi kullanılır; her ikonun altında
 * kısa Türkçe etiketi durur. Profil sekme çubuğunda değil, sağ üstteki hızlı geçiş panelindedir.
 */
const TABS: { name: string; title: string; icon: IconName; activeIcon: IconName }[] = [
  { name: "index", title: "Keşfet", icon: "compass-outline", activeIcon: "compass" },
  { name: "courses", title: "Dersler", icon: "school-outline", activeIcon: "school" },
  { name: "listings", title: "İlanlar", icon: "bullhorn-outline", activeIcon: "bullhorn" },
  { name: "notifications", title: "Bildirimler", icon: "bell-outline", activeIcon: "bell" },
];

/** Üst çubuğu kendi yığınında çizen sekmeler (iç sayfaların geri başlığı ile çakışmasın). */
const STACK_TABS = new Set(["listings", "profile"]);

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
  const theme = useTheme();
  const unread = useUnreadCount();
  const unreadCount = unread.data ?? 0;

  return (
    <ShellProvider>
      <Tabs
        screenOptions={({ route }) => ({
          headerShown: !STACK_TABS.has(route.name),
          header: ({ options }) => <AppHeader title={options.title ?? ""} />,
          tabBarShowLabel: true,
          tabBarLabelPosition: "below-icon",
          tabBarLabelStyle: { fontSize: 11, fontWeight: "600" },
          tabBarItemStyle: { minHeight: theme.minTouchTarget },
          // Sekmeler arası yumuşak geçiş ve dalga efekti olmayan düğme (#366).
          animation: "shift",
          tabBarButton: (props) => <TabBarButton {...props} />,
          tabBarActiveTintColor: theme.colors.primary,
          tabBarInactiveTintColor: theme.colors.textSecondary,
          tabBarStyle: {
            minHeight: theme.minTouchTarget + theme.spacing[4],
            backgroundColor: theme.colors.background,
            borderTopColor: theme.colors.border,
          },
          tabBarBadgeStyle: {
            backgroundColor: theme.colors.primary,
            color: theme.colors.primaryContrast,
          },
          sceneStyle: { backgroundColor: theme.colors.background },
        })}
      >
        {TABS.map(({ name, title, icon, activeIcon }) => {
          const badged = name === "notifications" && unreadCount > 0;
          return (
            <Tabs.Screen
              key={name}
              name={name}
              options={{
                title,
                tabBarIcon: ({ color, size, focused }) => (
                  <MaterialCommunityIcons
                    name={focused ? activeIcon : icon}
                    style={{ color }}
                    size={size + 2}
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
        {/* Profil yığını sekme çubuğunda görünmez; hızlı geçiş panelindeki Profil bağlantısından açılır. */}
        <Tabs.Screen name="profile" options={{ title: "Profil", href: null }} />
      </Tabs>
    </ShellProvider>
  );
}
