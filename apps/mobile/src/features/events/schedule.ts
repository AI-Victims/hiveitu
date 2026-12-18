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
 * Etkinlikleri başlangıç gününe göre gruplar; gelen sıra (başlangıç sırası) korunur. Dün başlayıp
 * hâlâ süren bir etkinlik "Bugün" altına girer: takvim geçmiş günle açılmasın.
 */
export function groupByDay(events: CampusEvent[], now: Date): DaySection[] {
  const today = startOfDay(now);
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
