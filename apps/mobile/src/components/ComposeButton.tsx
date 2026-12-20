import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { router, type Href } from "expo-router";
import { useState, type ComponentProps } from "react";
import { Modal, Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles, theme as baseTheme, useTheme } from "@/theme";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

export interface ComposeAction {
  label: string;
  icon: IconName;
  href: Href;
}

/**
 * Sağ alttaki "+" butonunun eylemleri (#362). Mobilde yalnızca native ekranı olan eylemler
 * listelenir: etkinlik oluşturma ve dilekçe yazma şimdilik yalnızca web'de var; mobile
 * ekranları gelince buraya eklenir.
 */
export const COMPOSE_ACTIONS: readonly ComposeAction[] = [
  { label: "İlan ver", icon: "bullhorn-outline", href: "/listings/new" },
];

/**
 * X tarzı yüzen "+" butonu. Tek eylem varsa doğrudan o ekranı açar; birden fazlaysa bir
 * seçim menüsü gösterir.
 */
export function ComposeButton({ actions = COMPOSE_ACTIONS }: { actions?: readonly ComposeAction[] }) {
  const styles = useStyles();
  const theme = useTheme();
  const [menuOpen, setMenuOpen] = useState(false);

  const choose = (action: ComposeAction) => {
    setMenuOpen(false);
    router.push(action.href);
  };

  const onPress = () => {
    if (actions.length === 1) choose(actions[0]);
    else setMenuOpen(true);
  };

  return (
    <>
      <Pressable
        style={({ pressed }) => [styles.fab, pressed && styles.pressed]}
        accessibilityRole="button"
        accessibilityLabel={actions.length === 1 ? actions[0].label : "Oluştur"}
        onPress={onPress}
      >
        <MaterialCommunityIcons
          name="plus"
          size={30}
          style={{ color: theme.colors.primaryContrast }}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </Pressable>
      <Modal visible={menuOpen} transparent animationType="fade" onRequestClose={() => setMenuOpen(false)}>
        <Pressable
          style={[StyleSheet.absoluteFill, styles.scrim]}
          accessibilityRole="button"
          accessibilityLabel="Kapat"
          onPress={() => setMenuOpen(false)}
        />
        <View style={styles.menu} accessibilityViewIsModal>
          {actions.map((action) => (
            <Pressable
              key={action.label}
              style={styles.menuItem}
              accessibilityRole="button"
              accessibilityLabel={action.label}
              onPress={() => choose(action)}
            >
              <Text style={styles.menuText}>{action.label}</Text>
              <View style={styles.menuIcon}>
                <MaterialCommunityIcons
                  name={action.icon}
                  size={22}
                  style={{ color: theme.colors.primary }}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                />
              </View>
            </Pressable>
          ))}
        </View>
      </Modal>
    </>
  );
}

const FAB_SIZE = 56;

/**
 * "+" butonunun kapladığı alt alan (buton + kenar boşluğu + nefes payı).
 * Butonun bulunduğu ekranlar listelerinin altına bu kadar boşluk bırakır,
 * böylece son satırdaki metin butonun altında kalmaz.
 */
export const COMPOSE_BUTTON_CLEARANCE = FAB_SIZE + baseTheme.spacing[4] + baseTheme.spacing[2];

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    fab: {
      position: "absolute",
      right: theme.spacing[4],
      bottom: theme.spacing[4],
      width: FAB_SIZE,
      height: FAB_SIZE,
      borderRadius: FAB_SIZE / 2,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.primary,
      elevation: 4,
      shadowColor: theme.colors.textPrimary,
      shadowOpacity: 0.2,
      shadowRadius: theme.spacing[1],
      shadowOffset: { width: 0, height: theme.spacing[1] / 2 },
    },
    pressed: { opacity: 0.85 },
    scrim: {
      backgroundColor: theme.colors.scrim,
      opacity: theme.scrimOpacity,
    },
    menu: {
      position: "absolute",
      right: theme.spacing[4],
      bottom: theme.spacing[8] + theme.spacing[7],
      gap: theme.spacing[3],
      alignItems: "flex-end",
    },
    menuItem: {
      minHeight: theme.minTouchTarget,
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
    },
    menuText: {
      color: theme.colors.textPrimary,
      backgroundColor: theme.colors.background,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
      paddingHorizontal: theme.spacing[3],
      paddingVertical: theme.spacing[1],
      borderRadius: theme.spacing[2],
      overflow: "hidden",
    },
    menuIcon: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      borderRadius: theme.minTouchTarget / 2,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: theme.colors.background,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
    },
  }),
);
