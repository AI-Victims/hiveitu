/* @vitest-environment jsdom */
/** #432 (FR-14, FR-17): dilekçe listesindeki kartta "X / Y imza" ilerlemesi. */
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Petition } from "../api";
import { makePetition } from "../testData";
import { PetitionCard } from "./PetitionCard";

const UNOFFERED: Partial<Petition> = {
  type: "unoffered_course",
  course_id: null,
  course_code: "BLG 999E",
  course_name: "Kuantum",
  signature_count: 4,
  signature_threshold: 5,
};

function open(overrides: Partial<Petition>) {
  render(
    <MemoryRouter>
      <PetitionCard
        petition={makePetition(overrides)}
        detailPath="/petitions/1"
        busy={false}
        onSign={vi.fn()}
        onWithdraw={vi.fn()}
      />
    </MemoryRouter>,
  );
  return screen.getByRole("article");
}

const progress = () => screen.queryByRole("progressbar");

describe("kartta imza ilerlemesi", () => {
  afterEach(cleanup);

  it("eşik varken ve topluluk açılmamışken ilerlemeyi gösterir", () => {
    const card = open(UNOFFERED);

    expect(card.textContent).toContain("4 / 5 imza");
    const bar = screen.getByRole("progressbar", { name: "İmza ilerlemesi" });
    expect(bar.getAttribute("aria-valuenow")).toBe("80");
    expect(bar.getAttribute("aria-valuetext")).toBe("5 imzanın 4 tanesi toplandı");
  });

  it.each<[string, Partial<Petition>]>([
    ["topluluk açıldıktan sonra", { ...UNOFFERED, community_id: 42 }],
    ["eşik tanımlı değilken", { ...UNOFFERED, signature_threshold: null }],
    ["katalog dilekçesinde", { signature_count: 4 }],
  ])("%s yalnızca imza sayısını gösterir", (_case, overrides) => {
    const card = open(overrides);

    expect(card.textContent).toContain("4 imza");
    expect(card.textContent).not.toContain("/ 5");
    expect(progress()).toBeNull();
  });

  it("sayı eşiği geçse de çubuk %100'ü aşmaz", () => {
    const card = open({ ...UNOFFERED, signature_count: 7 });

    expect(card.textContent).toContain("7 / 5 imza");
    expect(progress()?.getAttribute("aria-valuenow")).toBe("100");
  });

  it("detaydaki imza notunu ve canlı duyuruyu listeye taşımaz", () => {
    // Listede çok kart var: her sayı değişimi okunmasın; imza durumunu düğme zaten söylüyor.
    const card = open({ ...UNOFFERED, my_signature: true });

    expect(card.textContent).not.toContain("Siz imzaladınız");
    expect(card.querySelector("[aria-live]")).toBeNull();
  });
});
