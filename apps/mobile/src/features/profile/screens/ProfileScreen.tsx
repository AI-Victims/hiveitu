import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { useQueryClient } from "@tanstack/react-query";
import { router, useFocusEffect } from "expo-router";
import { useCallback, useRef, useState, type ReactNode } from "react";
import {
  ActivityIndicator,
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { useSignOut } from "@/features/auth";
import { createStyles, useTheme } from "@/theme";

import { profileKeys, useHideLocationBadges, useMe, useProfile, type Profile } from "../api";
import { errorMessage } from "../errors";
import { badgeDetail, listingDetail } from "../format";

/** Kendi profilim: rozetler, topluluklar, aktif ilanlar ve konum rozeti gizleme ayarı. */
export default function ProfileScreen() {
  const theme = useTheme();
  const styles = useStyles();
  const queryClient = useQueryClient();
  const me = useMe();
  const profile = useProfile(me.data?.id);
  const hideBadges = useHideLocationBadges(me.data?.id);
  const [refreshing, setRefreshing] = useState(false);
  const signOut = useSignOut();
  const [signingOut, setSigningOut] = useState(false);
  const signingOutRef = useRef(false);

  // Onaydan sonra çıkış yapılır. `useSignOut` bekleme durumu vermez; çift basışı bu durum engeller.
  // Durum güncellemesi bir sonraki karede görünür; aynı karedeki ikinci basışı ref kilidi keser.
  const busyRef = useRef(false);
  const confirmSignOut = useCallback(() => {
    if (busyRef.current) return;
    busyRef.current = true;
    Alert.alert("Çıkış yap", "Çıkış yapmak istediğinize emin misiniz?", [
      {
        text: "Vazgeç",
        style: "cancel",
        onPress: () => {
          busyRef.current = false;
        },
      },
      {
        text: "Çıkış yap",
        style: "destructive",
        onPress: () => {
          if (signingOutRef.current) return;
          signingOutRef.current = true;
          setSigningOut(true);
          // Yerel oturum `useSignOut` içinde kapanır; reddedilen Promise yakalanmadan kalmasın.
          void signOut()
            .catch(() => undefined)
            .finally(() => {
              signingOutRef.current = false;
              busyRef.current = false;
              setSigningOut(false);
            });
        },
      },
    ]);
  }, [signOut]);

  const signOutButton = (
    <Pressable
      style={[styles.button, signingOut && styles.buttonDisabled]}
      accessibilityRole="button"
      accessibilityLabel="Çıkış yap"
      accessibilityState={{ disabled: signingOut, busy: signingOut }}
      disabled={signingOut}
      onPress={confirmSignOut}
    >
      <Text style={styles.buttonText}>Çıkış yap</Text>
    </Pressable>
  );

  // Profil, yeni gelen kimlikle yenilenir. `profile.refetch` sorgunun `enabled: false` durumunu
  // dikkate almaz: kimlik yokken çağrılırsa `/profiles/undefined` isteği gider. Profil sorgusu
  // henüz yoksa `refetchQueries` bir şey yapmaz; kimlik gelince sorgu kendiliğinden başlar.
  const { refetch: refetchMe } = me;
  const reload = useCallback(async () => {
    const result = await refetchMe();
    if (result.data) {
      await queryClient.refetchQueries({
        queryKey: profileKeys.profile(result.data.id),
        exact: true,
      });
    }
  }, [refetchMe, queryClient]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await reload();
    } finally {
      setRefreshing(false);
    }
  }, [reload]);

  // Sekmeye dönünce yenile: yeni rozet ya da topluluk aşağı çekmeden görünsün. İlk açılışta
  // sorgular zaten çalışır.
  const firstFocus = useRef(true);
  useFocusEffect(
    useCallback(() => {
      if (firstFocus.current) {
        firstFocus.current = false;
        return;
      }
      void reload();
    }, [reload]),
  );

  const error = me.error ?? profile.error;
  if (error && !profile.data) {
    return (
      <SafeAreaView style={styles.center} edges={[]}>
        <Text style={styles.errorText} accessibilityRole="alert">
          {errorMessage(error)}
        </Text>
        <Pressable
          style={styles.button}
          accessibilityRole="button"
          accessibilityLabel="Tekrar dene"
          onPress={() => void onRefresh()}
        >
          <Text style={styles.buttonText}>Tekrar dene</Text>
        </Pressable>
        {signOutButton}
      </SafeAreaView>
    );
  }

  if (!profile.data || !me.data) {
    return (
      <SafeAreaView style={styles.center} edges={[]}>
        <ActivityIndicator color={theme.colors.primary} accessibilityLabel="Profil yükleniyor" />
      </SafeAreaView>
    );
  }

  const data: Profile = profile.data;

  return (
    <SafeAreaView style={styles.container} edges={[]}>
      <ScrollView
        testID="profile-scroll"
        contentContainerStyle={styles.content}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
      >
        {error ? (
          // Eski profil görünmeye devam eder; kullanıcı güncel sanmasın.
          <Text style={styles.errorText} accessibilityRole="alert">
            {`Profil güncellenemedi. ${errorMessage(error)}`}
          </Text>
        ) : null}
        <View style={styles.identity}>
          <Text style={styles.name} accessibilityRole="header">
            {data.full_name}
          </Text>
          <Text style={styles.secondary}>{me.data.email}</Text>
        </View>

        {hideBadges.error ? (
          <Text style={styles.errorText} accessibilityRole="alert">
            {errorMessage(hideBadges.error)}
          </Text>
        ) : null}

        <Section
          testID="profile-badges"
          title={`Rozetler (${data.badges.length})`}
          action={
            <VisibilityChip
              hidden={data.hide_location_badges}
              disabled={hideBadges.isPending}
              onToggle={(value) => hideBadges.mutate(value)}
            />
          }
          empty="Henüz rozet kazanmadınız."
          footer={
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Rozetlerim ve check-in"
              style={styles.button}
              onPress={() => router.push("/profile/badges")}
            >
              <Text style={styles.buttonText}>Rozetlerim ve check-in</Text>
            </Pressable>
          }
        >
          {data.badges.map((badge) => (
            <Item
              key={`${badge.kind}-${badge.location_id ?? badge.threshold ?? badge.name}`}
              title={badge.name}
              detail={badgeDetail(badge)}
            />
          ))}
        </Section>

        <Section
          testID="profile-communities"
          title={`Topluluklar (${data.communities.length})`}
          empty="Henüz bir topluluğa üye değilsiniz."
        >
          {data.communities.map((community) => (
            <Item key={community.id} title={`${community.code} · ${community.name}`} />
          ))}
        </Section>

        <Section
          testID="profile-listings"
          title={`Aktif ilanlar (${data.active_listings.length})`}
          empty="Aktif ilanınız yok."
        >
          {data.active_listings.map((listing) => (
            <Item
              key={listing.id}
              title={listing.title}
              detail={listingDetail(listing)}
              trailing={`${listing.participant_count}/${listing.capacity} katılımcı`}
            />
          ))}
        </Section>

        {signOutButton}
      </ScrollView>
    </SafeAreaView>
  );
}

