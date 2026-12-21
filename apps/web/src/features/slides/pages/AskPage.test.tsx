/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import {
  answer,
  community,
  doc,
  fail,
  ok,
  renderSlides,
  routeGet,
  signIn,
  signOut,
} from "../testUtils";

vi.mock("../../../app/api", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() } }));

afterEach(() => {
  cleanup();
  signOut();
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const DOCS = "/api/v1/slides/courses/{course_id}/documents";
const ASK = "/api/v1/slides/documents/{document_id}/questions";
const COURSE_COMMUNITY = "/api/v1/communities/courses/{course_id}";
const PATH = "/slides/courses/42/documents/5";

function withDocs(...docs: ReturnType<typeof doc>[]) {
  routeGet(api.GET, {
    [ASK]: () => ok({ items: [], next_cursor: null }),
    [COURSE_COMMUNITY]: () => ok(community),
    [DOCS]: () => ok({ items: docs, next_cursor: null }),
  });
}

const docCalls = () => (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([path]) => path === DOCS).length;

async function ask(text: string) {
  const box = await screen.findByLabelText(/Sorunuz/);
  fireEvent.change(box, { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Sor" }));
  return box as HTMLTextAreaElement;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

const firstPageCalls = (path: string) =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(
    ([p, options]) => p === path && !(options as { params?: { query?: { cursor?: string } } })?.params?.query?.cursor,
  ).length;

describe("AskPage", () => {
  it("shows the answer with slide badges and rendered Markdown", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);

    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
    await ask("TCP bağlantısı nasıl kurulur?");

    expect(await screen.findByText("Slayt 12")).toBeTruthy();
    expect(screen.getByText("Slayt 14")).toBeTruthy();
    expect(screen.getByText("üçlü el sıkışma").tagName).toBe("STRONG");
    expect(screen.getAllByText("TCP bağlantısı nasıl kurulur?").length).toBeGreaterThan(0);
    expect(api.POST).toHaveBeenCalledWith(ASK, {
      params: { path: { document_id: 5 } },
      body: { question: "TCP bağlantısı nasıl kurulur?" },
    });
  });

  it("keeps earlier answers of this session one under another", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST)
      .mockResolvedValueOnce(ok({ ...answer, answer_text: "Birinci cevap" }) as never)
      .mockResolvedValueOnce(ok({ ...answer, answer_text: "İkinci cevap" }) as never);
    renderSlides(PATH);

    await ask("Soru bir");
    expect(await screen.findByText("Birinci cevap")).toBeTruthy();
    await ask("Soru iki");
    expect(await screen.findByText("İkinci cevap")).toBeTruthy();
    expect(screen.getByText("Birinci cevap")).toBeTruthy();
  });

  it("shows a not-covered answer as a distinct info box without badges", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(
      ok({
        ...answer,
        answer_text: "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı.",
        page_refs: [],
        is_not_covered: true,
      }) as never,
    );
    renderSlides(PATH);
    await ask("Fransız devrimi ne zaman oldu?");

    expect(await screen.findByText("Dokümanda yok")).toBeTruthy();
    expect(screen.getByText(/slaytlarında bulunamadı/)).toBeTruthy();
    expect(screen.queryByText(/^Slayt \d+$/)).toBeNull();
  });

  it("keeps the question on LLM_UNAVAILABLE and does not retry", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(fail(503, "LLM_UNAVAILABLE") as never);
    renderSlides(PATH);
    const box = await ask("TCP nedir?");

    expect(await screen.findByText(/şu an yeni cevap üretilemiyor/i)).toBeTruthy();
    expect(box.value).toBe("TCP nedir?");
    expect(api.POST).toHaveBeenCalledTimes(1);
  });

  it("shows a network error and lets the user resend", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST)
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(ok(answer) as never);
    renderSlides(PATH);
    const box = await ask("TCP nedir?");

    expect(await screen.findByText(/Sunucuya ulaşılamadı/)).toBeTruthy();
    expect(box.value).toBe("TCP nedir?");
    expect(api.POST).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Sor" }));
    expect(await screen.findByText("Slayt 12")).toBeTruthy();
  });

  it("blocks a second send while waiting and shows progress", async () => {
    withDocs(doc(5));
    const pending = deferred<unknown>();
    vi.mocked(api.POST).mockReturnValue(pending.promise as never);
    renderSlides(PATH);
    await ask("TCP nedir?");

    expect(await screen.findByText(/Cevap hazırlanıyor/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sor" }));
    fireEvent.submit(screen.getByRole("button", { name: "Sor" }).closest("form")!);
    // mutationFn eşzamansız çağrılır: sayımdan önce ikinci bir gönderimin ulaşmasına fırsat ver.
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(api.POST).toHaveBeenCalledTimes(1);

    await act(async () => pending.resolve(ok(answer)));
    expect(await screen.findByText("Slayt 12")).toBeTruthy();
  });

  it("sends once for two submits in the same tick and allows a resend after an error", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST)
      .mockResolvedValueOnce(fail(503, "LLM_UNAVAILABLE") as never)
      .mockResolvedValueOnce(ok(answer) as never);
    renderSlides(PATH);
    const box = await screen.findByLabelText(/Sorunuz/);
    fireEvent.change(box, { target: { value: "TCP nedir?" } });
    const form = box.closest("form")!;

    fireEvent.submit(form);
    fireEvent.submit(form);
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(api.POST).toHaveBeenCalledTimes(1);

    expect(await screen.findByText(/şu an yeni cevap üretilemiyor/i)).toBeTruthy();
    fireEvent.submit(form);
    expect(await screen.findByText("Slayt 12")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledTimes(2);
  });

  it("shows loading, not 'not found', while a cached list is refreshing", async () => {
    const refreshed = deferred<unknown>();
    let calls = 0;
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => (++calls === 1 ? ok({ items: [doc(4)], next_cursor: null }) : refreshed.promise),
    });
    const { router } = renderSlides("/slides/courses/42");
    expect(await screen.findByRole("link", { name: /Hafta 4/ })).toBeTruthy();

    await act(() => router.navigate(PATH));
    expect(await screen.findByLabelText("Yükleniyor")).toBeTruthy();
    expect(screen.queryByText("Doküman bulunamadı.")).toBeNull();

    await act(async () => refreshed.resolve(ok({ items: [doc(4), doc(5)], next_cursor: null })));
    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
  });

  it("cannot send an empty question and shows the character counter", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const box = await screen.findByLabelText(/Sorunuz/);
    expect(screen.getByText("0/1000")).toBeTruthy();
    fireEvent.change(box, { target: { value: "   " } });
    expect((screen.getByRole("button", { name: "Sor" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.submit(box.closest("form")!);
    expect(api.POST).not.toHaveBeenCalled();
    expect(box.getAttribute("maxlength")).toBe("1000");
  });

  it("drops a late answer when the document changes", async () => {
    withDocs(doc(5), doc(6));
    const pending = deferred<unknown>();
    vi.mocked(api.POST).mockReturnValue(pending.promise as never);
    const { router } = renderSlides(PATH);
    await ask("Eski doküman sorusu");

    await act(() => router.navigate("/slides/courses/42/documents/6"));
    expect(await screen.findByRole("heading", { name: "Hafta 6: Taşıma Katmanı" })).toBeTruthy();
    await act(async () => pending.resolve(ok({ ...answer, answer_text: "Geç gelen cevap" })));

    expect(screen.queryByText("Geç gelen cevap")).toBeNull();
    expect(screen.queryByText("Eski doküman sorusu")).toBeNull();
    expect(((await screen.findByLabelText(/Sorunuz/)) as HTMLTextAreaElement).value).toBe("");
  });

  it("hides the document and offers to join when asking returns 403", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(fail(403, "NOT_COMMUNITY_MEMBER") as never);
    renderSlides(PATH);
    await ask("TCP nedir?");

    expect(await screen.findByRole("button", { name: "Topluluğa katıl" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: /Hafta 5/ })).toBeNull();
    expect(screen.queryByLabelText(/Sorunuz/)).toBeNull();
  });

  it("does not show the document on a 403 list and does not retry it", async () => {
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok({ ...community, is_member: false }),
      [DOCS]: () => fail(403, "NOT_COMMUNITY_MEMBER"),
    });
    renderSlides(PATH);
    expect(await screen.findByRole("button", { name: "Topluluğa katıl" })).toBeTruthy();
    expect(screen.queryByLabelText(/Sorunuz/)).toBeNull();
    expect(docCalls()).toBe(1);
  });

  it("walks the list pages to find the document title", async () => {
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) =>
        params?.query?.cursor === "c2"
          ? ok({ items: [doc(5)], next_cursor: null })
          : ok({ items: [doc(4)], next_cursor: "c2" }),
    });
    renderSlides(PATH);
    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
  });

  it("stops walking on a page error, offers retry and does not claim not found", async () => {
    let broken = true;
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) => {
        if (params?.query?.cursor !== "c2") return ok({ items: [doc(4)], next_cursor: "c2" });
        return broken ? fail(400, "INVALID_CURSOR") : ok({ items: [doc(5)], next_cursor: null });
      },
    });
    renderSlides(PATH);

    const retry = await screen.findByRole("button", { name: "Tekrar dene" });
    expect(screen.queryByText("Doküman bulunamadı.")).toBeNull();
    await new Promise((r) => setTimeout(r, 50));
    expect(docCalls()).toBe(2);

    broken = false;
    fireEvent.click(retry);
    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
  });

  it("retries INVALID_CURSOR while walking pages from the first page", async () => {
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) =>
        params?.query?.cursor === "c2" ? fail(400, "INVALID_CURSOR") : ok({ items: [doc(4)], next_cursor: "c2" }),
    });
    renderSlides(PATH);
    fireEvent.click(await screen.findByRole("button", { name: "Tekrar dene" }));
    await waitFor(() => expect(firstPageCalls(DOCS)).toBe(2));
  });

  it("shows the server message for an unknown code, else the general message", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST)
      .mockResolvedValueOnce({ error: { error: { code: "NEW_CODE", message: "Sunucunun Türkçe mesajı." } }, response: { status: 409 } } as never)
      .mockResolvedValueOnce({ error: { error: { code: "OTHER_CODE" } }, response: { status: 409 } } as never);
    renderSlides(PATH);
    await ask("TCP nedir?");
    expect(await screen.findByText("Sunucunun Türkçe mesajı.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sor" }));
    expect(await screen.findByText("Bir hata oluştu. Lütfen tekrar deneyin.")).toBeTruthy();
  });

  it("marks the answers as a log and the slide badges as a group", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    await ask("TCP nedir?");
    const group = await screen.findByRole("group", { name: "Kaynak slaytlar" });
    expect(group.textContent).toContain("Slayt 12");
    expect(screen.getByRole("log", { name: "Soru ve cevaplar" }).contains(group)).toBe(true);
  });

  it("says not found only after every page loaded", async () => {
    routeGet(api.GET, {
      [ASK]: () => ok({ items: [], next_cursor: null }),
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) =>
        params?.query?.cursor === "c2"
          ? ok({ items: [doc(6)], next_cursor: null })
          : ok({ items: [doc(4)], next_cursor: "c2" }),
    });
    renderSlides(PATH);
    expect(await screen.findByText("Doküman bulunamadı.")).toBeTruthy();
    expect(docCalls()).toBe(2);
    expect(screen.queryByLabelText(/Sorunuz/)).toBeNull();
  });

  it.each(["x", "0", "-3"])("shows not found for invalid document id %s without a request", async (id) => {
    renderSlides(`/slides/courses/42/documents/${id}`);
    expect(await screen.findByText("Doküman bulunamadı.")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("links back to the document list, also in embed mode", async () => {
    withDocs(doc(5));
    renderSlides(`/embed${PATH}`);
    const back = await screen.findByRole("link", { name: /Dokümanlar/ });
    expect(back.getAttribute("href")).toBe("/embed/slides/courses/42");
  });

  it("announces new answers to screen readers", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    await ask("TCP nedir?");
    const badge = await screen.findByText("Slayt 12");
    await waitFor(() => expect(badge.closest("[aria-live='polite']")).not.toBeNull());
  });
});

