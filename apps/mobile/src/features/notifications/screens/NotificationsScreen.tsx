import { useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { EmptyState } from "@/components/EmptyState";
import { createStyles, useTheme } from "@/theme";

import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
  useUnreadCount,
  type Notification,
} from "../api";
import { errorMessage } from "../errors";
import { formatDateTime, notificationText } from "../eventText";

/** Bildirim merkezi (FR-37): en yeni önce, okunmamışlar vurgulu. */
export default function NotificationsScreen() {
  const theme = useTheme();
  const styles = useStyles();
  const list = useNotifications();
  const unread = useUnreadCount();
  const markRead = useMarkRead();
  const markAllRead = useMarkAllRead();
  const [refreshing, setRefreshing] = useState(false);

  const { refetch: refetchList } = list;
  const { refetch: refetchUnread } = unread;

  // Sekmeye dönünce yenile (ADR-0009 §2.3: gezinmeden sonra da). İlk açılışta sorgular zaten çalışır.
  const firstFocus = useRef(true);
  useFocusEffect(
    useCallback(() => {
      if (firstFocus.current) {
        firstFocus.current = false;
        return;
      }
      void refetchList();
      void refetchUnread();
    }, [refetchList, refetchUnread]),
  );

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await Promise.all([refetchList(), refetchUnread()]);
    } finally {
      setRefreshing(false);
    }
  }, [refetchList, refetchUnread]);

  const onEndReached = useCallback(() => {
    if (list.hasNextPage && !list.isFetchingNextPage && !list.isFetchNextPageError) {
      void list.fetchNextPage();
    }
  }, [list]);

  const items = list.data?.pages.flatMap((page) => page.items) ?? [];
  // Sayı alınamazsa yüklenen listedeki okunmamışlar kullanılır; düğme boşuna pasif kalmasın.
  const unreadCount = unread.data ?? items.filter((item) => !item.is_read).length;
  const actionError = markRead.error ?? markAllRead.error;

  if (list.isPending) {
    return (
      <SafeAreaView style={styles.center} edges={[]}>
        <ActivityIndicator
          color={theme.colors.primary}
          accessibilityLabel="Bildirimler yükleniyor"
        />
      </SafeAreaView>
    );
  }

  if (list.isError && !list.data) {
    return (
      <SafeAreaView style={styles.center} edges={[]}>
        <Text style={styles.errorText} accessibilityRole="alert">
          {errorMessage(list.error)}
        </Text>
        <Pressable
          style={styles.secondaryButton}
          accessibilityRole="button"
          accessibilityLabel="Tekrar dene"
          onPress={() => void onRefresh()}
        >
          <Text style={styles.secondaryButtonText}>Tekrar dene</Text>
        </Pressable>
      </SafeAreaView>
    );
  }

  const markAllDisabled = unreadCount === 0 || markAllRead.isPending;

  return (
    <SafeAreaView style={styles.container} edges={[]}>
      <View style={styles.header}>
        <Pressable
          style={[styles.secondaryButton, markAllDisabled && styles.disabled]}
          accessibilityRole="button"
          accessibilityLabel={`Tümünü okundu işaretle, ${unreadCount} okunmamış`}
          accessibilityState={{ disabled: markAllDisabled }}
          disabled={markAllDisabled}
          onPress={() => {
            // Önceki tekil işaretleme hatası, yeni işlemden sonra ekranda kalmasın.
            markRead.reset();
            markAllRead.mutate();
          }}
        >
          <Text style={styles.secondaryButtonText}>
            Tümünü okundu işaretle{unreadCount > 0 ? ` (${unreadCount})` : ""}
          </Text>
        </Pressable>
      </View>
      {list.isRefetchError ? (
        // Eski liste görünmeye devam eder; kullanıcı güncel sanmasın.
        <Text style={[styles.errorText, styles.inlineError]} accessibilityRole="alert">
          {`Bildirimler güncellenemedi. ${errorMessage(list.error)}`}
        </Text>
      ) : null}
      {actionError ? (
        <Text style={[styles.errorText, styles.inlineError]} accessibilityRole="alert">
          {errorMessage(actionError)}
        </Text>
      ) : null}
      <FlatList
        testID="notifications-list"
        data={items}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => (
          <NotificationRow
            notification={item}
            pending={markRead.isPending && markRead.variables === item.id}
            onPress={() => {
              markAllRead.reset();
              markRead.mutate(item.id);
            }}
          />
        )}
        refreshing={refreshing}
        onRefresh={onRefresh}
        onEndReached={onEndReached}
        onEndReachedThreshold={0.5}
        contentContainerStyle={items.length === 0 ? styles.emptyContainer : styles.listContent}
        ListEmptyComponent={
          <EmptyState
            illustration="notifications"
            title="Henüz bildiriminiz yok"
            description="Tartışma yanıtları, grup davetleri ve ilan değişiklikleri burada görünür."
          />
        }
        ListFooterComponent={
          <ListFooter
            loading={list.isFetchingNextPage}
            failed={list.isFetchNextPageError}
            onRetry={() => void list.fetchNextPage()}
          />
        }
      />
    </SafeAreaView>
  );
}

