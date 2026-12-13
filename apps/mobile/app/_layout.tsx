import { Stack } from "expo-router";

// Geçici kök düzen (#6 adım 1). Provider'lar ve oturum kapısı adım 6'da eklenir.
export default function RootLayout() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
