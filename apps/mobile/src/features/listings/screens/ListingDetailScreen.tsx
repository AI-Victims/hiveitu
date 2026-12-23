import { Stack, useLocalSearchParams } from "expo-router";
import { useCallback, useRef, useState } from "react";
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

import { createStyles, useTheme } from "@/theme";

import { type Listing, useListing, useListingAction } from "../api";
import { ListingCover } from "../components/ListingCover";
import { useSharedStyles } from "../components/styles";
import { errorCode, errorMessage } from "../errors";
import { categoryLabel, formatListingTime, occupancyText } from "../form";

function parseId(value: string | string[] | undefined): number | null {
  const raw = Array.isArray(value) ? value[0] : value;
  return raw && /^\d+$/.test(raw) ? Number(raw) : null;
}

/** İlan detayı (T-07.3, FR-37): katıl, ayrıl ve açan kişi için iptal. */
export default function ListingDetailScreen() {
  const shared = useSharedStyles();
  const id = parseId(useLocalSearchParams<{ id: string }>().id);
  return (
    <>
      <Stack.Screen options={{ title: "İlan" }} />
      {id === null ? (
        <View style={shared.center}>
          <Text style={shared.errorText}>İlan bulunamadı.</Text>
        </View>
      ) : (
        <ListingDetail id={id} />
      )}
    </>
  );
}

function ListingDetail({ id }: { id: number }) {
  const shared = useSharedStyles();
  const theme = useTheme();
  const styles = useStyles();
  const listing = useListing(id);
  const action = useListingAction(id);
  const [actionError, setActionError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  // Aynı karedeki iki dokunuş iki istek göndermesin: `isPending` bir sonraki render'a kadar güncellenmez.
  const running = useRef(false);
  const { refetch } = listing;

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await refetch();
    } finally {
      setRefreshing(false);
    }
  }, [refetch]);

  if (listing.isPending) {
    return (
      <View style={shared.center}>
        <ActivityIndicator color={theme.colors.primary} accessibilityLabel="İlan yükleniyor" />
      </View>
    );
  }
  if (!listing.data) {
    const notFound = errorCode(listing.error) === "LISTING_NOT_FOUND";
    return (
      <View style={shared.center}>
        <Text style={shared.errorText} accessibilityRole="alert">
          {errorMessage(listing.error)}
        </Text>
        {notFound ? null : (
          <Pressable
            style={shared.secondaryButton}
            accessibilityRole="button"
            accessibilityLabel="Tekrar dene"
            onPress={() => void refetch()}
          >
            <Text style={shared.secondaryButtonText}>Tekrar dene</Text>
          </Pressable>
        )}
      </View>
    );
  }

  const run = (kind: "join" | "leave" | "cancel") => {
    if (running.current) return;
    running.current = true;
    setActionError(null);
    action.mutate(kind, {
      onError: (error) => setActionError(errorMessage(error)),
      onSettled: () => {
        running.current = false;
      },
    });
  };

  const confirmCancel = () => {
    Alert.alert(
      "İlanı iptal et",
      "İlan iptal edilince kimse katılamaz ve katılımcılara bildirim gider. Bu işlem geri alınamaz.",
      [
        { text: "Vazgeç", style: "cancel" },
        { text: "İptal et", style: "destructive", onPress: () => run("cancel") },
      ],
    );
  };

  const now = new Date();
  return (
    <ScrollView
      testID="listing-detail"
      style={shared.container}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
    >
      <ListingBody listing={listing.data} now={now} />
      {actionError ? (
        <Text style={shared.errorText} accessibilityRole="alert">
          {actionError}
        </Text>
      ) : null}
      <Actions
        listing={listing.data}
        now={now}
        pending={action.isPending}
        onRun={run}
        onCancel={confirmCancel}
      />
      {!listing.data.is_removed ? <Participants listing={listing.data} /> : null}
    </ScrollView>
  );
}

function ListingBody({ listing, now }: { listing: Listing; now: Date }) {
  const shared = useSharedStyles();
  const styles = useStyles();
  if (listing.is_removed) {
    return (
      <Text style={shared.infoText} accessibilityRole="alert">
        Bu ilan bir moderatör tarafından kaldırıldı.
      </Text>
    );
  }
  return (
    <View style={styles.body}>
      <ListingCover category={listing.category} dimmed={listing.status === "cancelled"} style={styles.cover} />
      <View style={styles.badges}>
        <Text style={styles.category}>{categoryLabel(listing.category)}</Text>
        {listing.can_manage ? <Text style={[styles.badge, styles.badgeOwner]}>Senin ilanın</Text> : null}
        {listing.is_participant ? <Text style={[styles.badge, styles.badgeJoined]}>Katıldın</Text> : null}
      </View>
      <Text style={styles.title} accessibilityRole="header">
        {listing.title}
      </Text>
      <Text style={styles.meta}>{formatListingTime(listing.starts_at, now)}</Text>
      <Text style={styles.meta}>{listing.place}</Text>
      <Text style={styles.meta}>{occupancyText(listing)}</Text>
      <Text style={styles.meta}>{`Açan: ${listing.author.full_name}`}</Text>
      {listing.description ? <Text style={styles.description}>{listing.description}</Text> : null}
      {listing.status === "cancelled" ? (
        <Text style={shared.errorText} accessibilityRole="alert">
          Bu ilan iptal edildi.
        </Text>
      ) : null}
    </View>
  );
}

