import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { NewPetitionPage } from "./NewPetitionPage";

const hooks = vi.hoisted(() => ({
  useCreatePetition: vi.fn(),
  useCourseSearch: vi.fn(),
}));

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  ...hooks,
}));

function render(path = "/petitions/new") {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/petitions/new" element={<NewPetitionPage />} />
        <Route path="/embed/petitions/new" element={<NewPetitionPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("NewPetitionPage", () => {
  beforeEach(() => {
    hooks.useCreatePetition.mockReturnValue({ mutate: vi.fn(), isPending: false, error: null });
    hooks.useCourseSearch.mockReturnValue({ isError: false, data: undefined });
  });

  it("tür seçimi, ders araması ve metin alanlarını gösterir", () => {
    const html = render();

    expect(html).toContain("Dilekçe türü");
    for (const label of ["Kontenjan artırma", "Yeni şube açılması", "Açılmayan ders"]) {
      expect(html).toContain(label);
    }
    expect(html).toContain("Ders ara");
    expect(html).toContain("Gerekçe");
    expect(html).toContain("Başlık");
    expect(html).toContain("Dilekçe metni");
    expect(html).toContain("Yayımla");
    expect(hooks.useCourseSearch).toHaveBeenCalledWith("");
  });

  it("Vazgeç bağlantısı embed modunda listeye döner", () => {
    expect(render()).toContain('href="/petitions"');
    expect(render("/embed/petitions/new")).toContain('href="/embed/petitions"');
  });

  it("oluşturma hatasını gösterir", () => {
    hooks.useCreatePetition.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      error: new Error("Bu ders için zaten bir dilekçe açılmış."),
    });

    expect(render()).toContain("Bu ders için zaten bir dilekçe açılmış.");
  });
});
