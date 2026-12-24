import { useCallback, useEffect, useRef, type ComponentRef } from "react";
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

/**
 * Dersler sekmesinin üstündeki bölüm seçici. Sekmeler ekrana sığmaz; seçim web sayfasından veya
 * menüden de değişebildiği için seçili sekme görünür alana (ortaya) kaydırılır (#472).
 */
export function SectionTabs({ sections, selectedKey, disabled, onSelect }: SectionTabsProps) {
  const styles = useStyles();
  const scrollRef = useRef<ComponentRef<typeof ScrollView>>(null);
  const tabLayouts = useRef<Record<string, { x: number; width: number }>>({});
  const barWidth = useRef(0);
  const contentWidth = useRef(0);

  const revealSelected = useCallback(() => {
    const tab = tabLayouts.current[selectedKey];
    if (!tab || !barWidth.current || !contentWidth.current) return;
    const centered = tab.x - (barWidth.current - tab.width) / 2;
    const max = Math.max(0, contentWidth.current - barWidth.current);
    scrollRef.current?.scrollTo({ x: Math.min(Math.max(0, centered), max), animated: true });
  }, [selectedKey]);
  useEffect(revealSelected, [revealSelected]);

  return (
    <ScrollView
      ref={scrollRef}
      testID="section-tabs"
      horizontal
      onLayout={(event) => {
        barWidth.current = event.nativeEvent.layout.width;
        revealSelected();
      }}
      onContentSizeChange={(width) => {
        contentWidth.current = width;
        revealSelected();
      }}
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
            onLayout={(event) => {
              const { x, width } = event.nativeEvent.layout;
              tabLayouts.current[section.key] = { x, width };
              if (selected) revealSelected();
            }}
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
