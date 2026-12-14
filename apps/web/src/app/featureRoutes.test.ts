import { describe, expect, it } from "vitest";

import { featureRoutes } from "./featureRoutes";

describe("feature route discovery", () => {
  it("features/*/routes.tsx dosyalarını otomatik yükler", () => {
    expect(featureRoutes.length).toBeGreaterThan(0);
    expect(featureRoutes.some((route) => route.path === "auth/login")).toBe(true);
  });
});
