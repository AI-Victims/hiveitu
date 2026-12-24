import { describe, expect, it } from "vitest";

import routes from "./routes";

describe("petitions routes", () => {
  it("liste menüde, tüm sayfalar embed modunda açılır", () => {
    expect(routes.map((route) => route.path)).toEqual([
      "petitions",
      "petitions/new",
      "petitions/pdf",
      "petitions/:petitionId",
    ]);
    expect(routes[0]?.navLabel).toBe("Dilekçeler");
    expect(routes.slice(1).every((route) => route.navLabel === undefined)).toBe(true);
    expect(routes.every((route) => route.embed === true)).toBe(true);
  });
});
