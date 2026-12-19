import { Stack, router } from "expo-router";
import { useRef, useState } from "react";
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

import { createStyles, useTheme } from "@/theme";

import { useCreateListing } from "../api";
import { DateTimeField } from "../components/DateTimeField";
import { useSharedStyles } from "../components/styles";
import { errorMessage } from "../errors";
import {
  CATEGORY_OPTIONS,
  DESCRIPTION_MAX,
  PLACE_MAX,
  TITLE_MAX,
  emptyListingForm,
  toListingCreate,
  validateListingForm,
  type ListingFormErrors,
  type ListingFormValues,
} from "../form";

/** Yeni ilan (T-07.3, FR-36). Açan kişi kapasiteye dahil değil; zaman gelecekte olmalı. */
export default function NewListingScreen() {
  const shared = useSharedStyles();
  const theme = useTheme();
  const styles = useStyles();
  const [values, setValues] = useState<ListingFormValues>(emptyListingForm);
  const [errors, setErrors] = useState<ListingFormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const create = useCreateListing();
  // Aynı anda iki basış iki ilan açmasın: mutation durumu bir sonraki render'a kadar güncellenmez.
  const submitting = useRef(false);

  const update = <K extends keyof ListingFormValues>(key: K, value: ListingFormValues[K]) => {
    setValues((current) => ({ ...current, [key]: value }));
    if (errors[key]) setErrors((current) => ({ ...current, [key]: undefined }));
  };

  const submit = () => {
    if (submitting.current) return;
    const found = validateListingForm(values, new Date());
    setErrors(found);
    setServerError(null);
    if (Object.keys(found).length > 0) return;
    submitting.current = true;
    create.mutate(toListingCreate(values), {
      onSuccess: (listing) =>
        router.replace({ pathname: "/listings/[id]", params: { id: String(listing.id) } }),
      onError: (error) => setServerError(errorMessage(error)),
      onSettled: () => {
        submitting.current = false;
      },
    });
  };

  return (
    <KeyboardAvoidingView style={shared.container} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <Stack.Screen options={{ title: "Yeni ilan" }} />
      {/* iOS'un sayı klavyesinde "Bitti" yok: kaydırınca klavye kapanır. */}
      <ScrollView
        testID="new-listing-form"
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
      >
        <View style={styles.field}>
          <Text style={styles.label}>Kategori</Text>
          <View style={styles.categories} accessibilityRole="radiogroup">
            {CATEGORY_OPTIONS.map(({ value, label }) => {
              const checked = values.category === value;
              return (
                <Pressable
                  key={value}
                  style={[styles.category, checked && styles.categoryActive]}
                  accessibilityRole="radio"
                  accessibilityLabel={label}
                  accessibilityState={{ checked }}
                  onPress={() => update("category", value)}
                >
                  <Text style={[styles.categoryText, checked && styles.categoryTextActive]}>{label}</Text>
                </Pressable>
              );
            })}
          </View>
        </View>

        <Field
          label="Başlık"
          value={values.title}
          error={errors.title}
          maxLength={TITLE_MAX}
          placeholder="Örn. Akşam halı saha maçı"
          onChangeText={(text) => update("title", text)}
        />
        <Field
          label="Yer"
          value={values.place}
          error={errors.place}
          maxLength={PLACE_MAX}
          placeholder="Örn. Stadyum yanı halı saha"
          onChangeText={(text) => update("place", text)}
        />
        <Field
          label="Kapasite"
          hint="Sen hariç kaç kişi katılabilir (1–100)"
          value={values.capacity}
          error={errors.capacity}
          keyboardType="number-pad"
          maxLength={3}
          onChangeText={(text) => update("capacity", text)}
        />
        <DateTimeField value={values.startsAt} error={errors.startsAt} onChange={(date) => update("startsAt", date)} />
        <Field
          label="Açıklama"
          hint="İsteğe bağlı"
          value={values.description}
          error={errors.description}
          maxLength={DESCRIPTION_MAX}
          multiline
          onChangeText={(text) => update("description", text)}
        />

        {serverError ? (
          <Text style={shared.errorText} accessibilityRole="alert">
            {serverError}
          </Text>
        ) : null}

        <Pressable
          style={[shared.primaryButton, create.isPending && shared.disabled]}
          accessibilityRole="button"
          accessibilityLabel="İlanı yayımla"
          accessibilityState={{ disabled: create.isPending, busy: create.isPending }}
          disabled={create.isPending}
          onPress={submit}
        >
          {create.isPending ? (
            <ActivityIndicator color={theme.colors.primaryContrast} />
          ) : (
            <Text style={shared.primaryButtonText}>İlanı yayımla</Text>
          )}
        </Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function Field({
  label,
  hint,
  error,
  ...input
}: { label: string; hint?: string; error?: string } & Omit<TextInputProps, "accessibilityLabel">) {
  const shared = useSharedStyles();
  const theme = useTheme();
  const styles = useStyles();
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      {hint ? <Text style={shared.infoText}>{hint}</Text> : null}
      <TextInput
        {...input}
        accessibilityLabel={label}
        style={[styles.input, input.multiline && styles.multiline, error ? styles.inputError : null]}
        placeholderTextColor={theme.colors.textSecondary}
      />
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
    content: {
      padding: theme.spacing[4],
      gap: theme.spacing[4],
    },
    field: {
      gap: theme.spacing[2],
    },
    label: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
    },
    input: {
      minHeight: theme.minTouchTarget,
      paddingHorizontal: theme.spacing[3],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    multiline: {
      minHeight: theme.minTouchTarget * 2,
      paddingTop: theme.spacing[2],
      textAlignVertical: "top",
    },
    inputError: {
      borderColor: theme.colors.error,
    },
    categories: {
      flexDirection: "row",
      gap: theme.spacing[2],
    },
    category: {
      flex: 1,
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    categoryActive: {
      borderColor: theme.colors.primary,
      backgroundColor: theme.colors.primary,
    },
    categoryText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.medium,
    },
    categoryTextActive: {
      color: theme.colors.primaryContrast,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
