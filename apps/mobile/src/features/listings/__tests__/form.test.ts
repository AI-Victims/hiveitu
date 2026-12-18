import {
  categoryLabel,
  formatListingTime,
  occupancyText,
  toListingCreate,
  validateListingForm,
  type ListingFormValues,
} from "../form";

const NOW = new Date(2026, 11, 18, 9, 30);

function values(overrides: Partial<ListingFormValues> = {}): ListingFormValues {
  return {
    category: "sport",
    title: "Halı saha maçı",
    place: "Stadyum yanı halı saha",
    description: "",
    capacity: "9",
    startsAt: new Date(2026, 11, 20, 18, 30),
    ...overrides,
  };
}

describe("validateListingForm", () => {
  test("geçerli formda hata yok", () => {
    expect(validateListingForm(values(), NOW)).toEqual({});
  });

  test("boş başlık ve yer, boşluklar kırpılarak reddedilir", () => {
    expect(validateListingForm(values({ title: "   ", place: " " }), NOW)).toEqual({
      title: "Başlık girin.",
      place: "Yer bilgisi girin.",
    });
  });

  test("uzunluk sınırları sözleşmeyle aynı", () => {
    expect(validateListingForm(values({ title: "a".repeat(120) }), NOW)).toEqual({});
    expect(validateListingForm(values({ title: "a".repeat(121) }), NOW).title).toBe(
      "Başlık en fazla 120 karakter olabilir.",
    );
    expect(validateListingForm(values({ place: "a".repeat(201) }), NOW).place).toBe(
      "Yer bilgisi en fazla 200 karakter olabilir.",
    );
    expect(validateListingForm(values({ description: "a".repeat(2001) }), NOW).description).toBe(
      "Açıklama en fazla 2000 karakter olabilir.",
    );
  });

  test.each(["", "0", "101", "2.5", "abc", "-3"])("kapasite %p reddedilir", (capacity) => {
    expect(validateListingForm(values({ capacity }), NOW).capacity).toBe(
      "Kapasite 1 ile 100 arasında bir tam sayı olmalı.",
    );
  });

  test.each(["1", "100", " 12 "])("kapasite %p kabul edilir", (capacity) => {
    expect(validateListingForm(values({ capacity }), NOW).capacity).toBeUndefined();
  });

  test("zaman seçilmemişse ya da geçmişteyse reddedilir", () => {
    expect(validateListingForm(values({ startsAt: null }), NOW).startsAt).toBe(
      "Başlangıç tarihi ve saati seçin.",
    );
    expect(validateListingForm(values({ startsAt: new Date(2026, 11, 18, 9, 0) }), NOW).startsAt).toBe(
      "İlanın zamanı gelecekte olmalı.",
    );
    expect(validateListingForm(values({ startsAt: NOW }), NOW).startsAt).toBe(
      "İlanın zamanı gelecekte olmalı.",
    );
  });
});

describe("toListingCreate", () => {
  test("metinleri kırpar, kapasiteyi sayıya ve zamanı ISO'ya çevirir", () => {
    const startsAt = new Date(2026, 11, 20, 18, 30);
    expect(
      toListingCreate(
        values({ title: "  Maç ", place: " Saha ", description: "  Top bende. ", capacity: " 9 ", startsAt }),
      ),
    ).toEqual({
      category: "sport",
      title: "Maç",
      place: "Saha",
      description: "Top bende.",
      capacity: 9,
      starts_at: startsAt.toISOString(),
    });
  });
});

describe("biçimlendirme", () => {
  test("kategori adları Türkçe", () => {
    expect(categoryLabel("sport")).toBe("Spor");
    expect(categoryLabel("game")).toBe("Oyun");
    expect(categoryLabel("other")).toBe("Diğer");
  });

  test("zaman bugün, yarın ya da tarihle yazılır", () => {
    expect(formatListingTime(new Date(2026, 11, 18, 18, 0).toISOString(), NOW)).toBe("Bugün 18:00");
    expect(formatListingTime(new Date(2026, 11, 19, 9, 5).toISOString(), NOW)).toBe("Yarın 09:05");
    expect(formatListingTime(new Date(2026, 11, 20, 14, 0).toISOString(), NOW)).toBe(
      "20 Aralık Pazar 14:00",
    );
  });

  test("doluluk açan kişi hariç katılımcı sayısıyla yazılır", () => {
    expect(occupancyText({ participant_count: 3, capacity: 10 })).toBe("3/10 kişi");
  });
});