function Section({
  testID,
  title,
  empty,
  footer,
  action,
  children,
}: {
  testID: string;
  title: string;
  empty: string;
  footer?: ReactNode;
  /** Başlığın sağında küçük bir düğme (ör. rozet görünürlüğü). */
  action?: ReactNode;
  children: ReactNode[];
}) {
  const styles = useStyles();
  return (
    <View testID={testID} style={styles.section}>
      <View style={styles.sectionHeader}>
        <Text style={styles.sectionTitle} accessibilityRole="header">
          {title}
        </Text>
        {action}
      </View>
      {children.length > 0 ? children : <Text style={styles.secondary}>{empty}</Text>}
      {footer}
    </View>
  );
}

/**
 * Konum rozetlerinin görünürlüğü (#373): göz ikonlu küçük düğme. "Herkese açık" ↔ "Yalnızca sen".
 * Ekran okuyucu için anahtar (switch) olarak davranır; açıkken rozetler gizlidir.
 */
function VisibilityChip({
  hidden,
  disabled,
  onToggle,
}: {
  hidden: boolean;
  disabled: boolean;
  onToggle: (hidden: boolean) => void;
}) {
  const styles = useStyles();
  const theme = useTheme();
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityLabel="Konum rozetlerimi gizle"
      accessibilityHint={
        hidden
          ? "Konum rozetlerinizi yalnızca siz görüyorsunuz."
          : "Profilinize bakan herkes konum rozetlerinizi görebilir."
      }
      accessibilityState={{ checked: hidden, disabled }}
      disabled={disabled}
      onPress={() => onToggle(!hidden)}
      hitSlop={8}
      style={({ pressed }) => [styles.chip, pressed && styles.chipPressed]}
    >
      <MaterialCommunityIcons
        name={hidden ? "eye-off-outline" : "eye-outline"}
        size={16}
        style={{ color: theme.colors.textSecondary }}
        accessibilityElementsHidden
        importantForAccessibility="no"
      />
      <Text style={styles.chipText}>{hidden ? "Yalnızca sen" : "Herkese açık"}</Text>
    </Pressable>
  );
}

function Item({ title, detail, trailing }: { title: string; detail?: string; trailing?: string }) {
  const styles = useStyles();
  return (
    <View style={styles.item}>
      <Text style={styles.itemTitle}>{title}</Text>
      {detail ? <Text style={styles.secondary}>{detail}</Text> : null}
      {trailing ? <Text style={styles.secondary}>{trailing}</Text> : null}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    container: { flex: 1, backgroundColor: theme.colors.background },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[3],
      padding: theme.spacing[4],
      backgroundColor: theme.colors.background,
    },
    content: { padding: theme.spacing[4], gap: theme.spacing[5] },
    identity: { gap: theme.spacing[1] },
    name: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.xl,
      fontWeight: theme.fontWeight.bold,
    },
    secondary: { color: theme.colors.textSecondary, fontSize: theme.fontSize.sm },
    section: { gap: theme.spacing[2] },
    sectionHeader: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: theme.spacing[2],
    },
    chip: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[1],
      paddingHorizontal: theme.spacing[3],
      paddingVertical: theme.spacing[1],
      borderRadius: 999,
      borderWidth: 1,
      borderColor: theme.colors.border,
    },
    chipPressed: { opacity: 0.6 },
    chipText: { color: theme.colors.textSecondary, fontSize: theme.fontSize.sm },
    sectionTitle: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.semibold,
    },
    item: {
      gap: theme.spacing[1],
      paddingVertical: theme.spacing[2],
      borderBottomWidth: 1,
      borderBottomColor: theme.colors.border,
    },
    itemTitle: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    errorText: { color: theme.colors.error, fontSize: theme.fontSize.md, textAlign: "center" },
    button: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.primary,
    },
    buttonDisabled: { opacity: 0.5 },
    buttonText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
  }),
);
