import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { router } from "expo-router";
import type { ReactNode } from "react";
import { act, renderRouter, screen } from "expo-router/testing-library";
import { Text } from "react-native";

// Yığının ilk ekranındaki üst çubuk (#362) kullanıcı adını sorgular; sorgu istemcisi gerekir.
const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

// `app/` route dosyaları; authFlow.test.tsx'teki gibi feature import kuralının dışından yüklenir.
const ProfileLayout = jest.requireActual("../../../../app/(tabs)/profile/_layout");
const badgesRoute = jest.requireActual("../../../../app/(tabs)/profile/badges");
const checkInRoute = jest.requireActual("../../../../app/(tabs)/profile/check-in");
const profileRoute = jest.requireActual("../../../../app/(tabs)/profile/index");

function Profile() {
  return <Text>profil</Text>;
}

function Badges() {
  return <Text>rozetlerim</Text>;
}

function CheckIn() {
  return <Text>check-in</Text>;
}

test("profil yığınının route dosyaları doğru ekranları gösterir", () => {
  const badges = jest.requireActual<typeof import("@/features/badges")>("@/features/badges");
  const profile = jest.requireActual<typeof import("@/features/profile")>("@/features/profile");

  expect(badgesRoute.default).toBe(badges.BadgesScreen);
  expect(checkInRoute.default).toBe(badges.CheckInScreen);
  expect(profileRoute.default).toBe(profile.ProfileScreen);
});

test("check-in'e doğrudan açılınca geri tuşu profile döner", async () => {
  await renderRouter(
    {
      "profile/_layout": ProfileLayout,
      "profile/index": Profile,
      "profile/badges": Badges,
      "profile/check-in": CheckIn,
    },
    { initialUrl: "/profile/check-in", wrapper },
  );

  expect(await screen.findByText("check-in")).toBeOnTheScreen();
  expect(router.canGoBack()).toBe(true);

  await act(async () => router.back());

  expect(await screen.findByText("profil")).toBeOnTheScreen();
  expect(screen).toHavePathname("/profile");
});
