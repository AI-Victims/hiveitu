import { describe, expect, it } from "vitest";

import {
  addDays,
  dayHeading,
  eventsByLocation,
  formatEventRange,
  formatWeekLabel,
  groupEventsByDay,
  startOfWeek,
  timeRange,
  todayRange,
  weekRange,
} from "./schedule";
import { LIBRARY, STADIUM, localIso, makeEvent, toEventLocation } from "./testFixtures";

describe("events schedule helpers", () => {
  it("starts the week on Monday 00:00 local time", () => {
    // 23 Aralık 2026 Çarşamba
    expect(startOfWeek(new Date(2026, 11, 23, 15, 30))).toEqual(new Date(2026, 11, 21));
    // Pazartesi kendisi
    expect(startOfWeek(new Date(2026, 11, 21, 0, 0))).toEqual(new Date(2026, 11, 21));
    // Pazar bir önceki pazartesiye bağlanır
    expect(startOfWeek(new Date(2026, 11, 27, 23, 59))).toEqual(new Date(2026, 11, 21));
  });

  it("builds the from/to range of a week as ISO strings", () => {
    expect(weekRange(new Date(2026, 11, 21))).toEqual({
      from: new Date(2026, 11, 21).toISOString(),
      to: new Date(2026, 11, 28).toISOString(),
    });
    // Bugün (#367): yerel gece yarısından ertesi gece yarısına.
    expect(todayRange(new Date(2026, 11, 23, 15, 30))).toEqual({
      from: new Date(2026, 11, 23).toISOString(),
      to: new Date(2026, 11, 24).toISOString(),
    });
    expect(addDays(new Date(2026, 11, 28), 7)).toEqual(new Date(2027, 0, 4));
  });

  it("formats week labels and day headings in Turkish", () => {
    expect(formatWeekLabel(new Date(2026, 11, 21))).toBe("21 – 27 Aralık 2026");
    expect(formatWeekLabel(new Date(2026, 10, 30))).toBe("30 Kasım – 6 Aralık 2026");
    expect(formatWeekLabel(new Date(2026, 11, 28))).toBe("28 Aralık 2026 – 3 Ocak 2027");
    expect(dayHeading(new Date(2026, 11, 21, 10))).toBe("Pazartesi, 21 Aralık");
    expect(dayHeading(new Date(2026, 11, 27))).toBe("Pazar, 27 Aralık");
  });

  it("groups events by local start day, clamping earlier starts to the floor day", () => {
    const early = makeEvent({
      id: 1,
      starts_at: localIso(2026, 11, 20, 22, 0),
      ends_at: localIso(2026, 11, 21, 2, 0),
    });
    const monday = makeEvent({
      id: 2,
      starts_at: localIso(2026, 11, 21, 10, 0),
      ends_at: localIso(2026, 11, 21, 12, 0),
    });
    const wednesday = makeEvent({
      id: 3,
      starts_at: localIso(2026, 11, 23, 18, 0),
      ends_at: localIso(2026, 11, 23, 20, 0),
    });

    const sections = groupEventsByDay([early, monday, wednesday], new Date(2026, 11, 21));

    expect(sections.map((section) => section.title)).toEqual([
      "Pazartesi, 21 Aralık",
      "Çarşamba, 23 Aralık",
    ]);
    expect(sections[0]?.events.map((event) => event.id)).toEqual([1, 2]);
    expect(sections[1]?.events.map((event) => event.id)).toEqual([3]);
  });

  it("formats time ranges for same-day and multi-day events", () => {
    expect(
      timeRange(
        makeEvent({ starts_at: localIso(2026, 11, 21, 9, 5), ends_at: localIso(2026, 11, 21, 12) }),
      ),
    ).toBe("09:05–12:00");
    expect(
      timeRange(
        makeEvent({ starts_at: localIso(2026, 11, 21, 22), ends_at: localIso(2026, 11, 22, 2) }),
      ),
    ).toBe("21.12 22:00 – 22.12 02:00");
    expect(
      formatEventRange(
        makeEvent({ starts_at: localIso(2026, 11, 21, 10), ends_at: localIso(2026, 11, 21, 12) }),
      ),
    ).toBe("Pazartesi, 21 Aralık 2026 · 10:00–12:00");
    expect(
      formatEventRange(
        makeEvent({ starts_at: localIso(2026, 11, 21, 22), ends_at: localIso(2026, 11, 22, 2) }),
      ),
    ).toBe("Pazartesi, 21 Aralık 2026 22:00 – Salı, 22 Aralık 2026 02:00");
  });

  it("indexes events by location id preserving order", () => {
    const a = makeEvent({ id: 1, location: toEventLocation(LIBRARY) });
    const b = makeEvent({ id: 2, location: toEventLocation(STADIUM) });
    const c = makeEvent({ id: 3, location: toEventLocation(LIBRARY) });

    const byLocation = eventsByLocation([a, b, c]);

    expect(byLocation.get(LIBRARY.id)?.map((event) => event.id)).toEqual([1, 3]);
    expect(byLocation.get(STADIUM.id)?.map((event) => event.id)).toEqual([2]);
    expect(byLocation.get(999)).toBeUndefined();
  });
});
