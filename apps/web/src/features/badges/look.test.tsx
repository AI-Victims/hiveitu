/* @vitest-environment jsdom */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";

import { badgeLook } from "./look";

afterEach(cleanup);

it.each([
  [1, "ShoePrintIcon"],
  [5, "DirectionsWalkIcon"],
  [10, "MapSearchIcon"],
  [23, "CrownIcon"],
])("%i lokasyonluk aktivite rozetinin simgesi %s", (threshold, testId) => {
  const { Icon } = badgeLook({
    kind: "activity",
    name: "Rozet",
    location_id: null,
    category: null,
    threshold,
    earned_at: null,
    is_demo: false,
  });
  render(<Icon />);
  expect(screen.getByTestId(testId)).toBeTruthy();
});

it.each([
  ["library", "BookshelfIcon"],
  ["administration", "TownHallIcon"],
] as const)("%s kategorisinin simgesi mobildekiyle aynı: %s", (category, testId) => {
  const { Icon } = badgeLook({
    kind: "location",
    name: "Rozet",
    location_id: 1,
    category,
    threshold: null,
    earned_at: null,
    is_demo: false,
  });
  render(<Icon />);
  expect(screen.getByTestId(testId)).toBeTruthy();
});
