import DateTimePicker, { type DateTimePickerChangeEvent } from "@react-native-community/datetimepicker";
import { useState } from "react";
import { Keyboard, Platform, Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles, useTheme } from "@/theme";

import { formatDateTime, MAX_YEAR } from "../form";
import { useSharedStyles } from "./styles";

type Mode = "date" | "time";

/** Seçim yokken önerilen başlangıç: bir sonraki tam saat. */
function nextFullHour(now: Date): Date {
  const next = new Date(now);
  next.setMinutes(0, 0, 0);
  next.setHours(next.getHours() + 1);
  return next;
}

/** Seçilebilen son gün; ötesini sunucu reddeder (`MAX_YEAR`). */
const LAST_DAY = new Date(MAX_YEAR, 11, 31);

function startOfToday(now: Date): Date {
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

/** Tarih seçilince saat korunur, saat seçilince tarih korunur. */
function merge(base: Date, picked: Date, mode: Mode): Date {
  const result = new Date(base);
  if (mode === "date") result.setFullYear(picked.getFullYear(), picked.getMonth(), picked.getDate());
  else result.setHours(picked.getHours(), picked.getMinutes(), 0, 0);
  return result;
}

/**
 * Native tarih ve saat seçici. Android'de seçici bir diyalog açar ve seçimle kapanır; iOS'ta
 * ekranda açık kalır, "Tamam" ile kapanır. Geçmiş gün seçtirilmez; aynı gün geçmiş saat formda
 * doğrulanır (seçici saatte alt sınır uygulamıyor).
 */
export function DateTimeField({
  value,
  error,
  onChange,
}: {
  value: Date | null;
  error?: string;
  onChange: (value: Date) => void;
}) {
  const shared = useSharedStyles();
  const styles = useStyles();
  const theme = useTheme();
  const [mode, setMode] = useState<Mode | null>(null);
  const now = new Date();
  const base = value ?? nextFullHour(now);

  /** Açık klavye iOS'ta seçiciyi örter; önce kapatılır (#492). */
  const open = (next: Mode) => {
    Keyboard.dismiss();
    setMode(next);
  };

  const onValueChange = (_event: DateTimePickerChangeEvent, picked: Date) => {
    if (!mode) return;
    if (Platform.OS === "android") setMode(null);
    onChange(merge(base, picked, mode));
  };

  return (
    <View style={styles.field}>
      <Text style={styles.label}>Başlangıç</Text>
      <Text style={value ? styles.value : shared.infoText}>
        {value ? formatDateTime(value, now) : "Tarih ve saat seçilmedi"}
      </Text>
      <View style={styles.buttons}>
        <Pressable
          style={[shared.secondaryButton, styles.button]}
          accessibilityRole="button"
          accessibilityLabel="Tarih seç"
          onPress={() => open("date")}
        >
          <Text style={shared.secondaryButtonText}>Tarih seç</Text>
        </Pressable>
        <Pressable
          style={[shared.secondaryButton, styles.button]}
          accessibilityRole="button"
          accessibilityLabel="Saat seç"
          onPress={() => open("time")}
        >
          <Text style={shared.secondaryButtonText}>Saat seç</Text>
        </Pressable>
      </View>
      {mode ? (
        <>
          <DateTimePicker
            value={base}
            mode={mode}
            display={Platform.OS === "ios" ? "spinner" : "default"}
            minimumDate={mode === "date" ? startOfToday(now) : undefined}
            maximumDate={mode === "date" ? LAST_DAY : undefined}
            locale="tr-TR"
            is24Hour
            // Verilmezse iOS seçiciyi telefonun temasıyla çizer (#492).
            themeVariant={theme.isDark ? "dark" : "light"}
            onValueChange={onValueChange}
            onDismiss={() => setMode(null)}
          />
          {Platform.OS === "ios" ? (
            <Pressable
              style={shared.primaryButton}
              accessibilityRole="button"
              accessibilityLabel="Seçimi bitir"
              onPress={() => {
                // iOS seçicisi kaydırılmadan "Tamam"a basılırsa önerilen zaman seçilmiş sayılır.
                if (!value) onChange(base);
                setMode(null);
              }}
            >
              <Text style={shared.primaryButtonText}>Tamam</Text>
            </Pressable>
          ) : null}
        </>
      ) : null}
      {error ? (
        <Text style={shared.errorText} accessibilityRole="alert">
          {error}
        </Text>
      ) : null}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    field: {
      gap: theme.spacing[2],
    },
    label: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
    },
    value: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    buttons: {
      flexDirection: "row",
      gap: theme.spacing[2],
    },
    button: {
      flex: 1,
    },
  }),
);
