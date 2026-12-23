// @vitest-environment jsdom
import { Button } from "@mui/material";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EMPTY_ILLUSTRATIONS, EmptyState } from "./EmptyState";

afterEach(cleanup);

describe("EmptyState", () => {
  it("başlığı, açıklamayı ve düğmeyi gösterir", () => {
    const onClick = vi.fn();
    render(
      <EmptyState
        illustration="listings"
        title="Henüz ilan yok"
        description="İlk ilanı siz açabilirsiniz."
        action={<Button onClick={onClick}>İlan ver</Button>}
      />,
    );

    expect(screen.getByRole("heading", { level: 2, name: "Henüz ilan yok" })).toBeTruthy();
    expect(screen.getByText("İlk ilanı siz açabilirsiniz.")).toBeTruthy();
    screen.getByRole("button", { name: "İlan ver" }).click();
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("açıklama ve düğme verilmezse yalnızca başlığı gösterir", () => {
    render(<EmptyState illustration="notifications" title="Henüz bildiriminiz yok" />);

    expect(screen.getByRole("status").textContent).toBe("Henüz bildiriminiz yok");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("çizimi ekran okuyucudan gizler, metni duyurur", () => {
    render(
      <EmptyState
        illustration="petitions"
        title="Henüz dilekçe yok"
        action={<Button>Dilekçe yaz</Button>}
      />,
    );

    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByTestId("empty-illustration-petitions").getAttribute("alt")).toBe("");
    const status = screen.getByRole("status");
    expect(within(status).getByRole("heading", { name: "Henüz dilekçe yok" })).toBeTruthy();
    expect(within(status).queryByRole("button")).toBeNull();
  });

  it("başlık düzeyi sayfanın sırasına uydurulabilir", () => {
    render(<EmptyState illustration="events" title="Bugün etkinlik yok" headingLevel="h3" />);

    const heading = screen.getByRole("heading", { level: 3, name: "Bugün etkinlik yok" });
    expect(getComputedStyle(heading).fontWeight).toBe("700");
  });

  it("her ekranın kendi çizimi vardır", () => {
    const sources = Object.values(EMPTY_ILLUSTRATIONS);

    expect(sources).toHaveLength(7);
    expect(new Set(sources).size).toBe(sources.length);
  });
});
