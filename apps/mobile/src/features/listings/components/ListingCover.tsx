import { Image, type ImageSourcePropType, type StyleProp, StyleSheet, View, type ViewStyle } from "react-native";

import { createStyles } from "@/theme";

import type { ListingCategory } from "../form";

/** Web'deki SVG'lerin aynısı (`apps/web/src/features/listings/assets`); React Native SVG açamadığı için PNG. */
const IMAGES: Record<ListingCategory, ImageSourcePropType> = {
  sport: require("../assets/sport.png"),
  game: require("../assets/game.png"),
  other: require("../assets/other.png"),
};

/**
 * Kategorinin hazır görseli (#462). Yalnızca süs: kategori metin olarak da yazar, ekran okuyucu atlar.
 * Görsel yüklenemezse yeri düz renk kalır.
 */
export function ListingCover({
  category,
  dimmed = false,
  style,
}: {
  category: ListingCategory;
  dimmed?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const styles = useStyles();
  return (
    <View style={[styles.cover, style]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Image
        testID={`listing-image-${category}`}
        source={IMAGES[category]}
        style={[styles.image, dimmed && styles.dimmed]}
        resizeMode="cover"
      />
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    cover: {
      width: "100%",
      aspectRatio: 8 / 3,
      overflow: "hidden",
      backgroundColor: theme.colors.border,
    },
    image: {
      width: "100%",
      height: "100%",
    },
    dimmed: {
      opacity: 0.45,
    },
  }),
);
