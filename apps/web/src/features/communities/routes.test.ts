import { describe, expect, it } from "vitest";

import routes from "./routes";

describe("communities routes", () => {
  it("exposes community and thread routes with embed support", () => {
    expect(routes.map((route) => route.path)).toEqual([
      "communities",
      "courses/:courseId/community",
      "communities/:communityId",
      "communities/:communityId/threads/:threadId",
    ]);
    for (const route of routes) {
      expect(route.embed).toBe(true);
    }
    expect(routes[0]?.navLabel).toBe("Topluluklar");
  });
});
