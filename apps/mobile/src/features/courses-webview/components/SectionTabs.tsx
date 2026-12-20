import { Pressable, ScrollView, StyleSheet, Text } from "react-native";

import { createStyles } from "@/theme";

import type { CourseSection } from "../sections";

export interface SectionTabsProps {
  sections: readonly CourseSection[];
  selectedKey: string;
  /** Web oturumu açılana kadar bölüm değiştirilemez (handoff kodu yarıda kalmasın). */
  disabled: boolean;
  onSelect: (section: CourseSection) => void;
}

/** Dersler sekmesinin üstündeki bölüm seçici. */
export function SectionTabs({ sections, selectedKey, disabled, onSelect }: SectionTabsProps) {
  const styles = useStyles();
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      style={styles.bar}
      contentContainerStyle={styles.content}
      accessibilityRole="tablist"
    >
      {sections.map((section) => {
        const selected = section.key === selectedKey;
        return (
          <Pressable
            key={section.key}
            accessibilityRole="tab"
            accessibilityLabel={section.label}
            accessibilityState={{ selected, disabled }}
            disabled={disabled}
            onPress={() => onSelect(section)}
            style={[styles.tab, selected && styles.tabSelected, disabled && styles.tabDisabled]}
          >
            <Text style={[styles.label, selected && styles.labelSelected]}>{section.label}</Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    bar: {
      flexGrow: 0,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
      backgroundColor: theme.colors.surface,
    },
    content: {
      paddingHorizontal: theme.spacing[2],
      gap: theme.spacing[1],
    },
    tab: {
      minHeight: theme.minTouchTarget,
      minWidth: theme.minTouchTarget,
      paddingHorizontal: theme.spacing[3],
      justifyContent: "center",
      borderBottomWidth: 2,
      borderBottomColor: "transparent",
    },
    tabSelected: {
      borderBottomColor: theme.colors.primary,
    },
    tabDisabled: {
      opacity: 0.5,
    },
    label: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.medium,
    },
    labelSelected: {
      color: theme.colors.primary,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
