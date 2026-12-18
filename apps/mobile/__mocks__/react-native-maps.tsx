/**
 * Jest'te `react-native-maps`'in native modülü yok (RNMapsAirModule). Node modülleri için
 * kökteki `__mocks__` Jest tarafından otomatik kullanılır: harita bir kap, her `Marker`
 * dokunulabilir bir düğme olur. Ekran testleri gerekirse kendi mock'unu tanımlar (#28).
 */
import type { ReactNode } from "react";
import { Pressable, View } from "react-native";

type MapViewProps = { children?: ReactNode; accessibilityLabel?: string; testID?: string };
type MarkerProps = { accessibilityLabel?: string; onPress?: () => void; testID?: string };

export default function MapView({ children, accessibilityLabel, testID }: MapViewProps) {
  return (
    <View testID={testID ?? "map-view"} accessibilityLabel={accessibilityLabel}>
      {children}
    </View>
  );
}

export function Marker({ accessibilityLabel, onPress, testID }: MarkerProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      onPress={onPress}
      testID={testID}
    />
  );
}
