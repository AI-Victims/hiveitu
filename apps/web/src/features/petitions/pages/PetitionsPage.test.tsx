import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PetitionApiError } from "../errors";
import { makePetition } from "../testData";
import { PetitionsPage } from "./PetitionsPage";

const hooks = vi.hoisted(() => ({
  useCourseSearch: vi.fn(),
  useIsStudent: vi.fn(),
  usePetitions: vi.fn(),
  useSignPetition: vi.fn(),
  useWithdrawSignature: vi.fn(),
}));

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  ...hooks,
}));

function idleMutation(overrides: Record<string, unknown> = {}) {
  return { mutate: vi.fn(), reset: vi.fn(), isPending: false, variables: undefined, error: null, ...overrides };
}

function render(path = "/petitions") {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/petitions" element={<PetitionsPage />} />
        <Route path="/embed/petitions" element={<PetitionsPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("PetitionsPage", () => {
  beforeEach(() => {
    hooks.useCourseSearch.mockReturnValue({ isError: false, data: undefined });
    hooks.useIsStudent.mockReturnValue({ data: true });
    hooks.useSignPetition.mockReturnValue(idleMutation());
    hooks.useWithdrawSignature.mockReturnValue(idleMutation());
  });

  it("dilekçeleri imza sayısı ve tek tık imza düğmesiyle listeler", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: {
        items: [
          makePetition({ id: 1, title: "Kontenjan artsın", signature_count: 3 }),
          makePetition({ id: 2, title: "Şube açılsın", signature_count: 12, my_signature: true }),
        ],
        next_cursor: null,
      },
    });

    const html = render();

    expect(hooks.usePetitions).toHaveBeenCalledWith(null, null);
    expect(html).toContain('href="/petitions/2"');
    expect(html).toContain("Kontenjan artsın");
    expect(html).toContain("Şube açılsın");
    expect(html).toContain("<strong>12</strong> imza");
    expect(html).toContain("İmzala");
    expect(html).toContain("İmzayı geri çek");
  });

  it("tür filtresini ve Yeni dilekçe bağlantısını gösterir", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [], next_cursor: null },
    });

    const html = render();

    for (const label of ["Tümü", "Kontenjan artırma", "Yeni şube açılması", "Açılmayan ders"]) {
      expect(html).toContain(label);
    }
    expect(html).toContain('aria-label="Dilekçe türü"');
    expect(html).toContain('href="/petitions/new"');
    expect(html).toContain("Henüz dilekçe yok<");
    expect(html).toContain('data-testid="empty-illustration-petitions"');
    expect(html).toContain("Dilekçe yaz");
  });

  it("?course_id= ile yalnızca o dersin dilekçelerini ister", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [], next_cursor: null },
    });

    const html = render("/petitions?course_id=10");

    expect(hooks.usePetitions).toHaveBeenLastCalledWith(null, 10);
    expect(html).toContain("Yalnızca seçili dersin dilekçeleri");
    expect(html).toContain("Bu ders için henüz dilekçe açılmamış");
  });

  it("geçersiz course_id filtresi yok sayılır", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [], next_cursor: null },
    });

    render("/petitions?course_id=abc");

    expect(hooks.usePetitions).toHaveBeenLastCalledWith(null, null);
  });

  it("embed modunda Yeni dilekçe bağlantısı /embed altında kalır", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [], next_cursor: null },
    });

    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [makePetition({ id: 5 })], next_cursor: null },
    });
    const html = render("/embed/petitions");
    expect(html).toContain('href="/embed/petitions/new"');
    expect(html).toContain('href="/embed/petitions/5"');
  });

  it("yüklenirken ve hata durumunda mesaj gösterir", () => {
    hooks.usePetitions.mockReturnValue({ isPending: true, isError: false });
    expect(render()).toContain("Dilekçeler yükleniyor");

    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: true,
      error: new Error("x"),
      refetch: vi.fn(),
    });
    const html = render();
    expect(html).toContain("Dilekçeler yüklenemedi.");
    expect(html).toContain("Tekrar dene");
  });

  it.each([
    [401, "Giriş yapmanız gerekiyor", false],
    [403, "Bu sayfaya erişiminiz yok", false],
    [503, "Hizmet şu an kullanılamıyor", true],
  ])("liste %i hatasında durumuna uygun mesaj gösterir", (status, title, retry) => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: true,
      error: new PetitionApiError("mesaj", status, null),
      refetch: vi.fn(),
    });

    const html = render();

    expect(html).toContain(title);
    expect(html.includes("Tekrar dene")).toBe(retry);
  });

  it("imza hatasını ve işlemdeki dilekçenin düğmesini devre dışı gösterir", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [makePetition({ id: 4 })], next_cursor: null },
    });
    hooks.useSignPetition.mockReturnValue(
      idleMutation({ isPending: true, variables: 4, error: new Error("Bu dilekçeyi zaten imzaladınız.") }),
    );

    const html = render();

    expect(html).toContain("Bu dilekçeyi zaten imzaladınız.");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>İmzala/);
  });

  it("ders seçiliyken boş durum o dersi söyler; yazma bağlantısı embed altında kalır (#464)", () => {
    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: false,
      data: { items: [], next_cursor: null },
    });

    const html = render("/embed/petitions?course_id=42");

    expect(html).toContain("Bu ders için henüz dilekçe açılmamış");
    expect(html.match(/href="\/embed\/petitions\/new"/g)).toHaveLength(2);
  });

  it.each([false, undefined])(
    "dilekçe açamayan ya da rolü bilinmeyen (%s) hesaba boş listede Dilekçe yaz önerilmez (#464)",
    (isStudent) => {
      hooks.useIsStudent.mockReturnValue({ data: isStudent });
      hooks.usePetitions.mockReturnValue({
        isPending: false,
        isError: false,
        data: { items: [], next_cursor: null },
      });

      const html = render();

      expect(html).toContain("Henüz dilekçe yok<");
      expect(html).not.toContain("Dilekçe yaz");
      expect(html).not.toContain("siz açabilirsiniz");
    },
  );

  it("yüklenirken ve hatada boş durum göstermez (#464)", () => {
    hooks.usePetitions.mockReturnValue({ isPending: true, isError: false, data: undefined });
    expect(render()).not.toContain("empty-illustration");

    hooks.usePetitions.mockReturnValue({
      isPending: false,
      isError: true,
      error: new PetitionApiError("Sunucu hatası", 500, "INTERNAL"),
      data: undefined,
    });
    expect(render()).not.toContain("empty-illustration");
  });
});