function Actions({
  listing,
  now,
  pending,
  onRun,
  onCancel,
}: {
  listing: Listing;
  now: Date;
  pending: boolean;
  onRun: (kind: "join" | "leave") => void;
  onCancel: () => void;
}) {
  const shared = useSharedStyles();
  const started = new Date(listing.starts_at).getTime() <= now.getTime();
  // Kaldırılmış ilanda yalnızca katılımcı, ilan başlamadıysa ayrılabilir (API `leave`, web ile aynı).
  if (listing.is_removed) {
    return listing.is_participant && !started ? (
      <ActionButton label="İlandan ayrıl" kind="secondary" pending={pending} onPress={() => onRun("leave")} />
    ) : null;
  }
  // Başlamış ilanda katılma ve ayrılma 409 `LISTING_STARTED` (API); düğme hiç gösterilmez.
  if (started) {
    return <Text style={shared.infoText}>İlanın başlangıç zamanı geçti.</Text>;
  }
  const active = listing.status === "active";

  if (listing.can_manage) {
    return active ? (
      <ActionButton label="İlanı iptal et" kind="danger" pending={pending} onPress={onCancel} />
    ) : null;
  }
  if (listing.is_participant) {
    return <ActionButton label="İlandan ayrıl" kind="secondary" pending={pending} onPress={() => onRun("leave")} />;
  }
  if (!active) return null;
  if (listing.participant_count >= listing.capacity) {
    return <ActionButton label="İlan dolu" kind="primary" pending={false} disabled onPress={() => undefined} />;
  }
  return <ActionButton label="İlana katıl" kind="primary" pending={pending} onPress={() => onRun("join")} />;
}

function ActionButton({
  label,
  kind,
  pending,
  disabled = false,
  onPress,
}: {
  label: string;
  kind: "primary" | "secondary" | "danger";
  pending: boolean;
  disabled?: boolean;
  onPress: () => void;
}) {
  const shared = useSharedStyles();
  const theme = useTheme();
  const inactive = disabled || pending;
  const style = kind === "primary" ? shared.primaryButton : kind === "danger" ? shared.dangerButton : shared.secondaryButton;
  const textStyle =
    kind === "primary" ? shared.primaryButtonText : kind === "danger" ? shared.dangerButtonText : shared.secondaryButtonText;
  return (
    <Pressable
      style={[style, inactive && shared.disabled]}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: inactive, busy: pending }}
      disabled={inactive}
      onPress={onPress}
    >
      {pending ? (
        <ActivityIndicator color={kind === "primary" ? theme.colors.primaryContrast : theme.colors.primary} />
      ) : (
        <Text style={textStyle}>{label}</Text>
      )}
    </Pressable>
  );
}

/** Katılımcı isimleri yalnızca açan kişiye ve katılımcılara gelir (API, `participants`). */
function Participants({ listing }: { listing: Listing }) {
  const shared = useSharedStyles();
  const styles = useStyles();
  if (!listing.participants) return null;
  return (
    <View style={styles.participants}>
      <Text style={styles.sectionTitle} accessibilityRole="header">
        Katılımcılar
      </Text>
      {listing.participants.length === 0 ? (
        <Text style={shared.infoText}>Henüz katılımcı yok.</Text>
      ) : (
        listing.participants.map((person) => (
          <Text key={person.id} style={styles.participant}>
            {person.full_name}
          </Text>
        ))
      )}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    content: {
      padding: theme.spacing[4],
      gap: theme.spacing[4],
    },
    body: {
      gap: theme.spacing[2],
    },
    cover: {
      borderRadius: theme.spacing[3],
      marginBottom: theme.spacing[1],
    },
    badges: {
      flexDirection: "row",
      flexWrap: "wrap",
      alignItems: "center",
      gap: theme.spacing[2],
    },
    category: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.bold,
    },
    badge: {
      paddingHorizontal: theme.spacing[2],
      paddingVertical: theme.spacing[1] / 2,
      borderRadius: theme.spacing[2],
      overflow: "hidden",
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
    badgeOwner: {
      backgroundColor: theme.colors.secondary,
      color: theme.colors.secondaryContrast,
    },
    badgeJoined: {
      backgroundColor: theme.colors.success,
      color: theme.colors.primaryContrast,
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.xl,
      fontWeight: theme.fontWeight.bold,
    },
    meta: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
    },
    description: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      marginTop: theme.spacing[2],
    },
    participants: {
      gap: theme.spacing[2],
    },
    sectionTitle: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
    participant: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
  }),
);
