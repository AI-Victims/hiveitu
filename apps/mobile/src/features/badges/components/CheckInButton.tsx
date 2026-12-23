import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Alert, Linking, Pressable, StyleSheet, Text } from "react-native";

import { createStyles, useTheme } from "@/theme";

import { type CheckInResult, fetchFreshBadges, useCheckIn } from "../api";
import { errorMessage } from "../errors";
import { checkInResultText, LOCATION_ERROR } from "../format";
import { LocationError, readCurrentPosition } from "../location";
import { BadgeCelebration } from "./BadgeCelebration";

interface Props {
  locationId: number;
  locationName: string;
}

/**
 * Bir lokasyonda check-in (FR-33, FR-35). Konum yalnızca basınca okunur (NFR-10); demo hesabı
 * konum göndermez. Yeni rozet kutlama ekranıyla, diğer sonuçlar ve hatalar uyarıyla gösterilir.
 * Rozetlerim'deki listede ve Keşfet'teki lokasyon kartında aynı düğme kullanılır.
 */
export function CheckInButton({ locationId, locationName }: Props) {
  const theme = useTheme();
  const styles = useStyles();
  const queryClient = useQueryClient();
  const checkIn = useCheckIn();
  // Konum okunurken de düğme kapalı görünür. Durum bir sonraki karede görünür; aynı karedeki
  // ikinci basışı ref kilidi keser.
  const [working, setWorking] = useState(false);
  const running = useRef(false);
  const [celebration, setCelebration] = useState<CheckInResult | null>(null);
  // Check-in sürerken ekrandan çıkıldıysa kutlama çizilemez; rozet uyarıyla bildirilir.
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const onPress = useCallback(async () => {
    if (running.current) return;
    running.current = true;
    setWorking(true);
    try {
      const { demo_mode } = await fetchFreshBadges(queryClient);
      let position = null;
      if (!demo_mode) {
        try {
          position = await readCurrentPosition();
        } catch (error) {
          if (!(error instanceof LocationError)) throw error;
          showLocationError(error);
          return;
        }
      }
      const result = await checkIn.mutateAsync({ locationId, position });
      if (mounted.current && !result.is_repeat && result.new_badges.length > 0) {
        setCelebration(result);
        return;
      }
      const { title, message } = checkInResultText(result, locationName);
      Alert.alert(title, message);
    } catch (error) {
      Alert.alert("Check-in yapılamadı", errorMessage(error));
    } finally {
      running.current = false;
      setWorking(false);
    }
  }, [checkIn, locationId, locationName, queryClient]);

  const busy = working;
  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${locationName} için check-in yap`}
        accessibilityState={{ disabled: busy, busy }}
        disabled={busy}
        onPress={() => void onPress()}
        style={({ pressed }) => [styles.button, (pressed || busy) && styles.pressed]}
      >
        {busy ? (
          <ActivityIndicator color={theme.colors.primaryContrast} accessibilityLabel="Check-in yapılıyor" />
        ) : (
          <Text style={styles.text}>Check-in yap</Text>
        )}
      </Pressable>
      {celebration ? <BadgeCelebration result={celebration} onClose={() => setCelebration(null)} /> : null}
    </>
  );
}

function showLocationError(error: LocationError) {
  const { title, message } = LOCATION_ERROR[error.kind];
  if (error.kind === "blocked" || error.kind === "imprecise") {
    Alert.alert(title, message, [
      { text: "Vazgeç", style: "cancel" },
      { text: "Ayarları aç", onPress: () => void Linking.openSettings() },
    ]);
    return;
  }
  Alert.alert(title, message);
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    button: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      paddingHorizontal: theme.spacing[3],
      borderRadius: theme.spacing[2],
      backgroundColor: theme.colors.primary,
    },
    pressed: {
      opacity: 0.7,
    },
    text: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
