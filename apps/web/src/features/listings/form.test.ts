import { describe, expect, it } from "vitest";

import {
  CAPACITY_MAX,
  DESCRIPTION_MAX,
  PLACE_MAX,
  REPORT_REASON_MAX,
  TITLE_MAX,
  categoryLabel,
  fromLocalDateTimeInput,
  isListingStarted,
  listingToFormValues,
  remainingSpots,
  toCreatePayload,
  toLocalDateTimeInput,
  toUpdatePayload,
  validateListingForm,
  validateReportReason,
  type ListingOut,
} from "./form";

function sampleListing(overrides: Partial<ListingOut> = {}): ListingOut {
  return {
    id: 7,
    category: "sport",
    title: "Halı saha maçı",
    description: "Eksik 2 kişi arıyoruz.",
    place: "İTÜ Stadyumu",
    starts_at: "2030-06-15T17:00:00Z",
    capacity: 10,
    participant_count: 4,
    status: "active",
    is_removed: false,
    author: { id: 1, full_name: "Ayşe Yılmaz" },
    can_manage: true,
    is_participant: false,
    participants: [],
    created_at: "2030-06-01T10:00:00Z",
    updated_at: "2030-06-01T10:00:00Z",
    ...overrides,
  };
}

describe("listings form helpers", () => {
  it("translates categories and computes remaining spots and started state", () => {
    expect(categoryLabel("sport")).toBe("Spor");
    expect(categoryLabel("game")).toBe("Oyun");
    expect(categoryLabel("other")).toBe("Diğer");

    expect(remainingSpots({ capacity: 10, participant_count: 8 })).toBe(2);
    expect(remainingSpots({ capacity: 2, participant_count: 5 })).toBe(0);

    const now = new Date("2026-12-16T12:00:00Z");
    expect(isListingStarted("2026-12-16T12:00:00Z", now)).toBe(true);
    expect(isListingStarted("2026-12-16T11:59:00Z", now)).toBe(true);
    expect(isListingStarted("2026-12-16T12:01:00Z", now)).toBe(false);
  });

  it("round-trips local datetime strings and rejects invalid calendar dates", () => {
    const iso = "2030-06-15T17:30:00.000Z";
    const local = toLocalDateTimeInput(iso);
    expect(local).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
    expect(fromLocalDateTimeInput(local)).toBe(iso);

    expect(fromLocalDateTimeInput("")).toBeNull();
    expect(fromLocalDateTimeInput("2030-02-30T12:00")).toBeNull();
    expect(fromLocalDateTimeInput("2030-13-01T12:00")).toBeNull();
  });

  it("validates required fields, lengths, future date, and capacity constraints", () => {
    const now = new Date("2026-12-16T12:00:00Z");
    const emptyErrors = validateListingForm(
      {
        category: "",
        title: "   ",
        place: "",
        startsAt: "",
        capacity: "0",
        description: "",
      },
      { now },
    );
    expect(emptyErrors.category).toBeTruthy();
    expect(emptyErrors.title).toBeTruthy();
    expect(emptyErrors.place).toBeTruthy();
    expect(emptyErrors.startsAt).toBeTruthy();
    expect(emptyErrors.capacity).toContain("1 ile 100");

    const pastLocal = toLocalDateTimeInput("2026-12-15T10:00:00Z");
    const limitErrors = validateListingForm(
      {
        category: "game",
        title: "a".repeat(TITLE_MAX + 1),
        place: "b".repeat(PLACE_MAX + 1),
        startsAt: pastLocal,
        capacity: String(CAPACITY_MAX + 1),
        description: "c".repeat(DESCRIPTION_MAX + 1),
      },
      { now },
    );
    expect(limitErrors.title).toContain(String(TITLE_MAX));
    expect(limitErrors.place).toContain(String(PLACE_MAX));
    expect(limitErrors.description).toContain(String(DESCRIPTION_MAX));
    expect(limitErrors.startsAt).toBe("İlanın zamanı gelecekte olmalıdır.");
    expect(limitErrors.capacity).toContain(String(CAPACITY_MAX));

    const minCapErrors = validateListingForm(
      {
        category: "sport",
        title: "Tenis",
        place: "Kort",
        startsAt: toLocalDateTimeInput("2030-06-15T17:00:00Z"),
        capacity: "2",
        description: "",
      },
      { now, minCapacity: 3 },
    );
    expect(minCapErrors.capacity).toBe(
      "Kapasite mevcut katılımcı sayısının (3) altına indirilemez.",
    );
  });

  it("builds create payload and minimal PATCH update diff without nulls", () => {
    const original = sampleListing();
    const initial = listingToFormValues(original);
    expect(toUpdatePayload(initial, original)).toEqual({});

    const updatedStarts = toLocalDateTimeInput("2030-06-16T18:30:00Z");
    const diff = toUpdatePayload(
      {
        ...initial,
        title: "  Yeni başlık  ",
        startsAt: updatedStarts,
      },
      original,
    );
    expect(diff).toEqual({
      title: "Yeni başlık",
      starts_at: "2030-06-16T18:30:00.000Z",
    });
    expect(Object.values(diff).some((v) => v === null)).toBe(false);

    const created = toCreatePayload({
      category: "other",
      title: "  Kahve buluşması ",
      place: "  MedC kafe ",
      startsAt: toLocalDateTimeInput("2030-07-01T14:00:00Z"),
      capacity: "6",
      description: "  Tanışma ",
    });
    expect(created).toEqual({
      category: "other",
      title: "Kahve buluşması",
      place: "MedC kafe",
      starts_at: "2030-07-01T14:00:00.000Z",
      capacity: 6,
      description: "Tanışma",
    });
  });

  it("validates report reason", () => {
    expect(validateReportReason("   ")).toBe("Bildirim gerekçesini yazın.");
    expect(validateReportReason("x".repeat(REPORT_REASON_MAX + 1))).toContain(
      String(REPORT_REASON_MAX),
    );
    expect(validateReportReason("Spam içerik")).toBeNull();
  });
});