function NotificationRow({
  notification,
  pending,
  onPress,
}: {
  notification: Notification;
  pending: boolean;
  onPress: () => void;
}) {
  const styles = useStyles();
  const text = notificationText(notification);
  const time = formatDateTime(notification.created_at);

  if (notification.is_read) {
    return (
      <View style={styles.row} accessible accessibilityLabel={`${text} ${time}`}>
        <View style={styles.rowBody}>
          <Text style={styles.rowText}>{text}</Text>
          <Text style={styles.rowTime}>{time}</Text>
        </View>
      </View>
    );
  }

  return (
    <Pressable
      style={[styles.row, styles.unreadRow]}
      accessibilityRole="button"
      accessibilityLabel={`${text} ${time}. Okunmadı`}
      accessibilityHint="Okundu olarak işaretler"
      accessibilityState={{ disabled: pending }}
      disabled={pending}
      onPress={onPress}
    >
      <View style={styles.rowBody}>
        <Text style={[styles.rowText, styles.unreadText]}>{text}</Text>
        <Text style={styles.rowTime}>{time}</Text>
      </View>
      <View style={styles.unreadDot} />
    </Pressable>
  );
}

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
        accessibilityLabel="Daha fazla bildirim yükleniyor"
      />
    );
  }
  if (failed) {
    return (
      <Pressable
        style={[styles.secondaryButton, styles.footer]}
        accessibilityRole="button"
        accessibilityLabel="Daha fazla bildirimi yeniden yükle"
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
    container: { flex: 1, backgroundColor: theme.colors.background },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[3],
      padding: theme.spacing[4],
      backgroundColor: theme.colors.background,
    },
    header: {
      flexDirection: "row",
      flexWrap: "wrap",
      alignItems: "center",
      justifyContent: "space-between",
      gap: theme.spacing[2],
      paddingHorizontal: theme.spacing[4],
      paddingVertical: theme.spacing[3],
    },
    secondaryButton: {
      minHeight: theme.minTouchTarget,
      justifyContent: "center",
      alignItems: "center",
      paddingHorizontal: theme.spacing[3],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.primary,
    },
    secondaryButtonText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.medium,
    },
    disabled: { opacity: 0.5 },
    listContent: { paddingBottom: theme.spacing[4] },
    emptyContainer: { flexGrow: 1, alignItems: "center", justifyContent: "center" },
    row: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[2],
      paddingHorizontal: theme.spacing[4],
      paddingVertical: theme.spacing[3],
      borderBottomWidth: 1,
      borderBottomColor: theme.colors.border,
      backgroundColor: theme.colors.background,
    },
    unreadRow: { backgroundColor: theme.colors.surface },
    rowBody: { flex: 1, gap: theme.spacing[1] },
    rowText: { color: theme.colors.textPrimary, fontSize: theme.fontSize.md },
    unreadText: { fontWeight: theme.fontWeight.bold },
    rowTime: { color: theme.colors.textSecondary, fontSize: theme.fontSize.sm },
    unreadDot: {
      width: theme.spacing[2],
      height: theme.spacing[2],
      borderRadius: theme.spacing[1],
      backgroundColor: theme.colors.primary,
    },
    errorText: { color: theme.colors.error, fontSize: theme.fontSize.md, textAlign: "center" },
    inlineError: { paddingHorizontal: theme.spacing[4], paddingBottom: theme.spacing[2] },
    footer: { marginVertical: theme.spacing[3], alignSelf: "center" },
  }),
);
