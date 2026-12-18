/* @vitest-environment jsdom */
import { describe, expect, it } from "vitest";

import { EmbedLayout } from "../embed/EmbedLayout";
import { HandoffPage } from "../embed/HandoffPage";
import { router } from "./router";

describe("router", () => {
  it("handoff sayfasını embed düzeninde, NotFound'dan önce kaydeder", () => {
    const embed = router.routes.find((route) => route.path === "/embed");
    expect(embed).toBeDefined();
    expect((embed?.element as { type?: unknown } | undefined)?.type).toBe(EmbedLayout);

    const children = embed?.children ?? [];
    const handoffIndex = children.findIndex((route) => route.path === "handoff");
    const notFoundIndex = children.findIndex((route) => route.path === "*");

    expect(handoffIndex).toBeGreaterThanOrEqual(0);
    expect((children[handoffIndex]?.element as { type?: unknown } | undefined)?.type).toBe(
      HandoffPage,
    );
    expect(handoffIndex).toBeLessThan(notFoundIndex);
  });
});
