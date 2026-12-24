import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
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
import { EmptyState } from "@/components/EmptyState";
import { createStyles, useTheme } from "@/theme";

import { useEvents, useLocations, type EventListFilter } from "../api";
import { CampusMap } from "../components/CampusMap";
import { EventRow } from "../components/EventRow";
import { LocationPicker } from "../components/LocationPicker";
import { ScopePills, type EventScope } from "../components/ScopePills";
import { WeekNav } from "../components/WeekNav";
import { errorMessage } from "../errors";
import {
  eventsByLocation,
  groupByDay,
  shiftWeek,
  startOfWeek,
  todayRange,
  weekRange,
} from "../schedule";

type ExploreView = "map" | "calendar";

const VIEWS: { key: ExploreView; label: string }[] = [
  { key: "map", label: "Harita" },
  { key: "calendar", label: "Takvim" },
];

const EMPTY_TITLE: Record<EventScope, string> = {
  week: "Seçili haftada etkinlik yok",
  today: "Bugün etkinlik yok",
  now: "Şu an gerçekleşen etkinlik yok",
};

const LOCATION_EMPTY: Record<EventScope, string> = {
  week: "Bu lokasyonda yaklaşan etkinlik yok.",
  today: "Bu lokasyonda bugün etkinlik yok.",
  now: "Bu lokasyonda şu an süren etkinlik yok.",
};

/**
 * Ekranın istediği liste: takvimde "Hafta" seçili haftanın etkinlikleri, haritada yaklaşanlar
 * (web ile aynı, #367/#371); "Bugün" günün etkinlikleri, "Şu an" sürenler (FR-32).
 */
function filterFor(view: ExploreView, scope: EventScope, weekStart: Date, now: Date): EventListFilter {
  if (scope === "now") return { kind: "happening_now" };
  if (scope === "today") return { kind: "range", ...todayRange(now) };
  return view === "calendar" ? { kind: "range", ...weekRange(weekStart) } : { kind: "upcoming" };
}

/**
 * Keşfet (T-08.3): kampüs haritası ve etkinlik takvimi (FR-31). Web'deki gibi (#371) Hafta ·
 * Bugün · Şu an seçicisi iki görünümde de geçerli; takvimde hafta gezinmesi, haritada lokasyon
 * listesi var.
 */
export default function ExploreScreen() {
  const theme = useTheme();
  const styles = useStyles();
  const [view, setView] = useState<ExploreView>("map");
  const [scope, setScope] = useState<EventScope>("week");
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()));
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const now = new Date();
  const currentWeek = startOfWeek(now);
  // Sorgu anahtarı içerikle karşılaştırılır; aynı gün içinde aynı aralık aynı sorgudur.
  const filter = filterFor(view, scope, weekStart, now);

  const locations = useLocations();
  const events = useEvents(filter);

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
    // Filtre değişip yeni liste gelene kadar önceki liste (placeholder) görünür; onun sonraki
    // sayfası istenmez.
    if (
      events.hasNextPage &&
      !events.isPlaceholderData &&
      !events.isFetchingNextPage &&
      !events.isFetchNextPageError
    ) {
      void events.fetchNextPage();
    }
  }, [events]);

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
        <View style={styles.mapArea}>
          <CampusMap
            locations={locations.data ?? []}
            eventsByLocation={byLocation}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
          <Pressable
            style={({ pressed }) => [styles.pickerButton, pressed && styles.pressed]}
            accessibilityRole="button"
            accessibilityLabel="Lokasyon seçin"
            accessibilityHint={selected ? `Seçili: ${selected.name}` : undefined}
            onPress={() => setPickerOpen(true)}
          >
            <MaterialCommunityIcons
              name="map-marker-outline"
              size={18}
              style={{ color: theme.colors.textPrimary }}
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
            <Text style={styles.pickerButtonText} numberOfLines={1}>
              {selected ? selected.name : "Lokasyon seçin"}
            </Text>
            <MaterialCommunityIcons
              name="chevron-down"
              size={18}
              style={{ color: theme.colors.textSecondary }}
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
          </Pressable>
          <ComposeButton />
        </View>
        <LocationPicker
          visible={pickerOpen}
          locations={locations.data ?? []}
          eventsByLocation={byLocation}
          selectedId={selectedId}
          onSelect={(id) => {
            setSelectedId(id);
            setPickerOpen(false);
          }}
          onClose={() => setPickerOpen(false)}
        />
        <View
          testID="location-panel"
          style={[
            styles.panel,
            !selected && styles.panelCompact,
            selected && selectedEvents.length === 0 && styles.panelEmpty,
          ]}
        >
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
                    <EventRow
                      key={event.id}
                      event={event}
                      now={now}
                      withDay={scope === "week"}
                      showLocation={false}
                    />
                  ))}
                </ScrollView>
              ) : (
                <Text style={styles.emptyText}>{LOCATION_EMPTY[scope]}</Text>
              )}
            </>
          ) : (
            <Text style={[styles.emptyText, styles.instructions]} numberOfLines={2}>
              Etkinliklerini görmek için haritada bir yere dokunun ya da yukarıdan lokasyon seçin.
            </Text>
          )}
        </View>
      </View>
    );
  } else {
    content = (
      <SectionList
        testID="events-calendar"
        sections={groupByDay(items, now, scope === "week" ? weekStart : now)}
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
          <EmptyState illustration="events" title={EMPTY_TITLE[scope]} />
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
        <ScopePills value={scope} onChange={setScope} />
        {view === "calendar" && scope === "week" ? (
          <WeekNav
            weekStart={weekStart}
            isCurrentWeek={weekStart.getTime() === currentWeek.getTime()}
            onPrevious={() => setWeekStart((start) => shiftWeek(start, -1))}
            onNext={() => setWeekStart((start) => shiftWeek(start, 1))}
            onToday={() => setWeekStart(currentWeek)}
          />
        ) : null}
        {events.isRefetchError || events.isFetchNextPageError ? (
          <Text style={styles.errorText} accessibilityRole="alert">
            {`Etkinlikler güncellenemedi. ${errorMessage(events.error)}`}
          </Text>
        ) : null}
      </View>
      {content}
      {view === "map" && !failed && !loading ? null : <ComposeButton />}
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
    mapArea: {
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
    pickerButton: {
      position: "absolute",
      top: theme.spacing[3],
      left: theme.spacing[3],
      right: theme.spacing[3],
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[2],
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.minTouchTarget / 2,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.background,
      elevation: 3,
      shadowColor: theme.colors.shadow,
      shadowOpacity: 1,
      shadowRadius: 6,
      shadowOffset: { width: 0, height: 2 },
    },
    pickerButtonText: {
      flex: 1,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    pressed: { opacity: 0.7 },
    // "+" düğmesi haritanın içinde (#387); panel onun için boşluk ayırmaz, yoksa liste küçük
    // ekranda görünmez (#392).
    panel: {
      maxHeight: "50%",
      paddingTop: theme.spacing[3],
      gap: theme.spacing[2],
      backgroundColor: theme.colors.surface,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: theme.colors.border,
    },
    panelCompact: {
      paddingTop: theme.spacing[2],
      paddingBottom: theme.spacing[2],
    },
    panelEmpty: {
      paddingBottom: theme.spacing[4],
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
    instructions: {
      fontSize: theme.fontSize.sm,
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
