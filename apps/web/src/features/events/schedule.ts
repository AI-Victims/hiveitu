/** Takvim ve harita için saf yardımcılar. Tarihler tarayıcının saat diliminde gösterilir. */
import type { EventOut } from "./types";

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
  events: EventOut[];
}

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

function clock(date: Date): string {
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

function dayMonth(date: Date): string {
  return `${date.getDate()} ${MONTHS[date.getMonth()]}`;
}

/** Takvim günü ekler; yaz saati geçişlerinde de gece yarısında kalır. */
export function addDays(date: Date, days: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

/** Verilen tarihin haftasının pazartesi 00:00'ı (yerel saat). */
export function startOfWeek(date: Date): Date {
  const mondayOffset = (date.getDay() + 6) % 7;
  return addDays(startOfDay(date), -mondayOffset);
}

/** `GET /events?from&to` için pazartesi 00:00 – sonraki pazartesi 00:00. */
export function weekRange(weekStart: Date): { from: string; to: string } {
  return { from: weekStart.toISOString(), to: addDays(weekStart, 7).toISOString() };
}

/**
 * Kısa hafta etiketi (#367): aynı ay "21 – 27 Aralık 2026", farklı ay "30 Kasım – 6 Aralık 2026";
 * yıl değişiyorsa iki tarafta da yıl yazılır.
 */
export function formatWeekLabel(weekStart: Date): string {
  const weekEnd = addDays(weekStart, 6);
  const end = `${dayMonth(weekEnd)} ${weekEnd.getFullYear()}`;
  if (weekStart.getFullYear() !== weekEnd.getFullYear()) {
    return `${dayMonth(weekStart)} ${weekStart.getFullYear()} – ${end}`;
  }
  if (weekStart.getMonth() !== weekEnd.getMonth()) {
    return `${dayMonth(weekStart)} – ${end}`;
  }
  return `${weekStart.getDate()} – ${end}`;
}

/** `GET /events?from&to` için bugünün 00:00'ı – yarının 00:00'ı (yerel saat). */
export function todayRange(now: Date): { from: string; to: string } {
  const today = startOfDay(now);
  return { from: today.toISOString(), to: addDays(today, 1).toISOString() };
}

/** "Pazartesi, 21 Aralık". */
export function dayHeading(date: Date): string {
  return `${WEEKDAYS[date.getDay()]}, ${dayMonth(date)}`;
}

function fullDay(date: Date): string {
  return `${dayHeading(date)} ${date.getFullYear()}`;
}

/**
 * Etkinlikleri başlangıç gününe göre gruplar; gelen sıra korunur. `floor`'dan önce başlayan
 * (aralığa önceki günden taşan) etkinlik `floor` gününe yazılır.
 */
export function groupEventsByDay(events: EventOut[], floor: Date): DaySection[] {
  const floorDay = startOfDay(floor);
  const sections: DaySection[] = [];
  const byKey = new Map<string, DaySection>();
  for (const event of events) {
    const start = new Date(event.starts_at);
    const day = start < floorDay ? floorDay : start;
    const key = dayKey(day);
    let section = byKey.get(key);
    if (!section) {
      section = { key, title: dayHeading(day), events: [] };
      byKey.set(key, section);
      sections.push(section);
    }
    section.events.push(event);
  }
  return sections;
}

/** "09:05–12:00"; farklı günlere yayılıyorsa "21.12 22:00 – 22.12 02:00". */
export function timeRange(event: Pick<EventOut, "starts_at" | "ends_at">): string {
  const start = new Date(event.starts_at);
  const end = new Date(event.ends_at);
  if (dayKey(start) === dayKey(end)) {
    return `${clock(start)}–${clock(end)}`;
  }
  const short = (date: Date) => `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}`;
  return `${short(start)} ${clock(start)} – ${short(end)} ${clock(end)}`;
}

/** Detay sayfası için tam tarih: "Pazartesi, 21 Aralık 2026 · 10:00–12:00". */
export function formatEventRange(event: Pick<EventOut, "starts_at" | "ends_at">): string {
  const start = new Date(event.starts_at);
  const end = new Date(event.ends_at);
  if (dayKey(start) === dayKey(end)) {
    return `${fullDay(start)} · ${clock(start)}–${clock(end)}`;
  }
  return `${fullDay(start)} ${clock(start)} – ${fullDay(end)} ${clock(end)}`;
}

/** Lokasyon kimliği → o lokasyondaki etkinlikler (gelen sırayla). */
export function eventsByLocation(events: EventOut[]): Map<number, EventOut[]> {
  const byLocation = new Map<number, EventOut[]>();
  for (const event of events) {
    const list = byLocation.get(event.location.id);
    if (list) {
      list.push(event);
    } else {
      byLocation.set(event.location.id, [event]);
    }
  }
  return byLocation;
}
