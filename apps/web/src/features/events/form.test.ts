import { describe, expect, it } from "vitest";

import {
  DESCRIPTION_MAX,
  MAX_YEAR,
  TITLE_MAX,
  emptyEventFormValues,
  eventToFormValues,
  fromLocalDateTimeInput,
  toCreatePayload,
  toLocalDateTimeInput,
  toUpdatePayload,
  validateEventForm,
  type EventFormValues,
} from "./form";
import { MANAGED_CLUB, OTHER_MANAGED_CLUB, STADIUM, localIso, makeEvent } from "./testFixtures";

function validValues(overrides: Partial<EventFormValues> = {}): EventFormValues {
  return {
    clubId: "10",
    locationId: "1",
    title: "  Algoritma Atölyesi  ",
    description: "  Dinamik programlama.  ",
    startsAt: "2026-12-21T10:00",
    endsAt: "2026-12-21T12:00",
    ...overrides,
  };
}

describe("events form helpers", () => {
  it("round-trips datetime-local values through ISO", () => {
    const iso = fromLocalDateTimeInput("2026-12-21T10:30");
    expect(iso).toBe(new Date(2026, 11, 21, 10, 30).toISOString());
    expect(toLocalDateTimeInput(iso as string)).toBe("2026-12-21T10:30");
    expect(fromLocalDateTimeInput("2026-02-30T10:00")).toBeNull();
    expect(fromLocalDateTimeInput("")).toBeNull();
    expect(toLocalDateTimeInput("geçersiz")).toBe("");
  });

  it("preselects the club only when exactly one is manageable", () => {
    expect(emptyEventFormValues([MANAGED_CLUB]).clubId).toBe("10");
    expect(emptyEventFormValues([MANAGED_CLUB, OTHER_MANAGED_CLUB]).clubId).toBe("");
  });

  it("reports required fields", () => {
    const errors = validateEventForm({
      clubId: "",
      locationId: "",
      title: "   ",
      description: "",
      startsAt: "",
      endsAt: "",
    });
    expect(errors).toEqual({
      clubId: "Kulüp seçin.",
      locationId: "Lokasyon seçin.",
      title: "Başlık girin.",
      startsAt: "Başlangıç tarihi ve saati seçin.",
      endsAt: "Bitiş tarihi ve saati seçin.",
    });
  });

  it("does not require a club when editing", () => {
    expect(validateEventForm(validValues({ clubId: "" }), { requireClub: false })).toEqual({});
  });

  it("enforces length limits and end after start", () => {
    const errors = validateEventForm(
      validValues({
        title: "a".repeat(TITLE_MAX + 1),
        description: "b".repeat(DESCRIPTION_MAX + 1),
        endsAt: "2026-12-21T10:00",
      }),
    );
    expect(errors.title).toBe(`Başlık en fazla ${TITLE_MAX} karakter olabilir.`);
    expect(errors.description).toBe(`Açıklama en fazla ${DESCRIPTION_MAX} karakter olabilir.`);
    expect(errors.endsAt).toBe("Bitiş, başlangıçtan sonra olmalı.");

    expect(validateEventForm(validValues({ title: "a".repeat(TITLE_MAX) }))).toEqual({});
    expect(validateEventForm(validValues({ startsAt: "2026-13-01T10:00" })).startsAt).toBe(
      "Geçerli bir tarih ve saat girin.",
    );
  });

  it("rejects dates after 2100 in UTC, like the API (#270)", () => {
    expect(MAX_YEAR).toBe(2100);
    const late = validateEventForm(
      validValues({ startsAt: "2101-01-01T10:00", endsAt: "2101-01-01T12:00" }),
    );
    expect(late.startsAt).toBe("Etkinlik tarihi 2100 yılından sonra olamaz.");
    expect(late.endsAt).toBe("Etkinlik tarihi 2100 yılından sonra olamaz.");

    const lateEnd = validateEventForm(
      validValues({ startsAt: "2100-12-30T10:00", endsAt: "2101-01-02T12:00" }),
    );
    expect(lateEnd.startsAt).toBeUndefined();
    expect(lateEnd.endsAt).toBe("Etkinlik tarihi 2100 yılından sonra olamaz.");

    expect(
      validateEventForm(validValues({ startsAt: "2100-12-30T10:00", endsAt: "2100-12-30T12:00" })),
    ).toEqual({});
  });

  it("builds a trimmed create payload with ISO dates", () => {
    expect(toCreatePayload(validValues())).toEqual({
      club_id: 10,
      location_id: 1,
      title: "Algoritma Atölyesi",
      description: "Dinamik programlama.",
      starts_at: new Date(2026, 11, 21, 10, 0).toISOString(),
      ends_at: new Date(2026, 11, 21, 12, 0).toISOString(),
    });
  });

  it("builds an update payload with only the changed fields", () => {
    const original = makeEvent({
      title: "Algoritma Atölyesi",
      description: "Dinamik programlama pratiği.",
      starts_at: localIso(2026, 11, 21, 10),
      ends_at: localIso(2026, 11, 21, 12),
    });
    const values = eventToFormValues(original);
    expect(values).toEqual({
      clubId: String(original.club.id),
      locationId: String(original.location.id),
      title: "Algoritma Atölyesi",
      description: "Dinamik programlama pratiği.",
      startsAt: "2026-12-21T10:00",
      endsAt: "2026-12-21T12:00",
    });
    expect(toUpdatePayload(values, original)).toEqual({});

    expect(
      toUpdatePayload(
        {
          ...values,
          title: " Yeni başlık ",
          locationId: String(STADIUM.id),
          endsAt: "2026-12-21T13:30",
        },
        original,
      ),
    ).toEqual({
      title: "Yeni başlık",
      location_id: STADIUM.id,
      ends_at: new Date(2026, 11, 21, 13, 30).toISOString(),
    });
  });
});
