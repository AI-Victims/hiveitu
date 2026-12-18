import { router } from "expo-router";
import { act, renderRouter, screen } from "expo-router/testing-library";
import { Text } from "react-native";

// `app/` route dosyası; authFlow.test.tsx'teki gibi feature import kuralının dışından yüklenir.
const ListingsLayout = jest.requireActual("../../../../app/(tabs)/listings/_layout");

function List() {
  return <Text>ilan listesi</Text>;
}

function Detail() {
  return <Text>ilan detayı</Text>;
}

test("detaya doğrudan açılınca (bildirim, profil) geri tuşu ilan listesine döner", async () => {
  await renderRouter(
    { "listings/_layout": ListingsLayout, "listings/index": List, "listings/[id]": Detail },
    { initialUrl: "/listings/12" },
  );

  expect(await screen.findByText("ilan detayı")).toBeOnTheScreen();
  expect(router.canGoBack()).toBe(true);

  await act(async () => router.back());

  expect(await screen.findByText("ilan listesi")).toBeOnTheScreen();
  expect(screen).toHavePathname("/listings");
});
