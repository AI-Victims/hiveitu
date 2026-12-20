/** Giriş ve kayıt ekranlarının ortak parçaları: düzen, alan, buton ve bildirim kutusu. */
import type { ReactNode } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextInputProps,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { createStyles, useTheme } from "@/theme";

export function AuthLayout({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  const styles = useStyles();
  return (
    <SafeAreaView style={styles.safeArea}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <Text style={styles.title} accessibilityRole="header">
            {title}
          </Text>
          <Text style={styles.description}>{description}</Text>
          <View style={styles.form}>{children}</View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

interface FormFieldProps extends Omit<TextInputProps, "style" | "accessibilityLabel"> {
  label: string;
  error?: string;
}

export function FormField({ label, error, ...input }: FormFieldProps) {
  const theme = useTheme();
  const styles = useStyles();
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        {...input}
        accessibilityLabel={label}
        accessibilityHint={error}
        style={[styles.input, error ? styles.inputError : null]}
        placeholderTextColor={theme.colors.textSecondary}
      />
      {error ? <Text style={styles.fieldError}>{error}</Text> : null}
    </View>
  );
}

export function PrimaryButton({
  label,
  loading = false,
  disabled = false,
  onPress,
}: {
  label: string;
  loading?: boolean;
  disabled?: boolean;
  onPress: () => void;
}) {
  const theme = useTheme();
  const styles = useStyles();
  const inactive = disabled || loading;
  return (
    <Pressable
      style={[styles.button, inactive ? styles.buttonDisabled : null]}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: inactive, busy: loading }}
      disabled={inactive}
      onPress={onPress}
    >
      {loading ? (
        <ActivityIndicator color={theme.colors.primaryContrast} />
      ) : (
        <Text style={styles.buttonText}>{label}</Text>
      )}
    </Pressable>
  );
}

export function TextButton({
  label,
  disabled = false,
  onPress,
}: {
  label: string;
  disabled?: boolean;
  onPress: () => void;
}) {
  const styles = useStyles();
  return (
    <Pressable
      style={styles.textButton}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
    >
      <Text style={[styles.textButtonText, disabled ? styles.textButtonDisabled : null]}>
        {label}
      </Text>
    </Pressable>
  );
}

export type NoticeTone = "error" | "warning" | "success";

export function Notice({ tone, children }: { tone: NoticeTone; children: string }) {
  const theme = useTheme();
  const styles = useStyles();
  return (
    <View style={[styles.notice, { borderColor: theme.colors[tone] }]}>
      <Text style={styles.noticeText} accessibilityRole={tone === "error" ? "alert" : "text"}>
        {children}
      </Text>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    safeArea: { flex: 1, backgroundColor: theme.colors.background },
    flex: { flex: 1 },
    content: {
      flexGrow: 1,
      justifyContent: "center",
      padding: theme.spacing[4],
      gap: theme.spacing[2],
    },
    title: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.xl,
      fontWeight: theme.fontWeight.bold,
    },
    description: { color: theme.colors.textSecondary, fontSize: theme.fontSize.md },
    form: { marginTop: theme.spacing[4], gap: theme.spacing[3] },
    field: { gap: theme.spacing[1] },
    label: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.medium,
    },
    input: {
      minHeight: theme.minTouchTarget,
      borderWidth: 1,
      borderColor: theme.colors.border,
      borderRadius: theme.spacing[2],
      paddingHorizontal: theme.spacing[3],
      backgroundColor: theme.colors.surface,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    inputError: { borderColor: theme.colors.error },
    fieldError: { color: theme.colors.error, fontSize: theme.fontSize.sm },
    button: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      borderRadius: theme.spacing[2],
      paddingHorizontal: theme.spacing[4],
      backgroundColor: theme.colors.primary,
    },
    buttonDisabled: { opacity: 0.6 },
    buttonText: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
    textButton: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
    },
    textButtonText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    textButtonDisabled: { color: theme.colors.textSecondary },
    notice: {
      borderWidth: 1,
      borderLeftWidth: theme.spacing[1],
      borderRadius: theme.spacing[2],
      padding: theme.spacing[3],
      backgroundColor: theme.colors.surface,
    },
    noticeText: { color: theme.colors.textPrimary, fontSize: theme.fontSize.sm },
  }),
);
