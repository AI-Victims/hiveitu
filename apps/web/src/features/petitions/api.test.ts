import { QueryClient } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  PetitionApiError,
  courseSearchOptions,
  createPetition,
  downloadPetitionPdf,
  draftPetition,
  fetchPetitionPdf,
  parseContentDispositionFilename,
  saveBlob,
  petitionKeys,
  petitionDetailOptions,
  petitionListOptions,
  refreshPetitions,
  signPetition,
  unofferedSearchOptions,
  viewPetitionPdf,
  withdrawSignature,
  type PetitionsApi,
} from "./api";
import { makePetition } from "./testData";

function response(status: number): Response {
  return new Response(null, { status });
}

function fakeClient(overrides: Partial<Record<keyof PetitionsApi, unknown>>): PetitionsApi {
  const fail = () => {
    throw new Error("beklenmeyen çağrı");
  };
  return { GET: fail, POST: fail, PUT: fail, DELETE: fail, ...overrides } as unknown as PetitionsApi;
}

describe("petitions api", () => {
  it("listeyi türe göre ister ve sayfayı döner", async () => {
    const page = { items: [makePetition()], next_cursor: null };
    const GET = vi.fn().mockResolvedValue({ data: page, response: response(200) });
    const queryClient = new QueryClient();

    const result = await queryClient.fetchInfiniteQuery(
      petitionListOptions(fakeClient({ GET }), "new_section"),
    );

    expect(result.pages).toEqual([page]);
    expect(GET).toHaveBeenCalledWith("/api/v1/petitions", {
      params: { query: { type: "new_section", limit: 50 } },
    });
  });

  it("tür seçilmezse filtre göndermez ve anahtar 'all' olur", async () => {
    const GET = vi.fn().mockResolvedValue({
      data: { items: [], next_cursor: null },
      response: response(200),
    });
    const options = petitionListOptions(fakeClient({ GET }), null);

    await new QueryClient().fetchInfiniteQuery(options);

    expect(options.queryKey).toEqual(["petitions", "list", "all"]);
    expect(GET.mock.calls[0]?.[1]).toEqual({ params: { query: { type: undefined, limit: 50 } } });
  });

  it("ders filtresiyle course_id gönderir ve ayrı anahtar kullanır", async () => {
    const GET = vi.fn().mockResolvedValue({
      data: { items: [], next_cursor: null },
      response: response(200),
    });
    const options = petitionListOptions(fakeClient({ GET }), null, 10);

    await new QueryClient().fetchInfiniteQuery(options);

    expect(options.queryKey).toEqual(["petitions", "list", "all", { courseId: 10 }]);
    expect(GET.mock.calls[0]?.[1]).toEqual({
      params: { query: { type: undefined, limit: 50, course_id: 10 } },
    });
  });

  it("sonraki sayfayı next_cursor ile ve aynı filtrelerle ister", async () => {
    const GET = vi
      .fn()
      .mockResolvedValueOnce({
        data: { items: [makePetition({ id: 2 })], next_cursor: "c1" },
        response: response(200),
      })
      .mockResolvedValueOnce({
        data: { items: [makePetition({ id: 1 })], next_cursor: null },
        response: response(200),
      });

    const result = await new QueryClient().fetchInfiniteQuery({
      ...petitionListOptions(fakeClient({ GET }), "new_section", 10),
      pages: 3,
    });

    expect(result.pages.flatMap((page) => page.items.map((item) => item.id))).toEqual([2, 1]);
    expect(GET.mock.calls.map((call) => call[1].params.query)).toEqual([
      { type: "new_section", limit: 50, course_id: 10 },
      { type: "new_section", limit: 50, course_id: 10, cursor: "c1" },
    ]);
  });

  it("detayı kimlikle ister; 404'te PetitionApiError fırlatır", async () => {
    const GET = vi
      .fn()
      .mockResolvedValueOnce({ data: makePetition({ id: 3 }), response: response(200) })
      .mockResolvedValueOnce({
        error: { error: { code: "PETITION_NOT_FOUND", message: "x" } },
        response: response(404),
      });
    const options = petitionDetailOptions(fakeClient({ GET }), 3);

    await expect(new QueryClient().fetchQuery(options)).resolves.toMatchObject({ id: 3 });
    expect(options.queryKey).toEqual(["petitions", "detail", 3]);
    expect(GET).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}", {
      params: { path: { petition_id: 3 } },
    });
    await expect(
      new QueryClient().fetchQuery({ ...options, retry: false }),
    ).rejects.toMatchObject({ status: 404, message: "Dilekçe bulunamadı." });
  });

  it("API hatasını Türkçe mesajlı PetitionApiError'a çevirir", async () => {
    const PUT = vi.fn().mockResolvedValue({
      error: { error: { code: "PETITION_ALREADY_SIGNED", message: "Bu dilekçeyi zaten imzaladınız." } },
      response: response(409),
    });

    const promise = signPetition(fakeClient({ PUT }), 5);

    await expect(promise).rejects.toBeInstanceOf(PetitionApiError);
    await expect(promise).rejects.toMatchObject({
      status: 409,
      code: "PETITION_ALREADY_SIGNED",
      message: "Bu dilekçeyi zaten imzaladınız.",
    });
    expect(PUT).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}/signature", {
      params: { path: { petition_id: 5 } },
    });
  });

  it("gövdesiz hatada genel mesaj gösterir", async () => {
    const POST = vi.fn().mockResolvedValue({ error: undefined, response: response(500) });

    await expect(
      createPetition(fakeClient({ POST }), {
        type: "quota_increase",
        course_id: 1,
        title: "t",
        body: "b",
      }),
    ).rejects.toMatchObject({ status: 500, code: null, message: expect.stringContaining("tamamlanamadı") });
  });

  it("imzayı geri çekme 204'te başarılıdır", async () => {
    const DELETE = vi.fn().mockResolvedValue({ response: response(204) });

    await expect(withdrawSignature(fakeClient({ DELETE }), 3)).resolves.toBeUndefined();
    expect(DELETE).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}/signature", {
      params: { path: { petition_id: 3 } },
    });
  });

  it("geri çekme hatası fırlatılır", async () => {
    const DELETE = vi.fn().mockResolvedValue({
      error: { error: { code: "AUTH_REQUIRED", message: "Giriş yapmalısınız." } },
      response: response(401),
    });

    await expect(withdrawSignature(fakeClient({ DELETE }), 3)).rejects.toMatchObject({ status: 401 });
  });

  it("taslak isteği gerekçeyle gönderilir, 503 hatası taşınır", async () => {
    const POST = vi.fn().mockResolvedValue({
      error: { error: { code: "SERVICE_UNAVAILABLE", message: "Servis şu anda kullanılamıyor." } },
      response: response(503),
    });
    const body = { type: "unoffered_course" as const, course_code: "BLG 999E", course_name: "X", reason: "r" };

    await expect(draftPetition(fakeClient({ POST }), body)).rejects.toMatchObject({ status: 503 });
    expect(POST).toHaveBeenCalledWith("/api/v1/petitions/draft", { body });
  });

  it("ders araması 2 karakterden kısa sorguda çalışmaz", () => {
    expect(courseSearchOptions(fakeClient({}), " b").enabled).toBe(false);
    expect(courseSearchOptions(fakeClient({}), "blg").enabled).toBe(true);
  });

  it("ders araması q ile çağrılır ve dersleri döner", async () => {
    const course = { id: 1, code: "BLG 101E", name: "Giriş", demand_count: 0, instructors: [] };
    const GET = vi.fn().mockResolvedValue({
      data: { items: [course], next_cursor: null },
      response: response(200),
    });

    const result = await new QueryClient().fetchQuery(courseSearchOptions(fakeClient({ GET }), " blg "));

    expect(result).toEqual([course]);
    expect(GET).toHaveBeenCalledWith("/api/v1/courses", { params: { query: { q: "blg", limit: 10 } } });
  });

  it("açılmayan ders araması q ve türle çağrılır, dilekçeleri döner", async () => {
    const petition = makePetition({ type: "unoffered_course", course_id: null });
    const GET = vi.fn().mockResolvedValue({
      data: { items: [petition], next_cursor: null },
      response: response(200),
    });

    const result = await new QueryClient().fetchQuery(
      unofferedSearchOptions(fakeClient({ GET }), " pyzo "),
    );

    expect(result).toEqual([petition]);
    expect(GET).toHaveBeenCalledWith("/api/v1/petitions", {
      params: { query: { type: "unoffered_course", q: "pyzo", limit: 10 } },
    });
  });

  it("imza sonrası tüm dilekçe listeleri tazelenir", async () => {
    const queryClient = new QueryClient();
    queryClient.setQueryData(petitionKeys.list(null), { items: [], next_cursor: null });
    queryClient.setQueryData(petitionKeys.list("new_section"), { items: [], next_cursor: null });
    queryClient.setQueryData(["courses", "search", "blg"], []);

    await refreshPetitions(queryClient);

    expect(queryClient.getQueryState(petitionKeys.list(null))?.isInvalidated).toBe(true);
    expect(queryClient.getQueryState(petitionKeys.list("new_section"))?.isInvalidated).toBe(true);
    expect(queryClient.getQueryState(["courses", "search", "blg"])?.isInvalidated).toBe(false);
  });
});

