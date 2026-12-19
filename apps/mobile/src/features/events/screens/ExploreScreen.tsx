import { useCallback, useMemo, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  SectionList,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { CheckInButton } from "@/features/badges";
import { COMPOSE_BUTTON_CLEARANCE, ComposeButton } from "@/components/ComposeButton";
import { createStyles, useTheme } from "@/theme";

import { useEvents, useLocations } from "../api";
import { CampusMap } from "../components/CampusMap";
import { EventRow } from "../components/EventRow";
import { errorMessage } from "../errors";
import { eventsByLocation, groupByDay } from "../schedule";

type ExploreView = "map" | "calendar";

const VIEWS: { key: ExploreView; label: string }[] = [
  { key: "map", label: "Harita" },
  { key: "calendar", label: "Takvim" },
];

/**
 * Keşfet (T-08.3): kampüs haritası ve etkinlik takvimi (FR-31), "Şu an gerçekleşenler"
 * filtresi (FR-32). Filtre iki görünümde de geçerli: haritadaki sayılar da ona göre.
 */
export default function ExploreScreen() {
  const theme = useTheme();
  const styles = useStyles();
  const [view, setView] = useState<ExploreView>("map");
  const [happeningNow, setHappeningNow] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const locations = useLocations();
  const events = useEvents(happeningNow);

  const items = useMemo(() => events.data?.pages.flatMap((page) => page.items) ?? [], [events.data]);
  const byLocation = useMemo(() => eventsByLocation(items), [items]);

  const { refetch: refetchLocations } = locations;
  const { refetch: refetchEvents } = events;
  const retry = useCallback(() => {
    if (locations.isError) void refetchLocations();
    void refetchEvents();
  }, [locations.isError, refetchLocations, refetchEvents]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await refetchEvents();
    } finally {
      setRefreshing(false);
    }
  }, [refetchEvents]);

  const onEndReached = useCallback(() => {
    if (events.hasNextPage && !events.isFetchingNextPage && !events.isFetchNextPageError) {
      void events.fetchNextPage();
    }
  }, [events]);

  const now = new Date();
  const failed = (locations.isError && !locations.data) || (events.isError && !events.data);
  const loading = locations.isPending || events.isPending;

  let content;
  if (failed) {
    content = (
      <View style={styles.center}>
        <Text style={styles.errorText} accessibilityRole="alert">
          {errorMessage(events.error ?? locations.error)}
        </Text>
        <Pressable
          style={styles.secondaryButton}
          accessibilityRole="button"
          accessibilityLabel="Tekrar dene"
          onPress={retry}
        >
          <Text style={styles.secondaryButtonText}>Tekrar dene</Text>
        </Pressable>
      </View>
    );
  } else if (loading) {
    content = (
      <View style={styles.center}>
        <ActivityIndicator color={theme.colors.primary} accessibilityLabel="Etkinlikler yükleniyor" />
      </View>
    );
  } else if (view === "map") {
    const selected = locations.data?.find((l) => l.id === selectedId) ?? null;
    const selectedEvents = selected ? (byLocation.get(selected.id) ?? []) : [];
    content = (
      <View style={styles.fill}>
        <CampusMap
          locations={locations.data ?? []}
          eventsByLocation={byLocation}
          selectedId={selectedId}
          onSelect={setSelectedId}
        />
        <View style={styles.panel}>
          {selected ? (
            <>
              <View style={styles.panelHeader}>
                <Text style={styles.panelTitle} accessibilityRole="header">
                  {selected.name}
                </Text>
                <CheckInButton locationId={selected.id} locationName={selected.name} />
              </View>
              {selectedEvents.length > 0 ? (
                <ScrollView style={styles.panelList}>
                  {selectedEvents.map((event) => (
                    <EventRow key={event.id} event={event} now={now} showLocation={false} />
                  ))}
                </ScrollView>
              ) : (
                <Text style={styles.emptyText}>
                  {happeningNow
                    ? "Bu lokasyonda şu an süren etkinlik yok."
                    : "Bu lokasyonda yaklaşan etkinlik yok."}
                </Text>
              )}
            </>
          ) : (
            <Text style={styles.emptyText}>
              Etkinliklerini görmek için haritada bir yere dokunun.
            </Text>
          )}
        </View>
      </View>
    );
  } else {
    content = (
      <SectionList
        testID="events-calendar"
        sections={groupByDay(items, now)}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => <EventRow event={item} now={now} />}
        renderSectionHeader={({ section }) => (
          <Text style={styles.sectionHeader} accessibilityRole="header">
            {section.title}
          </Text>
        )}
        stickySectionHeadersEnabled
        refreshing={refreshing}
        onRefresh={onRefresh}
        onEndReached={onEndReached}
        onEndReachedThreshold={0.5}
        contentContainerStyle={items.length === 0 ? styles.emptyContainer : styles.listContent}
        ListEmptyComponent={
          <Text style={styles.emptyText}>
            {happeningNow ? "Şu an süren etkinlik yok." : "Yaklaşan etkinlik yok."}
          </Text>
        }
        ListFooterComponent={
          <ListFooter
            loading={events.isFetchingNextPage}
            failed={events.isFetchNextPageError}
            onRetry={() => void events.fetchNextPage()}
          />
        }
      />
    );
  }

  return (
    <SafeAreaView style={styles.container} edges={[]}>
      <View style={styles.header}>
        <View style={styles.segmented} accessibilityRole="tablist">
          {VIEWS.map(({ key, label }) => {
            const active = view === key;
            return (
              <Pressable
                key={key}
                style={[styles.segment, active && styles.segmentActive]}
                accessibilityRole="tab"
                accessibilityLabel={label}
                accessibilityState={{ selected: active }}
                onPress={() => setView(key)}
              >
                <Text style={[styles.segmentText, active && styles.segmentTextActive]}>
                  {label}
                </Text>
              </Pressable>
            );
          })}
        </View>
        <Pressable
          style={[styles.filter, happeningNow && styles.filterActive]}
          accessibilityRole="switch"
          accessibilityLabel="Şu an gerçekleşenler"
          accessibilityState={{ checked: happeningNow }}
          onPress={() => setHappeningNow((value) => !value)}
        >
          <Text style={[styles.filterText, happeningNow && styles.filterTextActive]}>
            {happeningNow ? "✓ " : ""}Şu an gerçekleşenler
          </Text>
        </Pressable>
        {events.isRefetchError || events.isFetchNextPageError ? (
          <Text style={styles.errorText} accessibilityRole="alert">
            {`Etkinlikler güncellenemedi. ${errorMessage(events.error)}`}
          </Text>
        ) : null}
      </View>
      {content}
      <ComposeButton />
    </SafeAreaView>
  );
}

