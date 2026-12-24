import { router } from "expo-router";
import { useCallback, useMemo, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { COMPOSE_BUTTON_CLEARANCE, ComposeButton } from "@/components/ComposeButton";
import { EmptyState } from "@/components/EmptyState";
import { useMe } from "@/features/profile";
import { createStyles, useTheme } from "@/theme";

import { useListings } from "../api";
import { ListingCard } from "../components/ListingCard";
import { useSharedStyles } from "../components/styles";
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
  const shared = useSharedStyles();
  const theme = useTheme();
  const styles = useStyles();
  const [category, setCategory] = useState<ListingCategory | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const listings = useListings(category);
  const items = useMemo(() => listings.data?.pages.flatMap((page) => page.items) ?? [], [listings.data]);
  const { refetch } = listings;
  const me = useMe();
  const isStudent = me.data?.roles.includes("student") ?? false;
  // `isSuccess` değil: yenileme başarısız olunca eldeki boş liste görünmeye devam eder.
  const isEmpty = listings.data !== undefined && items.length === 0;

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
        contentContainerStyle={items.length === 0 ? styles.emptyContainer : styles.listContent}
        ListEmptyComponent={
          <EmptyState
            illustration="listings"
            title={category ? "Bu kategoride ilan yok" : "Henüz ilan yok"}
            description={isStudent ? "Maç, oyun ya da buluşma için ilk ilanı sen aç." : undefined}
            action={
              isStudent ? { label: "İlan ver", onPress: () => router.push("/listings/new") } : undefined
            }
          />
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
    <SafeAreaView style={shared.container} edges={[]}>
      <View style={styles.header}>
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
      {/* Boş listede aynı işi yapan düğme zaten ortada. */}
      {isEmpty && isStudent ? null : <ComposeButton />}
    </SafeAreaView>
  );
}

/** Listenin altı: sonraki sayfa yüklenirken gösterge, yüklenemezse tekrar deneme. */
function ListFooter({ loading, failed, onRetry }: { loading: boolean; failed: boolean; onRetry: () => void }) {
  const shared = useSharedStyles();
  const theme = useTheme();
  const styles = useStyles();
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

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    header: {
      paddingHorizontal: theme.spacing[4],
      paddingTop: theme.spacing[2],
      paddingBottom: theme.spacing[3],
      gap: theme.spacing[3],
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
    listContent: {
      paddingHorizontal: theme.spacing[4],
      gap: theme.spacing[4],
      paddingBottom: COMPOSE_BUTTON_CLEARANCE,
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
      marginBottom: theme.spacing[4],
    },
  }),
);
