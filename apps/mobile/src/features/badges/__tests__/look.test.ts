import { activityBadge } from "../__fixtures__/badges";
import { badgeLook } from "../look";

test.each([
  [1, "shoe-print"],
  [5, "walk"],
  [10, "map-search"],
  [23, "crown"],
])("%i lokasyonluk aktivite rozetinin simgesi %s", (threshold, icon) => {
  expect(badgeLook(activityBadge(threshold, "Rozet")).icon).toBe(icon);
});