describe("AskPage focus", () => {
  it("returns focus to the question box after an answer", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    const box = await ask("TCP bağlantısı nasıl kurulur?");
    expect(await screen.findByText("Slayt 12")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(box));
  });
  it("refreshes shared questions after asking a new question", async () => {
    let questionsCalls = 0;
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
      [ASK]: () => {
        questionsCalls += 1;
        return ok({ items: [], next_cursor: null });
      },
    });
    vi.mocked(api.POST).mockResolvedValueOnce(ok(answer) as never);
    renderSlides(PATH);

    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
    await waitFor(() => expect(questionsCalls).toBeGreaterThanOrEqual(1));
    const beforeAsk = questionsCalls;
    await ask("TCP nedir?");
    expect(await screen.findByText("Slayt 12")).toBeTruthy();
    await waitFor(() => expect(questionsCalls).toBeGreaterThan(beforeAsk));
  });

  it("offers to join when only the shared questions query returns 403", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
      [ASK]: () => fail(403, "NOT_COMMUNITY_MEMBER"),
    });
    renderSlides(PATH);

    expect(await screen.findByRole("button", { name: "Topluluğa katıl" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: /Hafta 5/ })).toBeNull();
  });

});

describe("AskPage commands (#358)", () => {
  const box = async () => (await screen.findByLabelText(/Sorunuz/)) as HTMLTextAreaElement;
  const type = async (text: string) => {
    const input = await box();
    fireEvent.change(input, { target: { value: text } });
    return input;
  };
  const postedQuestions = () =>
    (vi.mocked(api.POST).mock.calls as unknown[][]).map(
      ([, options]) => (options as { body: { question: string } }).body.question,
    );
  const NEW_ANSWER_INFO =
    "Kayıtlı cevaplar bu dokümanı kullanan herkesle paylaşılır. Yeni cevap yalnızca size gösterilir, kaydedilmez ve ek yapay zekâ kullanımı demektir. Kayıtlı cevap yanlış ya da yetersizse kullanın. Yanlış bir cevabı aşağıdaki paylaşılan sorular bölümünde 'Yanlış cevabı bildir' düğmesiyle bildirebilirsiniz.";

  it("shows the command placeholder and the slide hint", async () => {
    withDocs(doc(5));
    renderSlides(PATH);

    expect((await box()).getAttribute("placeholder")).toBe("Örnek: Garantör nedir? · [slayt 3] [basit]");
    expect(
      screen.getByText(
        "Belli bir slaytı açıklatmak için 'slaytı açıkla' yazmak yerine [slayt N] düğmesini kullanın.",
      ),
    ).toBeTruthy();
  });

  it("offers [slayt N], [basit] and [ai] buttons but no [yeni] button", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    await box();

    expect(screen.getByRole("button", { name: "[slayt N]" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "[basit]" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "[ai]" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "[yeni]" })).toBeNull();
  });

  it("appends [basit] and [ai] once to the question", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await type("Garantör nedir?");

    fireEvent.click(screen.getByRole("button", { name: "[basit]" }));
    fireEvent.click(screen.getByRole("button", { name: "[ai]" }));
    fireEvent.click(screen.getByRole("button", { name: "[basit]" }));

    expect(input.value).toBe("Garantör nedir? [basit] [ai]");
  });

  it("puts a command into an empty box", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await box();

    fireEvent.click(screen.getByRole("button", { name: "[basit]" }));

    expect(input.value).toBe("[basit] ");
  });

  it("asks for the slide number with a numeric keyboard and adds [slayt N] in front", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await type("Garantör nedir?");

    fireEvent.click(screen.getByRole("button", { name: "[slayt N]" }));
    const number = (await screen.findByLabelText("Slayt numarası")) as HTMLInputElement;
    expect(number.getAttribute("inputmode")).toBe("numeric");
    fireEvent.change(number, { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Tamam" }));

    await waitFor(() => expect(input.value).toBe("[slayt 3] Garantör nedir?"));
  });

  it("warns when the slide number is larger than the page count", async () => {
    withDocs(doc(5)); // page_count: 30
    renderSlides(PATH);
    await box();

    fireEvent.click(screen.getByRole("button", { name: "[slayt N]" }));
    fireEvent.change(await screen.findByLabelText("Slayt numarası"), { target: { value: "31" } });

    expect(await screen.findByText("Bu dokümanda 30 slayt var.")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Tamam" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("replaces an existing [slayt …] command", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await type("[basit] [SLAYT 5] Garantör nedir?");

    fireEvent.click(screen.getByRole("button", { name: "[slayt N]" }));
    fireEvent.change(await screen.findByLabelText("Slayt numarası"), { target: { value: "7" } });
    fireEvent.click(screen.getByRole("button", { name: "Tamam" }));

    await waitFor(() => expect(input.value).toBe("[slayt 7] [basit] Garantör nedir?"));
  });

  it.each([
    ["[slayt3] soru", "[slayt 5] soru"],
    ["[Slayt] soru", "[slayt 5] soru"],
    ["[slayt abc] soru", "[slayt 5] soru"],
    ["[slaytlar] soru", "[slayt 5] [slaytlar] soru"],
  ])("replaces slide commands like the server parses them: %s", async (before, after) => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await type(before);

    fireEvent.click(screen.getByRole("button", { name: "[slayt N]" }));
    fireEvent.change(await screen.findByLabelText("Slayt numarası"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "Tamam" }));

    await waitFor(() => expect(input.value).toBe(after));
  });

  it("gives the command buttons a 44px touch target", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    await box();

    for (const name of ["[slayt N]", "[basit]", "[ai]"]) {
      expect(getComputedStyle(screen.getByRole("button", { name })).minHeight).toBe("44px");
    }
  });

  it("shows the server message of ANSWER_TOO_LONG and the command errors", async () => {
    withDocs(doc(5));
    const message = "Cevap çok uzun olduğu için tamamlanamadı. Sorunuzu daraltın ya da [ai] olmadan tekrar deneyin.";
    vi.mocked(api.POST)
      .mockResolvedValueOnce({ error: { error: { code: "ANSWER_TOO_LONG", message } }, response: { status: 422 } } as never)
      .mockResolvedValueOnce({
        error: { error: { code: "SLIDE_COMMAND_INVALID", message: "Bu dokümanda 50. slayt yok." } },
        response: { status: 422 },
      } as never);
    renderSlides(PATH);

    await ask("[ai] Garantör nedir?");
    expect(await screen.findByText(message)).toBeTruthy();
    await ask("[slayt 50]");
    expect(await screen.findByText("Bu dokümanda 50. slayt yok.")).toBeTruthy();
  });

  it("offers a new answer under a stored answer and resends the question with [yeni]", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST)
      .mockResolvedValueOnce(ok(answer) as never)
      .mockResolvedValueOnce(ok({ ...answer, answer_text: "Yeni üretilen cevap", qa_id: null, answer_version: null }) as never)
      .mockResolvedValueOnce(ok({ ...answer, answer_text: "Bir yeni cevap daha", qa_id: null, answer_version: null }) as never);
    renderSlides(PATH);

    await ask("[basit] TCP nedir?");
    fireEvent.click(await screen.findByRole("button", { name: "Yeni cevap üret" }));
    expect(await screen.findByText("Yeni üretilen cevap")).toBeTruthy();

    // [yeni] cevabının altında da var; [yeni] ikinci kez eklenmez.
    const links = screen.getAllByRole("button", { name: "Yeni cevap üret" });
    expect(links).toHaveLength(2);
    fireEvent.click(links[1]!);
    expect(await screen.findByText("Bir yeni cevap daha")).toBeTruthy();

    expect(postedQuestions()).toEqual(["[basit] TCP nedir?", "[yeni] [basit] TCP nedir?", "[yeni] [basit] TCP nedir?"]);
  });

  it("explains the new answer with a separate info button", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    await ask("TCP nedir?");

    fireEvent.click(await screen.findByRole("button", { name: "Yeni cevap üret" }));
    expect(screen.queryByText(NEW_ANSWER_INFO)).toBeNull(); // bağlantı tooltip açmaz

    const info = screen.getAllByRole("button", { name: "Yeni cevap hakkında bilgi" })[0]!;
    fireEvent.mouseOver(info);
    expect(await screen.findByText(NEW_ANSWER_INFO)).toBeTruthy();
  });

  it("opens the info on touch without delay", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    await ask("TCP nedir?");

    const info = await screen.findByRole("button", { name: "Yeni cevap hakkında bilgi" });
    fireEvent.click(info);
    expect(await screen.findByText(NEW_ANSWER_INFO)).toBeTruthy();
  });

  // PR #360 incelemesi: komut eklenince soru 1000 karakteri (QUESTION_MAX) aşmamalı; sunucu 422 verir.
  it("disables a command button when adding it would exceed 1000 characters", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

    await type("a".repeat(1000));
    expect(button("[slayt N]").disabled).toBe(true);
    expect(button("[basit]").disabled).toBe(true);
    expect(button("[ai]").disabled).toBe(true);

    await type("a".repeat(994)); // [basit] → 1002, [ai] → 999, [slayt 1] → 1004
    expect(button("[basit]").disabled).toBe(true);
    expect(button("[ai]").disabled).toBe(false);
    expect(button("[slayt N]").disabled).toBe(true);

    await type("a".repeat(990)); // [slayt 1] → 1000, [basit] → 998
    expect(button("[slayt N]").disabled).toBe(false);
    expect(button("[basit]").disabled).toBe(false);

    // Komut zaten soruda: eklenmez, uzunluk değişmez.
    await type(`${"a".repeat(995)} [ai]`);
    expect(button("[ai]").disabled).toBe(false);
    expect(button("[basit]").disabled).toBe(true);
  });

  it("does not add [slayt N] when the chosen number would exceed 1000 characters", async () => {
    withDocs(doc(5));
    renderSlides(PATH);
    const input = await type("a".repeat(990)); // [slayt 9] → 1000, [slayt 10] → 1001

    fireEvent.click(screen.getByRole("button", { name: "[slayt N]" }));
    const number = await screen.findByLabelText("Slayt numarası");
    const confirm = () => screen.getByRole("button", { name: "Tamam" }) as HTMLButtonElement;
    fireEvent.change(number, { target: { value: "10" } });
    expect(confirm().disabled).toBe(true);
    expect(screen.getByText("Soru çok uzun, komut eklenemez.")).toBeTruthy();

    fireEvent.change(number, { target: { value: "9" } });
    expect(confirm().disabled).toBe(false);
    fireEvent.click(confirm());
    await waitFor(() => expect(input.value).toBe(`[slayt 9] ${"a".repeat(990)}`));
  });

  it("disables a new answer when [yeni] would exceed 1000 characters", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);

    const questions = [
      "a".repeat(993), // [yeni] → 1000
      "b".repeat(994), // [yeni] → 1001
      `[yeni] ${"c".repeat(993)}`, // zaten [yeni] var
    ];
    for (const [index, question] of questions.entries()) {
      await ask(question);
      await waitFor(() =>
        expect(screen.getAllByRole("button", { name: "Yeni cevap üret" })).toHaveLength(index + 1),
      );
    }

    const links = screen.getAllByRole("button", { name: "Yeni cevap üret" }) as HTMLButtonElement[];
    expect(links.map((link) => link.disabled)).toEqual([false, true, false]);
  });

  it("labels the slide badges under the answer as source slides", async () => {
    withDocs(doc(5));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    await ask("TCP nedir?");

    const group = await screen.findByRole("group", { name: "Kaynak slaytlar" });
    const label = screen.getByText("Kaynak slaytlar:");
    expect(group.contains(label)).toBe(true);
    expect(group.firstElementChild).toBe(label);
  });
});

