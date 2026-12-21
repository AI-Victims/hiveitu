import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { router, usePathname, type Href } from "expo-router";
import {
  Alert,
  Linking,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useSignOut } from "@/features/auth";
import { useMe, useProfile } from "@/features/profile";
import { createStyles, useTheme } from "@/theme";

import { Avatar } from "../Avatar";
import { AppearanceControls } from "./AppearanceControls";
import { useCurrentCourseSection } from "./currentCourseSection";
import { DRAWER_LINKS, handleOf } from "./SideDrawer";

type DrawerLink = (typeof DRAWER_LINKS)[number];

function targetOf(link: DrawerLink): Href {
  return link.section
    ? {
        pathname: link.pathname,
        params: { section: link.section, t: String(Date.now()) },
      }
    : link.pathname;
}

function activeOf(link: DrawerLink, pathname: string, courseSection: string | null): boolean {
  if (link.section) return pathname === "/courses" && courseSection === link.section;
  if (link.pathname === "/listings") return pathname.startsWith("/listings");
  return pathname === link.pathname;
}

/**
 * Sağ üstteki hızlı geçiş bottom sheet'i: bölümlere tek dokunuş, paylaşılan görünüm
 * kontrolleri, cihaz erişilebilirlik ayarları ve profil/ayarlar kısayolu.
 */
