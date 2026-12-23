import { describe, expect, it } from "vitest";

import type { Badge } from "./api";
import { nextActivityBadge } from "./format";

const LEVELS: [number, string][] = [[1, "İlk Adım"], [5, "Kampüs Gezgini"], [10, "Kampüs Kâşifi"], [23, "Ayazağa Ustası"]];

function badges(visited: number): Badge[] {
  return LEVELS.map(([threshold, name]) => ({
    kind: "activity",
    name,
    location_id: null,
    category: null,
    threshold,
    earned_at: visited >= threshold ? "2026-12-12T09:00:00Z" : null,
    is_demo: false,
  }));
}

describe("nextActivityBadge", () => {
  it.each([
    [0, "İlk Adım", 1],
    [1, "Kampüs Gezgini", 4],
    [5, "Kampüs Kâşifi", 5],
    [10, "Ayazağa Ustası", 13],
  ])("%i lokasyonda sıradaki rozet %s, %i kaldı", (visited, name, remaining) => {
    const next = nextActivityBadge(badges(visited), visited);
    expect(next).toMatchObject({ remaining });
    expect(next?.badge.name).toBe(name);
  });

  it("23 lokasyonda hepsi kazanılmıştır", () => {
    expect(nextActivityBadge(badges(23), 23)).toBeNull();
  });

  it("listenin sırasına bağlı değildir", () => {
    expect(nextActivityBadge(badges(1).reverse(), 1)?.badge.name).toBe("Kampüs Gezgini");
  });
});
