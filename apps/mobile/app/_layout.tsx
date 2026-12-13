import { QueryClientProvider } from "@tanstack/react-query";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { createQueryClient } from "@/lib/queryClient";
import { SessionProvider, useSession } from "@/lib/session";

const queryClient = createQueryClient();

// Çıkışta önceki kullanıcının verisi önbellekte kalmasın.
function clearQueryCache() {
  queryClient.clear();
}

/** Kök düzen (HOT): provider'lar ve oturum kapısı. */
export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <SessionProvider onSignedOut={clearQueryCache}>
          <StatusBar style="dark" />
          <RootNavigator />
        </SessionProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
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
