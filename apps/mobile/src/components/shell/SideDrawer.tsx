import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { router, usePathname, type Href } from "expo-router";
import { useEffect, useMemo, useState, type ComponentProps } from "react";
import {
  Alert,
  Animated,
  BackHandler,
  PanResponder,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useSignOut } from "@/features/auth";
import { useMe, useProfile } from "@/features/profile";
import { createStyles, useTheme } from "@/theme";

import { Avatar } from "../Avatar";
import { useCurrentCourseSection } from "./currentCourseSection";
import { useShell } from "./ShellContext";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

/**
 * Menünün ana bağlantıları; web'deki sol menüyle aynı sıra (#370). Mobilde sayfası olmayanlar
 * (Topluluklar, Dilekçeler) ve "Hesabım" yoktur. `section`, Dersler sekmesindeki bölümü seçer.
 */
export const DRAWER_LINKS: {
  label: string;
  icon: IconName;
  pathname:
    | "/"
    | "/courses"
    | "/listings"
    | "/notifications"
    | "/profile"
    | "/profile/badges"
    | "/profile/check-in";
  section?: string;
}[] = [
  { label: "Etkinlikler", icon: "calendar-blank-outline", pathname: "/" },
  {
    label: "Ders Kataloğu",
    icon: "school-outline",
    pathname: "/courses",
    section: "catalog",
  },
  { label: "İlanlar", icon: "bullhorn-outline", pathname: "/listings" },
  { label: "Bildirimler", icon: "bell-outline", pathname: "/notifications" },
  {
    label: "Çalışma Grupları",
    icon: "account-group-outline",
    pathname: "/courses",
    section: "study-groups",
  },
  {
    label: "Slayt Asistanı",
    icon: "creation-outline",
    pathname: "/courses",
    section: "slides",
  },
  { label: "Profil", icon: "account-outline", pathname: "/profile" },
  { label: "Rozetlerim", icon: "medal-outline", pathname: "/profile/badges" },
  {
    label: "Check-in",
    icon: "map-marker-check-outline",
    pathname: "/profile/check-in",
  },
];

type DrawerLink = (typeof DRAWER_LINKS)[number];

/** Bulunulan sayfa mı? İlanlar alt sayfaları da İlanlar sayılır. */
export function isActiveLink(
  link: DrawerLink,
  pathname: string,
  courseSection: string | null,
): boolean {
  if (link.section)
    return pathname === "/courses" && courseSection === link.section;
  if (link.pathname === "/listings") return pathname.startsWith("/listings");
  return pathname === link.pathname;
}

function hrefOf(link: DrawerLink): Href {
  // `t`: aynı bölüm tekrar istenebilsin diye her dokunuşta değişir.
  return link.section
    ? {
        pathname: link.pathname,
        params: { section: link.section, t: String(Date.now()) },
      }
    : link.pathname;
}

const MAX_WIDTH = 320;
const WIDTH_RATIO = 0.82;
/** Sol kenarda menüyü kaydırarak açmaya yarayan şeridin genişliği. */
const EDGE_WIDTH = 16;
const DURATION = 220;
/**
 * Kenar şeridi yalnızca sekmelerin kök ekranlarında var. İç sayfalarda (ilan detayı, yeni ilan,
 * profil sayfaları) geri düğmesinin ve satırların sol kenarına dokunmayı yutmasın, iOS'ta soldan
 * kaydırarak geri dönme hareketiyle çakışmasın.
 */
const EDGE_ROOTS = new Set(["/", "/courses", "/listings", "/notifications"]);

/** "ayse@itu.edu.tr" → "@ayse" */
export function handleOf(email: string | undefined): string {
  return email ? `@${email.split("@")[0]}` : "";
}

/**
 * X tarzı soldan açılan menü (#362). Üstte profil (baş harfli avatar, ad, @kullanıcı, rozet ve
 * topluluk sayısı), ortada bağlantılar, altta Görünüm ve Çıkış; en altta tema düğmesi.
 * Arka plana dokunmak, sola kaydırmak ya da Android geri tuşu menüyü kapatır. Kapalıyken sol
 * kenardan sağa kaydırmak menüyü açar (yalnızca sekmelerin kök ekranlarında).
 */
