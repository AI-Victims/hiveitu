/* @vitest-environment jsdom */
/** #429 (FR-14, FR-17): açılmayan ders dilekçesinde "X / Y imza" ilerlemesi. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import type { Petition } from "../api";
import { makePetition } from "../testData";
import { PetitionDetailPage } from "./PetitionDetailPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const UNOFFERED: Partial<Petition> = {
  type: "unoffered_course",
  course_id: null,
  course_code: "BLG 999E",
  course_name: "Kuantum",
  signature_count: 12,
  signature_threshold: 20,
};

/** Sunucudaki dilekçe: imza ve geri çekme bunu değiştirir, detay isteği bunu döner. */
let stored: Petition;

function reply(data: unknown, status = 200) {
  return { data, response: new Response(null, { status }) } as never;
}

async function open(overrides: Partial<Petition>, path = "/petitions/1") {
  stored = makePetition(overrides);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/petitions/:petitionId" element={<PetitionDetailPage />} />
          <Route path="/embed/petitions/:petitionId" element={<PetitionDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByRole("article");
}

/** İmza satırı birden çok öğeye bölünür; ekranda görünen metin bütün olarak okunur. */
const pageText = () => screen.getByRole("article").textContent;
const progress = () => screen.queryByRole("progressbar");

describe("imza ilerlemesi", () => {
  beforeEach(() => {
    vi.mocked(api.GET).mockImplementation(((path: string) =>
      Promise.resolve(path === "/api/v1/users/me" ? reply({ id: 99 }) : reply(stored))) as never);
    vi.mocked(api.PUT).mockImplementation((() => {
      stored = { ...stored, my_signature: true, signature_count: stored.signature_count + 1 };
      return Promise.resolve(reply(stored));
    }) as never);
    vi.mocked(api.DELETE).mockImplementation((() => {
      stored = { ...stored, my_signature: false, signature_count: stored.signature_count - 1 };
      return Promise.resolve(reply(undefined, 204));
    }) as never);
  });

  afterEach(cleanup);

  it.each(["/petitions/1", "/embed/petitions/1"])(
    "eşik varken ve topluluk açılmamışken ilerlemeyi gösterir (%s)",
    async (path) => {
      await open(UNOFFERED, path);

      expect(pageText()).toContain("12 / 20 imza");
      const bar = screen.getByRole("progressbar", { name: "İmza ilerlemesi" });
      expect(bar.getAttribute("aria-valuenow")).toBe("60");
      expect(bar.getAttribute("aria-valuetext")).toBe("20 imzanın 12 tanesi toplandı");
      expect(pageText()).toContain("İmza eşiğine ulaşıldığında bu ders için bir topluluk açılır.");
    },
  );

  it("topluluk açıldıktan sonra eşik yükselse bile yalnızca imza sayısını gösterir", async () => {
    await open({ ...UNOFFERED, signature_count: 20, signature_threshold: 50, community_id: 42 });

    expect(pageText()).toContain("20 imza");
    expect(pageText()).not.toContain("/ 50");
    expect(progress()).toBeNull();
    expect(pageText()).toContain("İmza eşiğine ulaşıldı; bu ders için topluluk açıldı.");
  });

  it.each<[string, Partial<Petition>]>([
    ["eşik tanımlı değilken", { ...UNOFFERED, signature_threshold: null }],
    ["katalog dilekçesinde", { signature_count: 12, signature_threshold: null }],
  ])("%s bugünkü görünüm kalır", async (_case, overrides) => {
    await open(overrides);

    expect(pageText()).toContain("12 imza");
    expect(pageText()).not.toContain(" / ");
    expect(progress()).toBeNull();
  });

  it("sayı eşiği geçse de topluluk açılmadıysa çubuk dolu kalır ve ulaşıldı demez", async () => {
    await open({ ...UNOFFERED, signature_count: 23 });

    expect(pageText()).toContain("23 / 20 imza");
    expect(progress()?.getAttribute("aria-valuenow")).toBe("100");
    expect(pageText()).not.toContain("İmza eşiğine ulaşıldı;");
  });

  it("imzalayınca ve geri çekince güncellenir", async () => {
    await open(UNOFFERED);

    fireEvent.click(screen.getByRole("button", { name: "İmzala" }));
    const withdraw = await screen.findByRole("button", { name: "İmzayı geri çek" });
    expect(pageText()).toContain("13 / 20 imza · Siz imzaladınız");
    expect(progress()?.getAttribute("aria-valuenow")).toBe("65");

    fireEvent.click(withdraw);
    await screen.findByRole("button", { name: "İmzala" });
    expect(pageText()).toContain("12 / 20 imza");
    expect(progress()?.getAttribute("aria-valuenow")).toBe("60");
  });
});
