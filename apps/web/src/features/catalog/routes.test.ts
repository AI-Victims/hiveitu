import { describe, expect, it } from "vitest";

import routes from "./routes";

describe("catalog routes", () => {
  it("registers /courses and /courses/:courseId with embed enabled", () => {
    expect(routes).toHaveLength(2);
    expect(routes[0]).toMatchObject({
      path: "courses",
      navLabel: "Ders Kataloğu",
      embed: true,
    });
    expect(routes[1]).toMatchObject({
      path: "courses/:courseId",
      embed: true,
    });
  });
});