export function SideDrawer({
  open,
  onOpen,
  onClose,
}: {
  open: boolean;
  onOpen: () => void;
  onClose: () => void;
}) {
  const styles = useStyles();
  const theme = useTheme();
  const pathname = usePathname();
  const insets = useSafeAreaInsets();
  const { width: screenWidth } = useWindowDimensions();
  const width = Math.min(MAX_WIDTH, screenWidth * WIDTH_RATIO);

  // 0 = kapalı, 1 = açık. Kapanma animasyonu bitene kadar menü çizili kalır.
  const [progress] = useState(() => new Animated.Value(0));
  const [mounted, setMounted] = useState(open);
  // Açılınca hemen çizilir (render sırasında türetilen durum); kapanınca animasyon bitince kalkar.
  if (open && !mounted) setMounted(true);

  useEffect(() => {
    Animated.timing(progress, {
      toValue: open ? 1 : 0,
      duration: DURATION,
      useNativeDriver: true,
    }).start(({ finished }) => {
      if (finished && !open) setMounted(false);
    });
  }, [open, progress]);

  useEffect(() => {
    if (!open) return;
    const sub = BackHandler.addEventListener("hardwareBackPress", () => {
      onClose();
      return true;
    });
    return () => sub.remove();
  }, [open, onClose]);

  // Açıkken sola sürükleme menüyü takip eder; yarıdan fazla ya da hızlı kaydırılırsa kapanır.
  const closePan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_e, g) => g.dx < -10 && Math.abs(g.dx) > Math.abs(g.dy),
        onPanResponderMove: (_e, g) => progress.setValue(Math.max(0, Math.min(1, 1 + g.dx / width))),
        onPanResponderRelease: (_e, g) => {
          if (g.dx < -width / 2 || g.vx < -0.5) {
            onClose();
          } else {
            Animated.timing(progress, { toValue: 1, duration: DURATION, useNativeDriver: true }).start();
          }
        },
      }),
    [progress, width, onClose],
  );

  const openPan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_e, g) => g.dx > 10 && Math.abs(g.dx) > Math.abs(g.dy),
        onPanResponderGrant: () => setMounted(true),
        onPanResponderMove: (_e, g) => progress.setValue(Math.max(0, Math.min(1, g.dx / width))),
        onPanResponderRelease: (_e, g) => {
          if (g.dx > width / 3 || g.vx > 0.5) {
            onOpen();
          } else {
            Animated.timing(progress, { toValue: 0, duration: DURATION, useNativeDriver: true }).start(
              () => setMounted(false),
            );
          }
        },
      }),
    [progress, width, onOpen],
  );

  if (!mounted) {
    if (!EDGE_ROOTS.has(pathname)) return null;
    return (
      <View
        testID="drawer-edge"
        style={[styles.edge, { width: EDGE_WIDTH }]}
        {...openPan.panHandlers}
      />
    );
  }

  const translateX = progress.interpolate({ inputRange: [0, 1], outputRange: [-width, 0] });
  const scrimOpacity = progress.interpolate({
    inputRange: [0, 1],
    outputRange: [0, theme.scrimOpacity],
  });

  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="box-none">
      <Animated.View style={[StyleSheet.absoluteFill, styles.scrim, { opacity: scrimOpacity }]}>
        <Pressable
          style={StyleSheet.absoluteFill}
          accessibilityRole="button"
          accessibilityLabel="Menüyü kapat"
          onPress={onClose}
        />
      </Animated.View>
      <Animated.View
        testID="side-drawer"
        style={[
          styles.panel,
          { width, paddingTop: insets.top, paddingBottom: insets.bottom, transform: [{ translateX }] },
        ]}
        accessibilityViewIsModal
        // VoiceOver'da iki parmakla "Z" hareketi menüyü kapatır.
        onAccessibilityEscape={onClose}
        {...closePan.panHandlers}
      >
        <DrawerContent onClose={onClose} />
      </Animated.View>
    </View>
  );
}

