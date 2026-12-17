import { describe, expect, it } from "vitest";

import { embedRoutes, featureRoutes } from "../../app/featureRoutes";
import routes from "./routes";

describe("slides routes", () => {
  it("registers the three screens, all available in embed mode", () => {
    expect(routes.map((route) => route.path)).toEqual([
      "slides",
      "slides/courses/:courseId",
      "slides/courses/:courseId/documents/:documentId",
    ]);
    expect(routes.every((route) => route.embed === true)).toBe(true);
    expect(routes.filter((route) => route.navLabel).map((route) => route.navLabel)).toEqual([
      "Slayt Asistanı",
    ]);
  });

  it("is discovered by the central router", () => {
    const paths = embedRoutes(featureRoutes).map((route) => route.path);
    expect(paths).toContain("slides");
    expect(paths).toContain("slides/courses/:courseId/documents/:documentId");
  });
});
