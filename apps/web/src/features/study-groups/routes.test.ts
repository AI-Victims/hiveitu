import { describe, expect, it } from "vitest";

import routes from "./routes";

describe("study-groups routes", () => {
  it("exposes main and detail routes with embed support", () => {
    expect(routes).toHaveLength(2);
    expect(routes[0]?.path).toBe("study-groups");
    expect(routes[0]?.navLabel).toBe("Çalışma Grupları");
    expect(routes[0]?.embed).toBe(true);

    expect(routes[1]?.path).toBe("study-groups/:groupId");
    expect(routes[1]?.embed).toBe(true);
  });
});
