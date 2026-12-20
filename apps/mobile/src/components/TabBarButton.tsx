import type { BottomTabBarButtonProps } from "expo-router/tabs";
import { useState } from "react";
import { Animated, Pressable, StyleSheet } from "react-native";

/** Basılıyken ikonun küçüldüğü oran. */
export const PRESSED_SCALE = 0.86;

/**
 * Alt sekme düğmesi (#366). Kütüphanenin varsayılan düğmesi Android'de ikonun çevresinde
 * büyük bir dalga (ripple) çiziyordu. Bunun yerine ikon basılınca kısa bir süre küçülür,
 * bırakılınca yaylanarak eski boyutuna döner: gölge yok, yalnızca küçük bir "tık" hissi.
 *
 * Erişilebilirlik özellikleri (rol, seçili durum, etiket) kütüphaneden geldiği gibi aktarılır.
 */
export function TabBarButton({
  children,
  style,
  onPressIn,
  onPressOut,
  // Varsayılan düğmeye özgü görsel ayarlar burada kullanılmaz.
  android_ripple: _ripple,
  pressColor: _pressColor,
  pressOpacity: _pressOpacity,
  hoverEffect: _hoverEffect,
  href: _href,
  ref: _ref,
  ...rest
}: BottomTabBarButtonProps) {
  const [scale] = useState(() => new Animated.Value(1));

  const springTo = (toValue: number) => {
    Animated.spring(scale, {
      toValue,
      useNativeDriver: true,
      speed: 40,
      bounciness: toValue === 1 ? 10 : 0,
    }).start();
  };

  return (
    <Pressable
      {...rest}
      style={style}
      onPressIn={(event) => {
        springTo(PRESSED_SCALE);
        onPressIn?.(event);
      }}
      onPressOut={(event) => {
        springTo(1);
        onPressOut?.(event);
      }}
    >
      <Animated.View style={[styles.content, { transform: [{ scale }] }]}>{children}</Animated.View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  content: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
});
