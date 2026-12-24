/** Takvim ve harita için saf yardımcılar. Tarihler cihazın saat diliminde gösterilir. */
import type { CampusEvent } from "./api";

const MONTHS = [
  "Ocak",
  "Şubat",
  "Mart",
  "Nisan",
  "Mayıs",
  "Haziran",
  "Temmuz",
  "Ağustos",
  "Eylül",
  "Ekim",
  "Kasım",
  "Aralık",
];
const WEEKDAYS = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];

export interface DaySection {
  key: string;
  title: string;
  data: CampusEvent[];
}

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

function addDays(date: Date, days: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

/** Haftanın pazartesisi 00:00 (yerel saat). */
export function startOfWeek(date: Date): Date {
  const mondayOffset = (date.getDay() + 6) % 7;
  return addDays(startOfDay(date), -mondayOffset);
}

export function shiftWeek(weekStart: Date, weeks: number): Date {
  return addDays(weekStart, weeks * 7);
}

/** `GET /events?from&to` için pazartesi 00:00 – sonraki pazartesi 00:00. */
export function weekRange(weekStart: Date): { from: string; to: string } {
  return { from: weekStart.toISOString(), to: addDays(weekStart, 7).toISOString() };
}

/** `GET /events?from&to` için bugünün 00:00'ı – yarının 00:00'ı. */
export function todayRange(now: Date): { from: string; to: string } {
  const today = startOfDay(now);
  return { from: today.toISOString(), to: addDays(today, 1).toISOString() };
}

function dayMonth(date: Date): string {
  return `${date.getDate()} ${MONTHS[date.getMonth()]}`;
}

/**
 * Kısa hafta etiketi (web ile aynı, #367/#371): aynı ay "14 – 20 Aralık 2026", farklı ay
 * "30 Kasım – 6 Aralık 2026"; yıl değişiyorsa iki tarafta da yıl yazılır.
 */
export function formatWeekLabel(weekStart: Date): string {
  const weekEnd = addDays(weekStart, 6);
  const end = `${dayMonth(weekEnd)} ${weekEnd.getFullYear()}`;
  if (weekStart.getFullYear() !== weekEnd.getFullYear()) {
    return `${dayMonth(weekStart)} ${weekStart.getFullYear()} – ${end}`;
  }
  if (weekStart.getMonth() !== weekEnd.getMonth()) return `${dayMonth(weekStart)} – ${end}`;
  return `${weekStart.getDate()} – ${end}`;
}

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

function clock(date: Date): string {
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

/** "Bugün", "Yarın" ya da "21 Aralık Pazartesi". */
export function dayTitle(date: Date, now: Date): string {
  const days = Math.round((startOfDay(date).getTime() - startOfDay(now).getTime()) / 86_400_000);
  if (days === 0) return "Bugün";
  if (days === 1) return "Yarın";
  return `${date.getDate()} ${MONTHS[date.getMonth()]} ${WEEKDAYS[date.getDay()]}`;
}

/**
 * Etkinlikleri başlangıç gününe göre gruplar; gelen sıra (başlangıç sırası) korunur. `floor`'dan
 * (varsayılan bugün) önce başlayıp hâlâ süren bir etkinlik `floor` gününe girer: takvim aralığın
 * dışındaki bir günle açılmasın. Hafta görünümünde `floor` haftanın pazartesisidir.
 */
export function groupByDay(events: CampusEvent[], now: Date, floor: Date = now): DaySection[] {
  const today = startOfDay(floor);
  const sections: DaySection[] = [];
  const byKey = new Map<string, DaySection>();
  for (const event of events) {
    const start = new Date(event.starts_at);
    const day = start < today ? today : start;
    const key = dayKey(day);
    let section = byKey.get(key);
    if (!section) {
      section = { key, title: dayTitle(day, now), data: [] };
      byKey.set(key, section);
      sections.push(section);
    }
    section.data.push(event);
  }
  return sections;
}

/** "09:05–12:00"; farklı günlere yayılıyorsa "18.12 22:00 – 19.12 02:00". */
export function timeRange(event: CampusEvent): string {
  const start = new Date(event.starts_at);
  const end = new Date(event.ends_at);
  if (dayKey(start) === dayKey(end)) return `${clock(start)}–${clock(end)}`;
  const date = (d: Date) => `${pad2(d.getDate())}.${pad2(d.getMonth() + 1)}`;
  return `${date(start)} ${clock(start)} – ${date(end)} ${clock(end)}`;
}

/** Gün başlığı olmayan listeler için: "26 Aralık Cumartesi · 14:00–16:00". */
export function timeRangeWithDay(event: CampusEvent, now: Date): string {
  const start = new Date(event.starts_at);
  const range = timeRange(event);
  // Farklı günlere yayılan aralıkta tarihler zaten yazar.
  return dayKey(start) === dayKey(new Date(event.ends_at))
    ? `${dayTitle(start, now)} · ${range}`
    : range;
}

/** Lokasyon kimliği → o lokasyondaki etkinlikler (gelen sırayla). */
export function eventsByLocation(events: CampusEvent[]): Map<number, CampusEvent[]> {
  const byLocation = new Map<number, CampusEvent[]>();
  for (const event of events) {
    const list = byLocation.get(event.location.id);
    if (list) list.push(event);
    else byLocation.set(event.location.id, [event]);
  }
  return byLocation;
}
