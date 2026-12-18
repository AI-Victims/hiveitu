import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PetitionApiError } from "../errors";
import { makePetition } from "../testData";
import { PetitionDetailPage } from "./PetitionDetailPage";

const hooks = vi.hoisted(() => ({
  usePetition: vi.fn(),
  useSignPetition: vi.fn(),
  useWithdrawSignature: vi.fn(),
}));

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  ...hooks,
}));

function idleMutation(overrides: Record<string, unknown> = {}) {
  return { mutate: vi.fn(), reset: vi.fn(), isPending: false, error: null, ...overrides };
}

function loaded(overrides: Parameters<typeof makePetition>[0] = {}) {
  return { isPending: false, isError: false, data: makePetition(overrides) };
}

function render(path = "/petitions/1") {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/petitions/:petitionId" element={<PetitionDetailPage />} />
        <Route path="/embed/petitions/:petitionId" element={<PetitionDetailPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("PetitionDetailPage", () => {
  beforeEach(() => {
    hooks.usePetition.mockReset();
    hooks.useSignPetition.mockReturnValue(idleMutation());
    hooks.useWithdrawSignature.mockReturnValue(idleMutation());
  });

  it("metni, imza sayısını, imzala düğmesini ve ders bağlantısını gösterir", () => {
    hooks.usePetition.mockReturnValue(loaded({ id: 1, signature_count: 7, course_id: 10 }));

    const html = render();

    expect(hooks.usePetition).toHaveBeenCalledWith(1);
    expect(html).toContain("BLG 101E kontenjanı artırılsın");
    expect(html).toContain("Kontenjan ilk gün doldu.");
    expect(html).toContain("<strong>7</strong> imza");
    expect(html).toMatch(/<button[^>]*aria-pressed="false"[^>]*>İmzala/);
    expect(html).toContain('href="/courses/10"');
    expect(html).toContain('href="/petitions"');
    expect(html).not.toContain("İmza eşiğine");
  });

  it("imzalanmış dilekçede geri çekme düğmesi çıkar", () => {
    hooks.usePetition.mockReturnValue(loaded({ my_signature: true }));

    const html = render();

    expect(html).toContain("İmzayı geri çek");
    expect(html).toContain("Siz imzaladınız");
  });

  it("açılmayan ders dilekçesinde eşik durumunu gösterir", () => {
    const unoffered = {
      type: "unoffered_course" as const,
      course_id: null,
      course_code: "BLG 999E",
      course_name: "Kuantum",
    };
    hooks.usePetition.mockReturnValue(loaded(unoffered));
    let html = render();
    expect(html).toContain("İmza eşiğine ulaşıldığında bu ders için bir topluluk açılır.");
    expect(html).not.toContain('href="/courses/');

    hooks.usePetition.mockReturnValue(loaded({ ...unoffered, community_id: 42 }));
    html = render("/embed/petitions/1");
    expect(html).toContain("İmza eşiğine ulaşıldı");
    expect(html).toContain('href="/embed/communities/42"');
    expect(html).toContain('href="/embed/petitions"');
  });

  it.each([
    [404, "Bulunamadı", "Dilekçe bulunamadı."],
    [401, "Giriş yapmanız gerekiyor", "giriş yapmalısınız"],
  ])("%i hatasında mesaj gösterir", (status, title, text) => {
    hooks.usePetition.mockReturnValue({
      isPending: false,
      isError: true,
      error: new PetitionApiError(
        status === 404 ? "Dilekçe bulunamadı." : "Bu işlem için giriş yapmalısınız.",
        status,
        null,
      ),
      refetch: vi.fn(),
    });

    const html = render();

    expect(html).toContain(title);
    expect(html).toContain(text);
    expect(html).not.toContain("Tekrar dene");
  });

  it("geçersiz kimlikte istek atmadan bulunamadı der", () => {
    const html = render("/petitions/abc");

    expect(hooks.usePetition).not.toHaveBeenCalled();
    expect(html).toContain("Dilekçe bulunamadı.");
  });

  it("imza hatasını gösterir ve işlem sürerken düğmeyi kapatır", () => {
    hooks.usePetition.mockReturnValue(loaded());
    hooks.useSignPetition.mockReturnValue(
      idleMutation({
        isPending: true,
        error: new PetitionApiError("Bu dilekçeyi zaten imzaladınız.", 409, "PETITION_ALREADY_SIGNED"),
      }),
    );

    const html = render();

    expect(html).toContain("Bu dilekçeyi zaten imzaladınız.");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>İmzala/);
  });
});
