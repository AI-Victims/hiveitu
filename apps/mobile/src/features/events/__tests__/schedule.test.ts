import type { CampusEvent } from "../api";
import {
  dayTitle,
  eventsByLocation,
  formatWeekLabel,
  groupByDay,
  shiftWeek,
  startOfWeek,
  timeRange,
  timeRangeWithDay,
  todayRange,
  weekRange,
} from "../schedule";

/** Cihazın saat diliminde verilen an (testler hangi dilimde koşarsa koşsun aynı sonucu verir). */
function at(day: number, hour: number, minute = 0): string {
  return new Date(2026, 11, day, hour, minute).toISOString();
}

function event(id: number, overrides: Partial<CampusEvent> = {}): CampusEvent {
  return {
    id,
    title: `Etkinlik ${id}`,
    description: "",
    starts_at: at(18, 10),
    ends_at: at(18, 12),
    status: "active",
    club: { id: 1, name: "Robotik Kulübü" },
    location: { id: 5, name: "MED", latitude: 41.105, longitude: 29.025 },
    can_manage: false,
    created_at: at(1, 9),
    updated_at: at(1, 9),
    ...overrides,
  };
}

const NOW = new Date(2026, 11, 18, 9, 30); // 18 Aralık 2026 Cuma

test("gün başlığı: bugün, yarın, sonra gün adıyla", () => {
  expect(dayTitle(new Date(2026, 11, 18, 23, 59), NOW)).toBe("Bugün");
  expect(dayTitle(new Date(2026, 11, 19, 0, 0), NOW)).toBe("Yarın");
  expect(dayTitle(new Date(2026, 11, 21, 8, 0), NOW)).toBe("21 Aralık Pazartesi");
  expect(dayTitle(new Date(2027, 0, 1, 8, 0), NOW)).toBe("1 Ocak Cuma");
});

test("etkinlikler başlangıç gününe göre, sırası korunarak gruplanır", () => {
  const events = [
    event(1, { starts_at: at(18, 10), ends_at: at(18, 11) }),
    event(2, { starts_at: at(18, 14), ends_at: at(18, 15) }),
    event(3, { starts_at: at(20, 9), ends_at: at(20, 10) }),
  ];

  const sections = groupByDay(events, NOW);

  expect(sections.map((s) => s.title)).toEqual(["Bugün", "20 Aralık Pazar"]);
  expect(sections[0].data.map((e) => e.id)).toEqual([1, 2]);
  expect(sections[1].data.map((e) => e.id)).toEqual([3]);
});

test("şu an süren, dün başlamış etkinlik 'Bugün' altında gösterilir", () => {
  const ongoing = event(1, { starts_at: at(17, 20), ends_at: at(18, 18) });

  expect(groupByDay([ongoing], NOW).map((s) => s.title)).toEqual(["Bugün"]);
});

test("saat aralığı: aynı gün kısa, farklı günlerde tarihli", () => {
  expect(timeRange(event(1, { starts_at: at(18, 9, 5), ends_at: at(18, 12) }))).toBe(
    "09:05–12:00",
  );
  expect(timeRange(event(1, { starts_at: at(18, 22), ends_at: at(19, 2) }))).toBe(
    "18.12 22:00 – 19.12 02:00",
  );
});

test("günlü saat aralığı: gün başta; farklı günlere yayılıyorsa tarih zaten yazar", () => {
  const now = new Date(2026, 11, 18, 9, 30);

  expect(timeRangeWithDay(event(1, { starts_at: at(18, 17), ends_at: at(18, 20) }), now)).toBe(
    "Bugün · 17:00–20:00",
  );
  expect(timeRangeWithDay(event(1, { starts_at: at(20, 14), ends_at: at(20, 16) }), now)).toBe(
    "20 Aralık Pazar · 14:00–16:00",
  );
  expect(timeRangeWithDay(event(1, { starts_at: at(18, 22), ends_at: at(19, 2) }), now)).toBe(
    "18.12 22:00 – 19.12 02:00",
  );
});

test("etkinlikler lokasyona göre toplanır", () => {
  const other = { id: 9, name: "Stadyum", latitude: 41.1, longitude: 29.02 };
  const byLocation = eventsByLocation([event(1), event(2, { location: other }), event(3)]);

  expect(byLocation.get(5)?.map((e) => e.id)).toEqual([1, 3]);
  expect(byLocation.get(9)?.map((e) => e.id)).toEqual([2]);
  expect(byLocation.get(1)).toBeUndefined();
});

describe("hafta yardımcıları (#371)", () => {
  test("hafta pazartesi başlar; pazar günü önceki pazartesiye döner", () => {
    expect(startOfWeek(new Date(2026, 11, 18, 9, 30))).toEqual(new Date(2026, 11, 14));
    expect(startOfWeek(new Date(2026, 11, 20, 23, 0))).toEqual(new Date(2026, 11, 14));
    expect(startOfWeek(new Date(2026, 11, 21, 0, 0))).toEqual(new Date(2026, 11, 21));
  });

  test("hafta ve gün aralığı yerel gece yarısından başlar", () => {
    const week = new Date(2026, 11, 14);
    expect(weekRange(week)).toEqual({
      from: week.toISOString(),
      to: new Date(2026, 11, 21).toISOString(),
    });
    expect(todayRange(new Date(2026, 11, 18, 9, 30))).toEqual({
      from: new Date(2026, 11, 18).toISOString(),
      to: new Date(2026, 11, 19).toISOString(),
    });
    expect(shiftWeek(week, -1)).toEqual(new Date(2026, 11, 7));
  });

  test("hafta etiketi web ile aynı kısa biçimde", () => {
    expect(formatWeekLabel(new Date(2026, 11, 14))).toBe("14 – 20 Aralık 2026");
    expect(formatWeekLabel(new Date(2026, 10, 30))).toBe("30 Kasım – 6 Aralık 2026");
    expect(formatWeekLabel(new Date(2026, 11, 28))).toBe("28 Aralık 2026 – 3 Ocak 2027");
  });

  test("hafta görünümünde aralıktan önce başlayan etkinlik haftanın ilk gününe girer", () => {
    const now = new Date(2026, 11, 30, 9, 0);
    const past = event(9, { starts_at: new Date(2026, 11, 6, 22).toISOString() });
    expect(groupByDay([past], now, new Date(2026, 11, 7)).map((s) => s.key)).toEqual(["2026-12-07"]);
  });
});
