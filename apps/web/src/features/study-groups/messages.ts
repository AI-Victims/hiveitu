import type { components } from "@hiveitu/shared";

type GroupMessage = components["schemas"]["GroupMessageOut"];

const dateTimeFormatter = new Intl.DateTimeFormat("tr-TR", {
  dateStyle: "short",
  timeStyle: "short",
});

/**
 * Polling (`?since=`) ve eski sayfa (`cursor`) mesajlarını `id` üzerinden tekilleştirir.
 * ADR-0009 §1.5 gereği settle penceresindeki bir mesaj tekrar gelebilir ya da kaldırılan
 * (`is_removed: true`) olarak güncellenebilir; aynı `id` son gelenle güncellenir ve
 * mesajlar artan `id` sırasıyla (eskiden yeniye) döndürülür.
 */
export function mergeMessages(
  existing: readonly GroupMessage[],
  incoming: readonly GroupMessage[],
): GroupMessage[] {
  const byId = new Map<number, GroupMessage>();
  for (const message of existing) {
    byId.set(message.id, message);
  }
  for (const message of incoming) {
    byId.set(message.id, message);
  }
  return Array.from(byId.values()).sort((a, b) => a.id - b.id);
}

export function formatDateTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return iso;
  }
  return dateTimeFormatter.format(parsed);
}