function DrawerContent({ onClose }: { onClose: () => void }) {
  const styles = useStyles();
  const theme = useTheme();
  const me = useMe();
  const profile = useProfile(me.data?.id);
  const signOut = useSignOut();
  const { openAppearance } = useShell();
  const pathname = usePathname();
  const courseSection = useCurrentCourseSection();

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

  const badgeCount = profile.data?.badges.length;
  const communityCount = profile.data?.communities.length;

  return (
    <View style={styles.content}>
      <View style={styles.identity}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Profilime git"
          onPress={() => go("/profile")}
          style={styles.avatarButton}
        >
          <Avatar name={me.data?.full_name} size={48} />
        </Pressable>
        <Text style={styles.name} numberOfLines={1}>
          {me.data?.full_name ?? " "}
        </Text>
        <Text style={styles.handle} numberOfLines={1}>
          {handleOf(me.data?.email)}
        </Text>
        {badgeCount !== undefined && communityCount !== undefined ? (
          <View style={styles.stats}>
            <Text style={styles.stat}>
              <Text style={styles.statValue}>{badgeCount}</Text> Rozet
            </Text>
            <Text style={styles.stat}>
              <Text style={styles.statValue}>{communityCount}</Text> Topluluk
            </Text>
          </View>
        ) : null}
      </View>

      <View style={styles.divider} />

      <ScrollView style={styles.links} showsVerticalScrollIndicator={false}>
        {DRAWER_LINKS.map((link) => {
          const active = isActiveLink(link, pathname, courseSection);
          return (
            <Pressable
              key={link.label}
              style={styles.link}
              accessibilityRole="link"
              accessibilityLabel={link.label}
              accessibilityState={{ selected: active }}
              onPress={() => go(hrefOf(link))}
            >
              <MaterialCommunityIcons
                name={link.icon}
                size={26}
                style={{ color: theme.colors.textPrimary }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
              <Text style={[styles.linkText, active && styles.linkTextActive]}>
                {link.label}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>

      <View style={styles.divider} />

      <Pressable
        style={styles.smallLink}
        accessibilityRole="button"
        accessibilityLabel="Görünüm"
        onPress={openAppearance}
      >
        <MaterialCommunityIcons
          name="theme-light-dark"
          size={22}
          style={{ color: theme.colors.textPrimary }}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
        <Text style={styles.smallLinkText}>Görünüm</Text>
      </Pressable>
      <Pressable
        style={styles.smallLink}
        accessibilityRole="button"
        accessibilityLabel="Çıkış yap"
        onPress={confirmSignOut}
      >
        <MaterialCommunityIcons
          name="logout"
          size={22}
          style={{ color: theme.colors.error }}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
        <Text style={[styles.smallLinkText, styles.signOutText]}>
          Çıkış yap
        </Text>
      </Pressable>

      <View style={styles.spacer} />
      <Pressable
        style={styles.themeButton}
        accessibilityRole="button"
        accessibilityLabel="Tema seç"
        onPress={openAppearance}
      >
        <MaterialCommunityIcons
          name="weather-night"
          size={24}
          style={{ color: theme.colors.textPrimary }}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </Pressable>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    edge: {
      position: "absolute",
      left: 0,
      top: 0,
      bottom: 0,
    },
    scrim: {
      backgroundColor: theme.colors.scrim,
    },
    panel: {
      position: "absolute",
      left: 0,
      top: 0,
      bottom: 0,
      backgroundColor: theme.colors.background,
      borderRightWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
    },
    content: {
      flex: 1,
      paddingHorizontal: theme.spacing[5],
    },
    identity: {
      paddingTop: theme.spacing[4],
      paddingBottom: theme.spacing[3],
      gap: theme.spacing[1],
    },
    avatarButton: {
      alignSelf: "flex-start",
      minWidth: theme.minTouchTarget,
      minHeight: theme.minTouchTarget,
      justifyContent: "center",
      marginBottom: theme.spacing[2],
    },
    name: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
    handle: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
    },
    stats: {
      flexDirection: "row",
      gap: theme.spacing[4],
      marginTop: theme.spacing[2],
    },
    stat: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    statValue: {
      color: theme.colors.textPrimary,
      fontWeight: theme.fontWeight.bold,
    },
    divider: {
      height: StyleSheet.hairlineWidth,
      backgroundColor: theme.colors.border,
      marginVertical: theme.spacing[2],
    },
    link: {
      minHeight: theme.minTouchTarget + theme.spacing[3],
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[5],
    },
    links: {
      flexGrow: 0,
      flexShrink: 1,
    },
    linkText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.regular,
    },
    linkTextActive: {
      fontWeight: theme.fontWeight.bold,
    },
    signOutText: {
      color: theme.colors.error,
    },
    smallLink: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
    },
    smallLinkText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    spacer: { flex: 1 },
    themeButton: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      justifyContent: "center",
      marginBottom: theme.spacing[2],
    },
  }),
);
