import { describe, expect, it } from "vitest";

import { UnreadNavBadge } from "./components/UnreadNavBadge";
import routes from "./routes";

describe("notifications routes", () => {
  it("Bildirimler menü öğesine okunmamış rozetini bağlar", () => {
    const route = routes.find((r) => r.path === "notifications");
    expect(route?.navLabel).toBe("Bildirimler");
    expect(route?.navBadge).toBe(UnreadNavBadge);
  });
});
