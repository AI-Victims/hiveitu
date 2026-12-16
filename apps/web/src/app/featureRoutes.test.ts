import { describe, expect, it } from "vitest";

import { createElement } from "react";

import { embedRoutes, featureRoutes } from "./featureRoutes";

describe("feature route discovery", () => {
  it("features/*/routes.tsx dosyalarını otomatik yükler", () => {
    expect(featureRoutes.length).toBeGreaterThan(0);
    expect(featureRoutes.some((route) => route.path === "auth/login")).toBe(true);
    expect(featureRoutes.some((route) => route.path === "verify-email")).toBe(true);
  });

  it("embed işaretli route'ları ayırır", () => {
    const routes = [
      { path: "catalog", element: createElement("div"), embed: true },
      { path: "auth/login", element: createElement("div") },
    ];
    expect(embedRoutes(routes).map((route) => route.path)).toEqual(["catalog"]);
  });
});
