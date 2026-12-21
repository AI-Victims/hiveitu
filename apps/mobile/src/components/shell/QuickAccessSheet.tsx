import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { router, usePathname, type Href } from "expo-router";
import {
  Alert,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useSignOut } from "@/features/auth";
import { useMe, useProfile } from "@/features/profile";
import { createStyles, useTheme, useThemePreference } from "@/theme";

import { Avatar } from "../Avatar";
import { AppearanceControls } from "./AppearanceControls";
import { useCurrentCourseSection } from "./currentCourseSection";
import { handleOf, QUICK_ACCESS_LINKS, type QuickAccessLink } from "./quickAccessLinks";

function targetOf(link: QuickAccessLink): Href {
  return link.section
    ? {
        pathname: link.pathname,
        params: { section: link.section, t: String(Date.now()) },
      }
    : link.pathname;
}

function activeOf(link: QuickAccessLink, pathname: string, courseSection: string | null): boolean {
  if (link.section) return pathname === "/courses" && courseSection === link.section;
  if (link.pathname === "/listings") return pathname.startsWith("/listings");
  return pathname === link.pathname;
}

/**
 * Sağ üstteki hızlı geçiş bottom sheet'i: bölümlere tek dokunuş, paylaşılan görünüm
 * kontrolleri ve büyük metin tercihi. Profil, navigasyon listesinde tek kez görünür.
 */
export function QuickAccessSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const courseSection = useCurrentCourseSection();
  const { preference, setPreference } = useThemePreference();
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
            {QUICK_ACCESS_LINKS.map((link) => {
              const active = activeOf(link, pathname, courseSection);
              const iconColor = active ? theme.colors.primaryContrast : theme.colors.textSecondary;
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
                    style={{ color: iconColor }}
                    accessibilityElementsHidden
                    importantForAccessibility="no"
                  />
                  <Text
                    style={[
                      styles.linkText,
                      active && styles.linkTextActive,
                      { color: active ? theme.colors.primaryContrast : theme.colors.textPrimary },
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
            <View style={styles.rowButton}>
              <View style={styles.rowText}>
                <Text style={styles.rowTitle}>Büyük metin</Text>
                <Text style={styles.rowHint}>Uygulama içi metinleri büyüt</Text>
              </View>
              <Switch
                value={preference.largeText === true}
                onValueChange={(largeText) => setPreference({ ...preference, largeText })}
                accessibilityLabel="Büyük metin"
                trackColor={{ false: theme.colors.border, true: theme.colors.primary }}
                thumbColor={preference.largeText ? theme.colors.primaryContrast : theme.colors.surface}
                ios_backgroundColor={theme.colors.border}
              />
            </View>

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
      backgroundColor: theme.colors.primary,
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