// --- Bugünkü kalan AI hakkı (#403) ---------------------------------------------------------------
const QUOTA = "/api/v1/ai-usage/me";
const quotaCalls = () => (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([path]) => path === QUOTA).length;
const quota = (limit: number | null, remaining: number | null) =>
  ok({
    limit,
    used: limit !== null && remaining !== null ? limit - remaining : 0,
    remaining,
    resets_at: "2026-12-16T00:00:00Z",
  });
const LEFT_35 = "Bugünkü AI hakkınızdan kalan: %35 · Saat 03:00'te yenilenir";

/** Hak uçu sırayla bu yanıtları verir; sonuncusu tekrar eder. */
function withQuota(...responses: ReturnType<typeof quota>[]) {
  let call = 0;
  routeGet(api.GET, {
    [ASK]: () => ok({ items: [], next_cursor: null }),
    [COURSE_COMMUNITY]: () => ok(community),
    [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
    [QUOTA]: () => responses[Math.min(call++, responses.length - 1)],
  });
}

describe("AskPage AI hakkı satırı", () => {
  it("kalan yüzdeyi ve yenilenme saatini gösterir", async () => {
    withQuota(quota(1000, 350));
    renderSlides(PATH);

    expect(await screen.findByText(LEFT_35)).toBeTruthy();
  });

  it("embed modunda da gösterir", async () => {
    withQuota(quota(1000, 350));
    renderSlides(`/embed${PATH}`);

    expect(await screen.findByText(LEFT_35)).toBeTruthy();
  });

  it("sınır yoksa satırı göstermez", async () => {
    withQuota(quota(null, null));
    renderSlides(PATH);

    expect(await screen.findByRole("heading", { name: "Hafta 5: Taşıma Katmanı" })).toBeTruthy();
    await waitFor(() => expect(quotaCalls()).toBe(1));
    await act(async () => {});
    expect(screen.queryByText(/AI hakkınız/)).toBeNull();
  });

  it("uç hata verirse satırı göstermez, sayfa çalışır", async () => {
    withQuota(fail(500, "INTERNAL_ERROR") as never);
    renderSlides(PATH);

    expect(await screen.findByLabelText(/Sorunuz/)).toBeTruthy();
    await waitFor(() => expect(quotaCalls()).toBeGreaterThan(0));
    await act(async () => {});
    expect(screen.queryByText(/AI hakkınız/)).toBeNull();
  });

  it("cevaptan sonra yenilenir", async () => {
    withQuota(quota(1000, 350), quota(1000, 200));
    vi.mocked(api.POST).mockResolvedValue(ok(answer) as never);
    renderSlides(PATH);
    expect(await screen.findByText(LEFT_35)).toBeTruthy();

    await ask("TCP nedir?");

    expect(await screen.findByText("Bugünkü AI hakkınızdan kalan: %20 · Saat 03:00'te yenilenir")).toBeTruthy();
    expect(quotaCalls()).toBe(2);
  });

  it("429'da yenilenir ve hakkın dolduğunu gösterir", async () => {
    withQuota(quota(1000, 350), quota(1000, 0));
    vi.mocked(api.POST).mockResolvedValue(fail(429, "AI_USER_LIMIT_REACHED") as never);
    renderSlides(PATH);
    expect(await screen.findByText(LEFT_35)).toBeTruthy();

    await ask("TCP nedir?");

    expect(await screen.findByText("Bugünkü AI hakkınız doldu · Saat 03:00'te yenilenir")).toBeTruthy();
  });
});
