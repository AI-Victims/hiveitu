import { fireEvent, render, screen } from "@testing-library/react-native";

import type { Listing } from "../api";
import { ListingCard } from "../components/ListingCard";

const NOW = new Date(2026, 11, 18, 9, 30);

function listing(overrides: Partial<Listing> = {}): Listing {
  return {
    id: 1,
    category: "sport",
    title: "Basket maçı",
    description: "",
    place: "Spor salonu",
    starts_at: new Date(2026, 11, 18, 18, 0).toISOString(),
    capacity: 10,
    participant_count: 8,
    status: "active",
    is_removed: false,
    author: { id: 7, full_name: "Ayşe Yılmaz" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: NOW.toISOString(),
    updated_at: NOW.toISOString(),
    ...overrides,
  };
}

const HIDDEN = { includeHiddenElements: true };

function renderCard(overrides: Partial<Listing> = {}, onPress = jest.fn()) {
  return render(<ListingCard listing={listing(overrides)} now={NOW} onPress={onPress} />);
}

test.each(["sport", "game", "other"] as const)("%s kategorisinin kendi görseli var", async (category) => {
  await renderCard({ category });

  expect(screen.getByTestId(`listing-image-${category}`, HIDDEN)).toBeOnTheScreen();
  expect(screen.getAllByTestId(/^listing-image-/, HIDDEN)).toHaveLength(1);
});

test("görsel ekran okuyucudan gizli; kart bütün bilgileri tek cümlede okur", async () => {
  await renderCard();

  expect(screen.queryByTestId("listing-image-sport")).toBeNull();
  expect(
    screen.getByRole("button", { name: "Basket maçı, Spor, Bugün 18:00, Spor salonu, 8/10 kişi" }),
  ).toBeOnTheScreen();
});

test("başlık, kategori, saat, yer ve kontenjan görünür", async () => {
  await renderCard();

  for (const text of ["Basket maçı", "Spor", "Bugün 18:00", "Spor salonu", "8/10 kişi", "2 boş yer"]) {
    expect(screen.getByText(text)).toBeOnTheScreen();
  }
});

test("büyük yazıda saat kesilmez, alt satıra geçer", async () => {
  await renderCard();

  expect(screen.getByText("Bugün 18:00").props.numberOfLines).toBeUndefined();
  expect(screen.getByText("Spor salonu").props.numberOfLines).toBe(1);
});

test("dolu ilanda boş yer olmadığı yazar", async () => {
  await renderCard({ participant_count: 10 });

  expect(screen.getByText("Boş yer yok")).toBeOnTheScreen();
});

test("iptal edilen ilanda boş yer yazmaz", async () => {
  await renderCard({ status: "cancelled" });

  expect(screen.getByText("İptal edildi")).toBeOnTheScreen();
  expect(screen.getByText("8/10 kişi")).toBeOnTheScreen();
  expect(screen.queryByText("2 boş yer")).toBeNull();
});

test("görsel yüklenemezse kart kullanılabilir kalır", async () => {
  const onPress = jest.fn();
  await renderCard({}, onPress);

  await fireEvent(screen.getByTestId("listing-image-sport", HIDDEN), "error", { nativeEvent: { error: "yok" } });

  expect(screen.getByText("Basket maçı")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button"));
  expect(onPress).toHaveBeenCalledTimes(1);
});