/** Takvimin altı: sonraki sayfa yüklenirken gösterge, yüklenemezse tekrar deneme. */
function ListFooter({
  loading,
  failed,
  onRetry,
}: {
  loading: boolean;
  failed: boolean;
  onRetry: () => void;
}) {
  const theme = useTheme();
  const styles = useStyles();
  if (loading) {
    return (
      <ActivityIndicator
        style={styles.footer}
        color={theme.colors.primary}
        accessibilityLabel="Daha fazla etkinlik yükleniyor"
      />
    );
  }
  if (failed) {
    return (
      <Pressable
        style={[styles.secondaryButton, styles.footerButton]}
        accessibilityRole="button"
        accessibilityLabel="Daha fazla etkinliği yeniden yükle"
        onPress={onRetry}
      >
        <Text style={styles.secondaryButtonText}>Daha fazlası yüklenemedi. Tekrar dene</Text>
      </Pressable>
    );
  }
  return null;
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: theme.colors.background,
    },
    fill: {
      flex: 1,
    },
    header: {
      paddingHorizontal: theme.spacing[4],
      paddingTop: theme.spacing[2],
      paddingBottom: theme.spacing[3],
      gap: theme.spacing[3],
    },
    segmented: {
      flexDirection: "row",
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.primary,
      overflow: "hidden",
    },
    segment: {
      flex: 1,
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.surface,
    },
    segmentActive: {
      backgroundColor: theme.colors.primary,
    },
    segmentText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    segmentTextActive: {
      color: theme.colors.primaryContrast,
    },
    filter: {
      alignSelf: "flex-start",
      minHeight: theme.minTouchTarget,
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.minTouchTarget / 2,
      borderWidth: 1,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    filterActive: {
      borderColor: theme.colors.secondary,
      backgroundColor: theme.colors.secondary,
    },
    filterText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.medium,
    },
    filterTextActive: {
      color: theme.colors.secondaryContrast,
      fontWeight: theme.fontWeight.bold,
    },
    panel: {
      maxHeight: "40%",
      paddingTop: theme.spacing[3],
      paddingBottom: COMPOSE_BUTTON_CLEARANCE,
      gap: theme.spacing[2],
      backgroundColor: theme.colors.surface,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: theme.colors.border,
    },
    panelHeader: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      paddingRight: theme.spacing[4],
    },
    panelTitle: {
      flex: 1,
      paddingHorizontal: theme.spacing[4],
      color: theme.colors.primary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
    panelList: {
      flexGrow: 0,
    },
    sectionHeader: {
      paddingHorizontal: theme.spacing[4],
      paddingVertical: theme.spacing[2],
      backgroundColor: theme.colors.background,
      color: theme.colors.primary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.bold,
    },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      padding: theme.spacing[4],
      gap: theme.spacing[3],
    },
    emptyContainer: {
      flexGrow: 1,
      justifyContent: "center",
    },
    listContent: {
      paddingBottom: COMPOSE_BUTTON_CLEARANCE,
    },
    emptyText: {
      paddingHorizontal: theme.spacing[4],
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
    errorText: {
      color: theme.colors.error,
      fontSize: theme.fontSize.sm,
      textAlign: "center",
    },
    secondaryButton: {
      minHeight: theme.minTouchTarget,
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.primary,
    },
    secondaryButtonText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    footer: {
      paddingVertical: theme.spacing[4],
    },
    footerButton: {
      alignSelf: "center",
      marginVertical: theme.spacing[4],
    },
  }),
);
