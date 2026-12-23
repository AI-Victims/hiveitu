import { activityBadge, EARNED_AT } from "../__fixtures__/badges";
import { nextActivityBadge } from "../format";

const LEVELS: [number, string][] = [[1, "İlk Adım"], [5, "Kampüs Gezgini"], [10, "Kampüs Kâşifi"], [23, "Ayazağa Ustası"]];

function badges(visited: number) {
  return LEVELS.map(([threshold, name]) =>
    activityBadge(threshold, name, { earned_at: visited >= threshold ? EARNED_AT : null }),
  );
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
