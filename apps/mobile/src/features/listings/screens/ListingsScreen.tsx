import { router } from "expo-router";
import { useCallback, useMemo, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { theme } from "@/theme";

import { useListings } from "../api";
import { ListingCard } from "../components/ListingCard";
import { shared } from "../components/styles";
import { errorMessage } from "../errors";
import { CATEGORY_OPTIONS, type ListingCategory } from "../form";

const FILTERS: { value: ListingCategory | null; label: string }[] = [
  { value: null, label: "Tümü" },
  ...CATEGORY_OPTIONS,
];

/**
 * Sosyal ilanlar (T-07.3, FR-36): başlamamış ilanlar en yakın önce, kategori süzgeci ile.
 * İptal edilenler listede kalır; katılma ve iptal detay ekranında.
 */
export default function ListingsScreen() {
  const [category, setCategory] = useState<ListingCategory | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const listings = useListings(category);
  const items = useMemo(() => listings.data?.pages.flatMap((page) => page.items) ?? [], [listings.data]);
  const { refetch } = listings;

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await refetch();
    } finally {
      setRefreshing(false);
    }
  }, [refetch]);

  const onEndReached = useCallback(() => {
    if (listings.hasNextPage && !listings.isFetchingNextPage && !listings.isFetchNextPageError) {
      void listings.fetchNextPage();
    }
  }, [listings]);

  const now = new Date();
  let content;
  if (listings.isError && !listings.data) {
    content = (
      <View style={shared.center}>
        <Text style={shared.errorText} accessibilityRole="alert">
          {errorMessage(listings.error)}
        </Text>
        <Pressable
          style={shared.secondaryButton}
          accessibilityRole="button"
          accessibilityLabel="Tekrar dene"
          onPress={() => void refetch()}
        >
          <Text style={shared.secondaryButtonText}>Tekrar dene</Text>
        </Pressable>
      </View>
    );
  } else if (listings.isPending) {
    content = (
      <View style={shared.center}>
        <ActivityIndicator color={theme.colors.primary} accessibilityLabel="İlanlar yükleniyor" />
      </View>
    );
  } else {
    content = (
      <FlatList
        testID="listings-list"
        data={items}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => (
          <ListingCard
            listing={item}
            now={now}
            onPress={() => router.push({ pathname: "/listings/[id]", params: { id: String(item.id) } })}
          />
        )}
        refreshing={refreshing}
        onRefresh={onRefresh}
        onEndReached={onEndReached}
        onEndReachedThreshold={0.5}
        contentContainerStyle={items.length === 0 ? styles.emptyContainer : undefined}
        ListEmptyComponent={
          <Text style={shared.emptyText}>
            {category ? "Bu kategoride ilan yok." : "Henüz ilan yok. İlk ilanı sen aç."}
          </Text>
        }
        ListFooterComponent={
          <ListFooter
            loading={listings.isFetchingNextPage}
            failed={listings.isFetchNextPageError}
            onRetry={() => void listings.fetchNextPage()}
          />
        }
      />
    );
  }

  return (
    <SafeAreaView style={shared.container} edges={["top"]}>
      <View style={styles.header}>
        <View style={styles.titleRow}>
          <Text style={styles.title} accessibilityRole="header">
            İlanlar
          </Text>
          <Pressable
            style={shared.primaryButton}
            accessibilityRole="button"
            accessibilityLabel="Yeni ilan aç"
            onPress={() => router.push("/listings/new")}
          >
            <Text style={shared.primaryButtonText}>+ Yeni ilan</Text>
          </Pressable>
        </View>
        <View style={styles.filters}>
          {FILTERS.map(({ value, label }) => {
            const active = category === value;
            return (
              <Pressable
                key={label}
                style={[styles.filter, active && styles.filterActive]}
                accessibilityRole="button"
                accessibilityLabel={label}
                accessibilityState={{ selected: active }}
                onPress={() => setCategory(value)}
              >
                <Text style={[styles.filterText, active && styles.filterTextActive]}>{label}</Text>
              </Pressable>
            );
          })}
        </View>
        {(listings.isRefetchError || listings.isFetchNextPageError) && listings.data ? (
          <Text style={shared.errorText} accessibilityRole="alert">
            {`İlanlar güncellenemedi. ${errorMessage(listings.error)}`}
          </Text>
        ) : null}
      </View>
      {content}
    </SafeAreaView>
  );
}

/** Listenin altı: sonraki sayfa yüklenirken gösterge, yüklenemezse tekrar deneme. */
function ListFooter({ loading, failed, onRetry }: { loading: boolean; failed: boolean; onRetry: () => void }) {
  if (loading) {
    return (
      <ActivityIndicator
        style={styles.footer}
        color={theme.colors.primary}
        accessibilityLabel="Daha fazla ilan yükleniyor"
      />
    );
  }
  if (failed) {
    return (
      <Pressable
        style={[shared.secondaryButton, styles.footerButton]}
        accessibilityRole="button"
        accessibilityLabel="Daha fazla ilanı yeniden yükle"
        onPress={onRetry}
      >
        <Text style={shared.secondaryButtonText}>Daha fazlası yüklenemedi. Tekrar dene</Text>
      </Pressable>
    );
  }
  return null;
}

const styles = StyleSheet.create({
  header: {
    paddingHorizontal: theme.spacing[4],
    paddingTop: theme.spacing[2],
    paddingBottom: theme.spacing[3],
    gap: theme.spacing[3],
  },
  titleRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: theme.spacing[2],
  },
  title: {
    color: theme.colors.primary,
    fontSize: theme.fontSize.xl,
    fontWeight: theme.fontWeight.bold,
  },
  filters: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: theme.spacing[2],
  },
  filter: {
    minHeight: theme.minTouchTarget,
    justifyContent: "center",
    paddingHorizontal: theme.spacing[4],
    borderRadius: theme.minTouchTarget / 2,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.surface,
  },
  filterActive: {
    borderColor: theme.colors.primary,
    backgroundColor: theme.colors.primary,
  },
  filterText: {
    color: theme.colors.textPrimary,
    fontSize: theme.fontSize.sm,
    fontWeight: theme.fontWeight.medium,
  },
  filterTextActive: {
    color: theme.colors.primaryContrast,
    fontWeight: theme.fontWeight.bold,
  },
  emptyContainer: {
    flexGrow: 1,
    alignItems: "center",
    justifyContent: "center",
    padding: theme.spacing[4],
  },
  footer: {
    padding: theme.spacing[4],
  },
  footerButton: {
    margin: theme.spacing[4],
  },
});