export function QuickAccessSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const courseSection = useCurrentCourseSection();
  const me = useMe();
  const profile = useProfile(me.data?.id);
  const signOut = useSignOut();

  const go = (href: Href) => {
    onClose();
    router.navigate(href);
  };

  const confirmSignOut = () => {
    Alert.alert("Çıkış yap", "Çıkış yapmak istediğinize emin misiniz?", [
      { text: "Vazgeç", style: "cancel" },
      {
        text: "Çıkış yap",
        style: "destructive",
        onPress: () => {
          onClose();
          void signOut().catch(() => undefined);
        },
      },
    ]);
  };

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <Pressable
          style={[StyleSheet.absoluteFill, styles.scrim]}
          accessibilityRole="button"
          accessibilityLabel="Hızlı geçiş menüsünü dışarıdan kapat"
          onPress={onClose}
        />
        <View
          testID="quick-access-sheet"
          style={[styles.sheet, { paddingBottom: insets.bottom + theme.spacing[3] }]}
          accessibilityViewIsModal
        >
          <View style={styles.header}>
            <Text style={styles.title} accessibilityRole="header">
              Hızlı geçiş
            </Text>
            <Pressable
              style={styles.closeButton}
              accessibilityRole="button"
              accessibilityLabel="Hızlı geçiş menüsünü kapat"
              onPress={onClose}
              hitSlop={4}
            >
              <MaterialCommunityIcons
                name="close"
                size={24}
                style={{ color: theme.colors.textPrimary }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
            </Pressable>
          </View>

          <ScrollView
            style={styles.scroll}
            contentContainerStyle={styles.content}
            showsVerticalScrollIndicator={false}
          >
            {me.data ? (
              <View style={styles.profile}>
                <Avatar name={me.data.full_name} size={44} />
                <View style={styles.profileText}>
                  <Text style={styles.profileName} numberOfLines={1}>
                    {me.data.full_name}
                  </Text>
                  <Text style={styles.profileHandle} numberOfLines={1}>
                    {handleOf(me.data.email)}
                  </Text>
                  {profile.data ? (
                    <View
                      style={styles.stats}
                      accessible
                      accessibilityLabel={`${profile.data.badges.length} rozet, ${profile.data.communities.length} topluluk`}
                    >
                      <Text style={styles.stat}>
                        <Text style={styles.statValue}>{profile.data.badges.length}</Text> Rozet
                      </Text>
                      <Text style={styles.stat}>
                        <Text style={styles.statValue}>{profile.data.communities.length}</Text>{" "}
                        Topluluk
                      </Text>
                    </View>
                  ) : null}
                </View>
              </View>
            ) : null}

            <Text style={styles.sectionTitle}>Bölümler</Text>
            {DRAWER_LINKS.map((link) => {
              const active = activeOf(link, pathname, courseSection);
              const color = active ? theme.colors.primary : theme.colors.textPrimary;
              return (
                <Pressable
                  key={link.label}
                  style={[styles.link, active && styles.linkActive]}
                  accessibilityRole="link"
                  accessibilityLabel={link.label}
                  accessibilityState={{ selected: active }}
                  onPress={() => go(targetOf(link))}
                >
                  <MaterialCommunityIcons
                    name={link.icon}
                    size={22}
                    style={{ color }}
                    accessibilityElementsHidden
                    importantForAccessibility="no"
                  />
                  <Text
                    style={[
                      styles.linkText,
                      active && styles.linkTextActive,
                      active && { color: theme.colors.primary },
                    ]}
                  >
                    {link.label}
                  </Text>
                </Pressable>
              );
            })}

            <View style={styles.divider} />
            <Text style={styles.sectionTitle}>Görünüm</Text>
            <AppearanceControls />

            <View style={styles.divider} />
            <Text style={styles.sectionTitle}>Erişilebilirlik</Text>
            <Pressable
              style={styles.rowButton}
              accessibilityRole="button"
              accessibilityLabel="Cihaz erişilebilirlik ayarları"
              onPress={() => void Linking.openSettings()}
            >
              <MaterialCommunityIcons
                name="wheelchair-accessibility"
                size={22}
                style={{ color: theme.colors.textPrimary }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
              <View style={styles.rowText}>
                <Text style={styles.rowTitle}>Yazı boyutu ve kontrast</Text>
                <Text style={styles.rowHint}>Cihaz erişilebilirlik ayarlarını aç</Text>
              </View>
            </Pressable>

            <Pressable
              style={styles.settingsButton}
              accessibilityRole="button"
              accessibilityLabel="Tüm ayarlar"
              onPress={() => go("/profile")}
            >
              <MaterialCommunityIcons
                name="cog-outline"
                size={20}
                style={{ color: theme.colors.primary }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
              <Text style={styles.settingsText}>Tüm ayarlar</Text>
            </Pressable>
            <Pressable
              style={styles.signOutButton}
              accessibilityRole="button"
              accessibilityLabel="Çıkış yap"
              onPress={confirmSignOut}
            >
              <MaterialCommunityIcons
                name="logout"
                size={20}
                style={{ color: theme.colors.error }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
              <Text style={styles.signOutText}>Çıkış yap</Text>
            </Pressable>
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    backdrop: {
      flex: 1,
      justifyContent: "flex-end",
    },
    scrim: {
      backgroundColor: theme.colors.scrim,
      opacity: theme.scrimOpacity,
    },
    sheet: {
      maxHeight: "88%",
      backgroundColor: theme.colors.background,
      borderTopLeftRadius: theme.spacing[5],
      borderTopRightRadius: theme.spacing[5],
      borderTopWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
      paddingHorizontal: theme.spacing[4],
    },
    header: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      paddingTop: theme.spacing[2],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
    closeButton: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
    },
    scroll: {
      flexGrow: 0,
    },
    content: {
      paddingBottom: theme.spacing[2],
    },
    profile: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      paddingBottom: theme.spacing[3],
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
    },
    profileText: {
      flex: 1,
      minWidth: 0,
    },
    profileName: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
    profileHandle: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
    },
    stats: {
      flexDirection: "row",
      gap: theme.spacing[3],
      marginTop: theme.spacing[1],
    },
    stat: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    statValue: {
      color: theme.colors.textPrimary,
      fontWeight: theme.fontWeight.bold,
    },
    sectionTitle: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
      marginTop: theme.spacing[2],
      marginBottom: theme.spacing[1],
    },
    link: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      borderRadius: theme.spacing[3],
      paddingHorizontal: theme.spacing[2],
      marginBottom: 2,
    },
    linkActive: {
      backgroundColor: theme.colors.surfaceElevated,
    },
    linkText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    linkTextActive: {
      fontWeight: theme.fontWeight.bold,
    },
    divider: {
      height: StyleSheet.hairlineWidth,
      backgroundColor: theme.colors.border,
      marginVertical: theme.spacing[2],
    },
    rowButton: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      paddingVertical: theme.spacing[1],
    },
    rowText: {
      flex: 1,
    },
    rowTitle: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    rowHint: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    settingsButton: {
      minHeight: theme.minTouchTarget,
      marginTop: theme.spacing[2],
      borderRadius: theme.minTouchTarget / 2,
      borderWidth: 2,
      borderColor: theme.colors.primary,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[2],
    },
    settingsText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
    signOutButton: {
      minHeight: theme.minTouchTarget,
      marginTop: theme.spacing[1],
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[2],
    },
    signOutText: {
      color: theme.colors.error,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
  }),
);
