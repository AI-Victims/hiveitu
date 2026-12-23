import { fireEvent, render, screen } from "@testing-library/react-native";

import { EMPTY_ILLUSTRATIONS, EmptyState } from "../EmptyState";

test("başlığı, açıklamayı ve düğmeyi gösterir", async () => {
  const onPress = jest.fn();
  await render(
    <EmptyState
      illustration="listings"
      title="Henüz ilan yok"
      description="İlk ilanı sen aç."
      action={{ label: "İlan ver", onPress }}
    />,
  );

  expect(screen.getByRole("header", { name: "Henüz ilan yok" })).toBeOnTheScreen();
  expect(screen.getByText("İlk ilanı sen aç.")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "İlan ver" }));
  expect(onPress).toHaveBeenCalledTimes(1);
});

test("açıklama ve düğme verilmezse yalnızca başlığı gösterir", async () => {
  await render(<EmptyState illustration="notifications" title="Henüz bildiriminiz yok" />);

  expect(screen.getByRole("header", { name: "Henüz bildiriminiz yok" })).toBeOnTheScreen();
  expect(screen.queryByRole("button")).toBeNull();
});

test("çizim ekran okuyucudan gizlidir", async () => {
  await render(<EmptyState illustration="events" title="Bugün etkinlik yok" />);

  expect(screen.queryByTestId("empty-illustration-events")).toBeNull();
  expect(
    screen.getByTestId("empty-illustration-events", { includeHiddenElements: true }),
  ).toBeOnTheScreen();
});

test("düğmenin dokunma alanı en az 44pt'dir", async () => {
  await render(
    <EmptyState
      illustration="listings"
      title="Henüz ilan yok"
      action={{ label: "İlan ver", onPress: jest.fn() }}
    />,
  );

  expect(screen.getByRole("button", { name: "İlan ver" })).toHaveStyle({ minHeight: 44 });
});

test("native ekranların her birinin çizimi vardır", () => {
  expect(Object.keys(EMPTY_ILLUSTRATIONS).sort()).toEqual(["events", "listings", "notifications"]);
});
