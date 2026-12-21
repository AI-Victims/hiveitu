import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PetitionApiError } from "../api";
import { toApiError } from "../errors";
import { NewPetitionPage } from "./NewPetitionPage";

const hooks = vi.hoisted(() => ({
  useAiQuota: vi.fn(),
  useCreatePetition: vi.fn(),
  useCourseSearch: vi.fn(),
  usePetitionDraft: vi.fn(),
}));

function idleMutation(overrides: Record<string, unknown> = {}) {
  return { mutate: vi.fn(), reset: vi.fn(), isPending: false, isSuccess: false, error: null, ...overrides };
}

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
    hooks.useCreatePetition.mockReturnValue(idleMutation());
    hooks.usePetitionDraft.mockReturnValue(idleMutation());
    hooks.useCourseSearch.mockReturnValue({ isError: false, data: undefined });
    hooks.useAiQuota.mockReturnValue({ data: undefined });
  });

  const quota = (limit: number | null, remaining: number | null) => ({
    data: { limit, used: 0, remaining, resets_at: "2026-12-16T00:00:00Z" },
  });

  it("taslak düğmesinin altında kalan AI hakkını gösterir (#403)", () => {
    hooks.useAiQuota.mockReturnValue(quota(1000, 350));

    const html = render();

    expect(html).toContain("Bugünkü AI hakkınızdan kalan: %35 · Saat 03:00&#x27;te yenilenir");
    expect(html.indexOf("AI ile taslak oluştur")).toBeLessThan(html.indexOf("Bugünkü AI hakkınızdan"));
    expect(html.indexOf("Bugünkü AI hakkınızdan")).toBeLessThan(html.indexOf("Başlık"));
  });

  it("hak dolunca doldu der", () => {
    hooks.useAiQuota.mockReturnValue(quota(1000, 0));

    expect(render()).toContain("Bugünkü AI hakkınız doldu · Saat 03:00&#x27;te yenilenir");
  });

  it("sınır yoksa ya da veri gelmediyse satırı göstermez", () => {
    hooks.useAiQuota.mockReturnValue(quota(null, null));
    expect(render()).not.toContain("AI hakkınız");

    hooks.useAiQuota.mockReturnValue({ data: undefined });
    expect(render()).not.toContain("AI hakkınız");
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
    hooks.useCreatePetition.mockReturnValue(
      idleMutation({ error: new Error("Bu ders için zaten bir dilekçe açılmış.") }),
    );

    expect(render()).toContain("Bu ders için zaten bir dilekçe açılmış.");
  });

  it("AI taslak düğmesini gösterir", () => {
    const html = render();

    expect(html).toContain("AI ile taslak oluştur");
    expect(html).not.toContain("Taslak hazırlanıyor");
  });

  it("taslak beklenirken yükleniyor durumu gösterir ve düğmeleri kilitler", () => {
    hooks.usePetitionDraft.mockReturnValue(idleMutation({ isPending: true }));

    const html = render();

    expect(html).toContain("Taslak hazırlanıyor…");
    expect(html).toContain('role="status"');
    expect(html).toContain("bir dakika kadar sürebilir");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>.*Taslak hazırlanıyor…/s);
    expect(html).toMatch(/<button[^>]*type="submit"[^>]*disabled=""/);
  });

  it("taslak gelince düzenleme bilgisini gösterir", () => {
    hooks.usePetitionDraft.mockReturnValue(idleMutation({ isSuccess: true }));

    expect(render()).toContain("Yayımlamadan önce düzenleyebilirsiniz.");
  });

  it("503'te elle yazmaya devam mesajı gösterir, alanlar açık kalır", () => {
    hooks.usePetitionDraft.mockReturnValue(
      idleMutation({
        error: new PetitionApiError("Servis şu anda kullanılamıyor.", 503, "LLM_UNAVAILABLE"),
      }),
    );

    const html = render();

    expect(html).toContain("elle yazmaya devam edebilirsiniz");
    expect(html).toContain("MuiAlert-standardInfo");
    expect(html).toContain("Dilekçe metni");
    expect(html).not.toMatch(/<button[^>]*type="submit"[^>]*disabled=""/);
  });

  it("409'u ders alanının altında Türkçe gösterir", () => {
    hooks.usePetitionDraft.mockReturnValue(
      idleMutation({
        error: new PetitionApiError(
          "Bu ders için zaten bir dilekçe açılmış.",
          409,
          "PETITION_DUPLICATE_COURSE",
        ),
      }),
    );

    const html = render();

    expect(html).toMatch(/Mui-error[^]*Bu ders için zaten bir dilekçe açılmış\./);
    expect(html).not.toContain("En az 2 karakter yazın.");
  });

  it("422 alan hatasını ilgili alanda gösterir", () => {
    hooks.usePetitionDraft.mockReturnValue(
      idleMutation({
        error: new PetitionApiError("Gönderilen veriler geçersiz.", 422, "VALIDATION_ERROR", {
          fields: [{ loc: ["body", "reason"], msg: "String should have at least 1 character", type: "string_too_short" }],
        }),
      }),
    );

    const html = render();

    expect(html).toContain("Bu alan gerekli.");
    expect(html).not.toContain("Yapay zekâ taslağı bu gerekçeyle yazılır.");
    expect(html).not.toContain("String should");
  });

  it("yayımlamada PETITION_DUPLICATE_COURSE 409'u Türkçe mesajla ders alanında gösterir", () => {
    hooks.useCreatePetition.mockReturnValue(
      idleMutation({
        error: toApiError(
          { error: { code: "PETITION_DUPLICATE_COURSE", message: "x" } },
          new Response(null, { status: 409 }),
        ),
      }),
    );

    const html = render("/petitions/new?type=unoffered_course");

    expect(html).toMatch(/Mui-error[^]*Bu ders için zaten bir dilekçe açılmış/);
  });

  it("açılmayan derste COURSE_IN_CATALOG 422'yi ders kodunun altında gösterir", () => {
    hooks.useCreatePetition.mockReturnValue(
      idleMutation({
        error: toApiError(
          { error: { code: "COURSE_IN_CATALOG", message: "x" } },
          new Response(null, { status: 422 }),
        ),
      }),
    );

    const html = render("/petitions/new?type=unoffered_course");

    expect(html).toContain("Ders kodu");
    expect(html).toMatch(/Mui-error[^]*Bu ders katalogda var/);
  });

  it("403'te öğrenci hesabı mesajını gösterir", () => {
    hooks.useCreatePetition.mockReturnValue(
      idleMutation({
        error: toApiError(
          { error: { code: "FORBIDDEN", message: "x" } },
          new Response(null, { status: 403 }),
        ),
      }),
    );

    expect(render()).toContain("yalnızca öğrenci hesaplarına açıktır");
  });
});
