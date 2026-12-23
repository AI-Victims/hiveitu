import { colorSchemes, type ThemePaletteName } from "@hiveitu/tokens";
import { router } from "expo-router";
import { useEffect, useState } from "react";
import {
  AccessibilityInfo,
  Animated,
  type DimensionValue,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import { createStyles, useTheme } from "@/theme";

import { type CheckInResult, useBadges } from "../api";
import { checkInTitle, nextActivityBadge } from "../format";
import { BadgeMedal } from "./BadgeMedal";
import { useSharedStyles } from "./styles";

interface Props {
  result: CheckInResult;
  onClose: () => void;
}

/** Yeni rozet kazandıran check-in'in kutlama ekranı (#463). */
export function BadgeCelebration({ result, onClose }: Props) {
  const shared = useSharedStyles();
  const styles = useStyles();
  const appear = useAppear();
  const badges = result.new_badges;
  const single = badges.length === 1;

  const openCollection = () => {
    onClose();
    router.dismissTo("/profile/badges");
  };

  return (
    <Modal visible animationType="fade" onRequestClose={onClose}>
      <ScrollView style={shared.container} contentContainerStyle={styles.content}>
        <Confetti progress={appear} />
        <Animated.View style={[styles.medals, { opacity: appear, transform: [{ scale: appear }] }]}>
          {badges.map((badge) => (
            <BadgeMedal
              key={`${badge.kind}-${badge.location_id ?? badge.threshold}`}
              badge={badge}
              size={single ? 168 : 104}
            />
          ))}
        </Animated.View>
        <Text style={shared.secondary}>{checkInTitle(result)}</Text>
        <Text style={styles.title} accessibilityRole="header">
          {single ? "Yeni rozet!" : `${badges.length} yeni rozet!`}
        </Text>
        {badges.map((badge) => (
          <Text key={`${badge.kind}-${badge.location_id ?? badge.threshold}`} style={styles.name}>
            {badge.name}
          </Text>
        ))}
        <NextBadgeLine />
        <View style={styles.actions}>
          <Pressable accessibilityRole="button" style={shared.primaryButton} onPress={openCollection}>
            <Text style={shared.primaryButtonText}>Rozetlerime bak</Text>
          </Pressable>
          <Pressable accessibilityRole="button" style={shared.secondaryButton} onPress={onClose}>
            <Text style={shared.secondaryButtonText}>Kapat</Text>
          </Pressable>
        </View>
      </ScrollView>
    </Modal>
  );
}

/** Check-in'den sonra yenilenen koleksiyona göre yazar; eski sayı bir an bile görünmez. */
function NextBadgeLine() {
  const styles = useStyles();
  const badges = useBadges();
  if (!badges.data || badges.isFetching || badges.isError) return null;
  const next = nextActivityBadge(badges.data.activity_badges, badges.data.visited_count);
  if (!next) return null;
  return <Text style={styles.next}>{`${next.badge.name} için ${next.remaining} lokasyon kaldı.`}</Text>;
}

/** 0'dan 1'e giriş hareketi; "hareketi azalt" açıksa doğrudan 1. */
function useAppear(): Animated.Value {
  const [value] = useState(() => new Animated.Value(0));
  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .catch(() => true)
      .then((reduced) => {
        if (!active) return;
        if (reduced) value.setValue(1);
        else Animated.spring(value, { toValue: 1, friction: 5, useNativeDriver: true }).start();
      });
    return () => {
      active = false;
      value.stopAnimation();
    };
  }, [value]);
  return value;
}

/** Yazıların üstüne gelmesin diye parçalar yalnızca üst kenarlarda. */
const CONFETTI: { left: DimensionValue; top: number; turn: string; palette: ThemePaletteName }[] = [
  { left: "6%", top: 70, turn: "20deg", palette: "civit" },
  { left: "14%", top: 128, turn: "75deg", palette: "gulkurusu" },
  { left: "8%", top: 196, turn: "140deg", palette: "adacayi" },
  { left: "20%", top: 84, turn: "110deg", palette: "kehribar" },
  { left: "32%", top: 60, turn: "35deg", palette: "kiyi" },
  { left: "46%", top: 78, turn: "160deg", palette: "murdum" },
  { left: "60%", top: 58, turn: "60deg", palette: "kiremit" },
  { left: "74%", top: 86, turn: "15deg", palette: "adacayi" },
  { left: "84%", top: 124, turn: "95deg", palette: "civit" },
  { left: "90%", top: 72, turn: "130deg", palette: "kehribar" },
  { left: "88%", top: 200, turn: "45deg", palette: "gulkurusu" },
  { left: "80%", top: 168, turn: "150deg", palette: "murdum" },
];

function Confetti({ progress }: { progress: Animated.Value }) {
  const theme = useTheme();
  const styles = useStyles();
  const mode = theme.isDark ? "dark" : "light";
  return (
    <Animated.View
      style={[StyleSheet.absoluteFill, { opacity: progress }]}
      pointerEvents="none"
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      {CONFETTI.map(({ left, top, turn, palette }) => (
        <View
          key={`${left}-${top}`}
          style={[
            styles.piece,
            {
              left,
              top,
              transform: [{ rotate: turn }],
              backgroundColor: colorSchemes[`${palette}-${mode}`].primary,
            },
          ]}
        />
      ))}
    </Animated.View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    content: {
      flexGrow: 1,
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[2],
      paddingHorizontal: theme.spacing[6],
      paddingVertical: theme.spacing[8],
    },
    medals: {
      flexDirection: "row",
      flexWrap: "wrap",
      justifyContent: "center",
      gap: theme.spacing[3],
      marginBottom: theme.spacing[4],
    },
    title: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.xl,
      fontWeight: theme.fontWeight.bold,
      textAlign: "center",
    },
    name: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.semibold,
      textAlign: "center",
    },
    next: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
    actions: {
      alignSelf: "stretch",
      gap: theme.spacing[3],
      marginTop: theme.spacing[6],
    },
    piece: {
      position: "absolute",
      width: theme.spacing[3],
      height: theme.spacing[1],
      borderRadius: 2,
    },
  }),
);
