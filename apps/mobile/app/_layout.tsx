import { PlusJakartaSans_400Regular } from "@expo-google-fonts/plus-jakarta-sans/400Regular";
import { PlusJakartaSans_500Medium } from "@expo-google-fonts/plus-jakarta-sans/500Medium";
import { PlusJakartaSans_600SemiBold } from "@expo-google-fonts/plus-jakarta-sans/600SemiBold";
import { PlusJakartaSans_700Bold } from "@expo-google-fonts/plus-jakarta-sans/700Bold";
import { QueryClientProvider } from "@tanstack/react-query";
import { useFonts } from "expo-font";
import { DarkTheme, DefaultTheme, Stack, ThemeProvider as NavigationThemeProvider } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useMemo, type ReactNode } from "react";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { createQueryClient } from "@/lib/queryClient";
import { SessionProvider, useSession } from "@/lib/session";
import { fontFaces, ThemeProvider, useTheme, useThemePreference } from "@/theme";

const queryClient = createQueryClient();

// Çıkışta önceki kullanıcının verisi önbellekte kalmasın.
function clearQueryCache() {
  queryClient.clear();
}

// Yalnızca kullanılan dört kalınlık yüklenir (#366); aile adları `fontFaces` ile aynıdır.
const FONT_FILES = {
  [fontFaces.regular]: PlusJakartaSans_400Regular,
  [fontFaces.medium]: PlusJakartaSans_500Medium,
  [fontFaces.semibold]: PlusJakartaSans_600SemiBold,
  [fontFaces.bold]: PlusJakartaSans_700Bold,
};

/** Kök düzen (HOT): provider'lar, tema ve oturum kapısı. */
export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts(FONT_FILES);
  // Fontlar yüklenene kadar açılış ekranı görünür kalır; yükleme başarısız olursa sistem
  // fontuyla devam edilir.
  if (!fontsLoaded && !fontError) return null;

  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <SessionProvider onSignedOut={clearQueryCache}>
            <ThemedNavigation>
              <RootNavigator />
            </ThemedNavigation>
          </SessionProvider>
        </QueryClientProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

/**
 * Seçili temayı (#362) gezinti kütüphanesine de verir: yığın başlıkları, ekran arka planları
 * ve geçişlerdeki zemin temaya uyar. Durum çubuğu yazıları koyu temada açık renktir.
 */
function ThemedNavigation({ children }: { children: ReactNode }) {
  const theme = useTheme();
  const { ready } = useThemePreference();
  const navigationTheme = useMemo(() => {
    const base = theme.isDark ? DarkTheme : DefaultTheme;
    return {
      ...base,
      dark: theme.isDark,
      colors: {
        ...base.colors,
        primary: theme.colors.primary,
        background: theme.colors.background,
        card: theme.colors.background,
        text: theme.colors.textPrimary,
        border: theme.colors.border,
        notification: theme.colors.error,
      },
      fonts: {
        regular: { fontFamily: fontFaces.regular, fontWeight: "normal" as const },
        medium: { fontFamily: fontFaces.medium, fontWeight: "normal" as const },
        bold: { fontFamily: fontFaces.bold, fontWeight: "normal" as const },
        heavy: { fontFamily: fontFaces.bold, fontWeight: "normal" as const },
      },
    };
  }, [theme]);

  // Saklanan tema okunana kadar açılış ekranı görünür kalır; yoksa cihaz teması kısa bir an
  // görünüp kullanıcının seçtiği temaya geçer.
  if (!ready) return null;

  return (
    <NavigationThemeProvider value={navigationTheme}>
      <StatusBar style={theme.isDark ? "light" : "dark"} />
      {children}
    </NavigationThemeProvider>
  );
}

/**
 * Oturum kapısı: girişliyken yalnızca sekmeler, değilken yalnızca giriş ekranı açılabilir.
 * Korunan bir route açılırsa `redirectTo` ile diğer taraftaki route gösterilir.
 */
function RootNavigator() {
  const { status } = useSession();
  // SecureStore okunurken hiçbir ekran gösterilmez (açılış ekranı görünür kalır).
  if (status === "loading") return null;
  const signedIn = status === "signedIn";

  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Protected guard={signedIn} redirectTo="(auth)/sign-in">
        <Stack.Screen name="(tabs)" />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn} redirectTo="(tabs)">
        <Stack.Screen name="(auth)/sign-in" />
      </Stack.Protected>
    </Stack>
  );
}
