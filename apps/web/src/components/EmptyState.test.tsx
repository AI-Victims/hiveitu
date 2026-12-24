// @vitest-environment jsdom
import { Button } from "@mui/material";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
    const { container } = render(
      <EmptyState illustration="notifications" title="Henüz bildiriminiz yok" />,
    );

    expect(screen.getByRole("heading", { name: "Henüz bildiriminiz yok" })).toBeTruthy();
    expect(container.textContent).toBe("Henüz bildiriminiz yok");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("çizimi ekran okuyucudan gizler, başlığı ve düğmeyi okutur", () => {
    render(
      <EmptyState
        illustration="petitions"
        title="Henüz dilekçe yok"
        action={<Button>Dilekçe yaz</Button>}
      />,
    );

    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByTestId("empty-illustration-petitions").getAttribute("alt")).toBe("");
    expect(screen.getByRole("heading", { name: "Henüz dilekçe yok" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Dilekçe yaz" })).toBeTruthy();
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

/** Ekran okuyucu, metniyle birlikte eklenen alanı atlayabilir; var olan alana sonradan yazılanı okur. */
describe("EmptyState duyurusu", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  const announced = () => screen.getByRole("status").textContent;
  const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));

  it("duyuru alanı boş eklenir, metin sonradan yazılır", () => {
    render(
      <EmptyState
        illustration="listings"
        title="Henüz ilan yok"
        description="İlk ilanı siz açabilirsiniz."
        action={<Button>İlan ver</Button>}
      />,
    );
    const status = screen.getByRole("status");
    expect(status.textContent).toBe("");

    wait(500);

    expect(screen.getByRole("status")).toBe(status);
    expect(announced()).toBe("Henüz ilan yok. İlk ilanı siz açabilirsiniz.");
  });

  it("metin duyurulduktan sonra alan boşalır, aynı metin iki kez okunmaz", () => {
    render(<EmptyState illustration="events" title="Bugün etkinlik yok" />);
    wait(500);
    expect(announced()).toBe("Bugün etkinlik yok.");

    wait(10_000);

    expect(announced()).toBe("");
    expect(screen.getByRole("heading", { name: "Bugün etkinlik yok" })).toBeTruthy();
  });

  it("süzgeç değişip metin yenilenince yenisini duyurur", () => {
    const { rerender } = render(<EmptyState illustration="events" title="Bugün etkinlik yok" />);
    wait(500);

    rerender(<EmptyState illustration="events" title="Seçili haftada etkinlik yok" />);
    wait(500);

    expect(announced()).toBe("Seçili haftada etkinlik yok.");
  });

  it("yalnızca düğme değişince yeniden duyurmaz", () => {
    const { rerender } = render(<EmptyState illustration="listings" title="Henüz ilan yok" />);
    wait(10_500);
    expect(announced()).toBe("");

    rerender(
      <EmptyState illustration="listings" title="Henüz ilan yok" action={<Button>İlan ver</Button>} />,
    );
    wait(500);

    expect(announced()).toBe("");
  });

  it("ekran kapanınca bekleyen duyuru kalmaz", () => {
    const { unmount } = render(<EmptyState illustration="listings" title="Henüz ilan yok" />);

    unmount();

    expect(vi.getTimerCount()).toBe(0);
  });
});