describe("petition pdf", () => {
  afterEach(() => vi.unstubAllGlobals());

  const pdfBlob = new Blob(["%PDF-1.4"], { type: "application/pdf" });

  it("PDF'i blob olarak ister ve dosya adını Content-Disposition'dan alır", async () => {
    const GET = vi.fn().mockResolvedValue({
      data: pdfBlob,
      response: new Response(null, {
        status: 200,
        headers: { "Content-Disposition": 'attachment; filename="dilekce-5.pdf"' },
      }),
    });

    const result = await fetchPetitionPdf(fakeClient({ GET }), 5);

    expect(GET).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}/pdf", {
      params: { path: { petition_id: 5 } },
      parseAs: "blob",
    });
    expect(result).toEqual({ blob: pdfBlob, filename: "dilekce-5.pdf" });
  });

  it("başlık yoksa dosya adı dilekce-<id>.pdf olur", async () => {
    const GET = vi.fn().mockResolvedValue({ data: pdfBlob, response: response(200) });

    const result = await fetchPetitionPdf(fakeClient({ GET }), 9);

    expect(result.filename).toBe("dilekce-9.pdf");
  });

  it.each([
    ['attachment; filename="a b.pdf"', "a b.pdf"],
    ["attachment; filename=a.pdf", "a.pdf"],
    ["attachment; filename*=UTF-8''dilek%C3%A7e.pdf", "dilekçe.pdf"],
    ['attachment; filename="x.pdf"; filename*=UTF-8\'\'y.pdf', "y.pdf"],
    ["attachment", null],
    [null, null],
  ])("Content-Disposition %s → %s", (header, expected) => {
    expect(parseContentDispositionFilename(header)).toBe(expected);
  });

  it.each([
    [403, "PETITION_NOT_CREATOR"],
    [404, "PETITION_NOT_FOUND"],
    [422, "VALIDATION_ERROR"],
  ])("%i hatasında PetitionApiError fırlatır", async (status, code) => {
    const GET = vi.fn().mockResolvedValue({
      error: { error: { code, message: "x" } },
      response: response(status),
    });

    await expect(fetchPetitionPdf(fakeClient({ GET }), 1)).rejects.toMatchObject({ status, code });
  });

  it("ağ hatasını olduğu gibi (TypeError) yukarı verir", async () => {
    const GET = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));

    await expect(fetchPetitionPdf(fakeClient({ GET }), 1)).rejects.toBeInstanceOf(TypeError);
  });

  it("saveBlob blob URL'si oluşturur, bağlantıyı tıklar ve URL'yi serbest bırakır", () => {
    const click = vi.fn();
    const link = { href: "", download: "", rel: "", click, remove: vi.fn() };
    vi.stubGlobal("document", {
      createElement: vi.fn().mockReturnValue(link),
      body: { appendChild: vi.fn() },
    });
    const createObjectURL = vi.fn().mockReturnValue("blob:pdf-1");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });

    saveBlob(pdfBlob, "dilekce-5.pdf");

    expect(createObjectURL).toHaveBeenCalledWith(pdfBlob);
    expect(link).toMatchObject({ href: "blob:pdf-1", download: "dilekce-5.pdf" });
    expect(click).toHaveBeenCalledOnce();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:pdf-1");
  });

  it("mobil uygulamada PDF'i uygulamaya bırakır, kendisi indirmez (#452)", async () => {
    const postMessage = vi.fn();
    vi.stubGlobal("ReactNativeWebView", { postMessage });
    const GET = vi.fn();

    await downloadPetitionPdf(fakeClient({ GET }), 5);

    expect(postMessage).toHaveBeenCalledExactlyOnceWith('{"type":"petition-pdf","petitionId":5}');
    expect(GET).not.toHaveBeenCalled();
  });

  it("tarayıcıda PDF'i alır ve indirtir (#452)", async () => {
    const click = vi.fn();
    const link = { href: "", download: "", rel: "", click, remove: vi.fn() };
    vi.stubGlobal("document", {
      createElement: vi.fn().mockReturnValue(link),
      body: { appendChild: vi.fn() },
    });
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn().mockReturnValue("blob:pdf-1"),
      revokeObjectURL: vi.fn(),
    });
    const GET = vi.fn().mockResolvedValue({ data: pdfBlob, response: response(200) });

    await downloadPetitionPdf(fakeClient({ GET }), 9);

    expect(link.download).toBe("dilekce-9.pdf");
    expect(click).toHaveBeenCalledOnce();
  });

  describe("yeni sekmede görüntüleme (#499)", () => {
    function stubTab(tab: unknown) {
      const open = vi.fn().mockReturnValue(tab);
      const revokeObjectURL = vi.fn();
      vi.stubGlobal("open", open);
      vi.stubGlobal("URL", { createObjectURL: () => "blob:pdf-1", revokeObjectURL });
      return { open, revokeObjectURL };
    }
    const makeTab = () => ({ opener: {}, location: { href: "" }, close: vi.fn() });

    it("sekmeyi istekten önce açar, PDF gelince içine yükler", async () => {
      vi.useFakeTimers();
      const tab = makeTab();
      const { open, revokeObjectURL } = stubTab(tab);
      const GET = vi.fn().mockImplementation(() => {
        // İstek beklendikten sonra açılan sekmeyi tarayıcı engellerdi.
        expect(open).toHaveBeenCalledOnce();
        return Promise.resolve({ data: pdfBlob, response: response(200) });
      });

      await viewPetitionPdf(fakeClient({ GET }), 5);

      expect(tab.location.href).toBe("blob:pdf-1");
      expect(tab.opener).toBeNull();
      expect(revokeObjectURL).not.toHaveBeenCalled();
      vi.runAllTimers();
      expect(revokeObjectURL).toHaveBeenCalledWith("blob:pdf-1");
      vi.useRealTimers();
    });

    it("istek başarısızsa boş sekmeyi kapatır ve hatayı iletir", async () => {
      const tab = makeTab();
      stubTab(tab);
      const GET = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));

      await expect(viewPetitionPdf(fakeClient({ GET }), 5)).rejects.toBeInstanceOf(TypeError);
      expect(tab.close).toHaveBeenCalledOnce();
    });

    it("sekme engellenirse istek atmadan ne yapılacağını söyler", async () => {
      stubTab(null);
      const GET = vi.fn();

      await expect(viewPetitionPdf(fakeClient({ GET }), 5)).rejects.toThrow("açılır pencere");
      expect(GET).not.toHaveBeenCalled();
    });
  });
});
