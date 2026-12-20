import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { FlatList, Modal, Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { createStyles, useTheme } from "@/theme";

import type { CampusEvent, CampusLocation } from "../api";

/**
 * Haritada lokasyon seçimi (#371): web'deki "Lokasyon seçin" listesinin eşi. Etkinliği olan
 * lokasyonun yanında küçük sayı rozeti; ekran okuyucu "<ad>, N etkinlik" der.
 */
export function LocationPicker({
  visible,
  locations,
  eventsByLocation,
  selectedId,
  onSelect,
  onClose,
}: {
  visible: boolean;
  locations: CampusLocation[];
  eventsByLocation: Map<number, CampusEvent[]>;
  selectedId: number | null;
  onSelect: (locationId: number) => void;
  onClose: () => void;
}) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable
        style={styles.scrim}
        accessibilityRole="button"
        accessibilityLabel="Lokasyon listesini kapat"
        onPress={onClose}
      />
      <View style={[styles.sheet, { paddingBottom: insets.bottom + theme.spacing[2] }]}>
        <View style={styles.handle} />
        <Text style={styles.title} accessibilityRole="header">
          Lokasyon seçin
        </Text>
        <FlatList
          testID="location-picker"
          data={locations}
          keyExtractor={(location) => String(location.id)}
          renderItem={({ item }) => {
            const count = eventsByLocation.get(item.id)?.length ?? 0;
            const selected = item.id === selectedId;
            return (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={count > 0 ? `${item.name}, ${count} etkinlik` : item.name}
                accessibilityState={{ selected }}
                onPress={() => onSelect(item.id)}
                style={({ pressed }) => [styles.row, pressed && styles.pressed]}
              >
                <Text
                  style={[styles.name, selected && styles.nameSelected]}
                  numberOfLines={1}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                >
                  {item.name}
                </Text>
                {count > 0 ? (
                  <View style={styles.badge} accessibilityElementsHidden importantForAccessibility="no">
                    <Text style={styles.badgeText}>{count}</Text>
                  </View>
                ) : null}
                {selected ? (
                  <MaterialCommunityIcons
                    name="check"
                    size={20}
                    style={{ color: theme.colors.primary }}
                    accessibilityElementsHidden
                    importantForAccessibility="no"
                  />
                ) : null}
              </Pressable>
            );
          }}
        />
      </View>
    </Modal>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    scrim: { flex: 1, backgroundColor: theme.colors.scrim },
    sheet: {
      maxHeight: "70%",
      backgroundColor: theme.colors.background,
      borderTopLeftRadius: theme.spacing[4],
      borderTopRightRadius: theme.spacing[4],
      paddingTop: theme.spacing[2],
    },
    handle: {
      alignSelf: "center",
      width: 36,
      height: 4,
      borderRadius: 2,
      backgroundColor: theme.colors.border,
      marginBottom: theme.spacing[2],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
      paddingHorizontal: theme.spacing[4],
      paddingBottom: theme.spacing[2],
    },
    row: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[2],
      paddingHorizontal: theme.spacing[4],
      paddingVertical: theme.spacing[2],
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: theme.colors.border,
    },
    pressed: { backgroundColor: theme.colors.surface },
    name: { flex: 1, color: theme.colors.textPrimary, fontSize: theme.fontSize.md },
    nameSelected: { fontWeight: theme.fontWeight.bold },
    badge: {
      minWidth: 20,
      height: 20,
      paddingHorizontal: 6,
      borderRadius: 10,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.primary,
    },
    badgeText: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.xs,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
