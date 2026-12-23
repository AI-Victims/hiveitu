/* @vitest-environment jsdom */
/** #18: dar ekranda dokunma hedefi (≥ 44px) ve alt satıra inen tür filtrelerinin hizası. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { makePetition } from "../testData";
import { PetitionsPage } from "./PetitionsPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

describe("dilekçe listesinin dar ekran düzeni", () => {
  beforeEach(() => {
    vi.mocked(api.GET).mockResolvedValue({
      data: { items: [makePetition({ title: "Kontenjan artsın" })], next_cursor: null },
      response: new Response(null, { status: 200 }),
    } as never);
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/embed/petitions"]}>
          <PetitionsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
  });
  afterEach(cleanup);

  it("detaya götüren başlık en az 44px yüksekliktedir", async () => {
    const title = await screen.findByRole("link", { name: "Kontenjan artsın" });

    expect(getComputedStyle(title).minHeight).toBe("44px");
    // Yükseklik satır içi bağlantıya uygulanmaz.
    expect(getComputedStyle(title).display).toBe("inline-block");
  });

  it("büyüyen dokunma alanı çok satırlı başlığı alttaki yazıya yapıştırmaz", async () => {
    const style = getComputedStyle(await screen.findByRole("link", { name: "Kontenjan artsın" }));

    // Eksi dış boşluk kadar iç boşluk olmalı; yoksa sonraki satır başlığın üstüne kayar.
    expect([style.paddingTop, style.marginTop]).toEqual(["12px", "-12px"]);
    // Alttaki yazıya uzaklık 6px: daha fazlası o yazının altında kalır, dokunulamaz.
    expect([style.paddingBottom, style.marginBottom]).toEqual(["6px", "-6px"]);
  });

  it("alt satıra inen tür filtresi soldan boşluk bırakmaz", () => {
    const group = screen.getByRole("group", { name: "Dilekçe türü" });
    const filters = within(group).getAllByRole("button");

    expect(filters).toHaveLength(4);
    expect(filters.map((filter) => getComputedStyle(filter).marginLeft || "0px")).toEqual(
      filters.map(() => "0px"),
    );
    expect(getComputedStyle(group).gap).toBe("8px");
  });
});
