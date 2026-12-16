import { describe, expect, it } from "vitest";

import type { StudyGroupMessage } from "./api";
import { formatDateTime, mergeMessages } from "./messages";

function makeMessage(
  id: number,
  body: string | null,
  isRemoved = false,
): StudyGroupMessage {
  return {
    id,
    group_id: 1,
    body,
    is_removed: isRemoved,
    author: { id: 10, full_name: "Ayşe Yılmaz" },
    created_at: "2026-12-16T10:00:00Z",
    updated_at: "2026-12-16T10:00:00Z",
  };
}

describe("mergeMessages", () => {
  it("deduplicates settle-window repeats and updates removed messages by id", () => {
    const existing = [makeMessage(2, "İlk mesaj"), makeMessage(3, "İkinci mesaj")];
    const incoming = [
      makeMessage(3, null, true),
      makeMessage(4, "Yeni mesaj"),
    ];

    const merged = mergeMessages(existing, incoming);
    expect(merged.map((m) => m.id)).toEqual([2, 3, 4]);
    expect(merged[1]?.is_removed).toBe(true);
    expect(merged[1]?.body).toBeNull();
    expect(merged[2]?.body).toBe("Yeni mesaj");
  });

  it("keeps ascending id order when prepending older cursor pages", () => {
    const existing = [makeMessage(5, "Sonraki"), makeMessage(6, "En yeni")];
    const olderPage = [makeMessage(1, "En eski"), makeMessage(2, "Eski")];

    const merged = mergeMessages(existing, olderPage);
    expect(merged.map((m) => m.id)).toEqual([1, 2, 5, 6]);
  });
});

describe("formatDateTime", () => {
  it("returns original input when timestamp is invalid", () => {
    expect(formatDateTime("not-a-date")).toBe("not-a-date");
  });
});
