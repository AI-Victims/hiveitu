/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { SharedQuestionsSection } from "./SharedQuestionsSection";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() },
}));

const ok = (data: unknown) => ({ data, response: { status: 200 } as Response });
const fail = (status: number, code: string) => ({
  error: { error: { code, message: code } },
  response: { status } as Response,
});

function makeQuestion(overrides: Record<string, unknown> = {}) {
  return {
    qa_id: 10,
    document_id: 5,
    document_version: 2,
    question_text: "TCP nasıl kurulur?",
    answer_text: "TCP **üçlü el sıkışma** ile kurulur.",
    page_refs: [12],
    is_not_covered: false,
    is_removed: false,
    is_stale: false,
    answer_version: 2,
    ask_count: 3,
    can_report: true,
    created_at: "2026-12-10T10:00:00Z",
    last_asked_at: "2026-12-11T10:00:00Z",
    ...overrides,
  };
}

function renderSection() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <SharedQuestionsSection documentId={5} />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
});

describe("SharedQuestionsSection", () => {
  it("labels the slide badges under a shared answer as source slides", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(ok({ items: [makeQuestion()], next_cursor: null }));

    renderSection();

    const group = await screen.findByRole("group", { name: "Kaynak slaytlar" });
    const label = screen.getByText("Kaynak slaytlar:");
    expect(group.contains(label)).toBe(true);
    expect(group.firstElementChild).toBe(label);
    expect(group.textContent).toContain("Slayt 12");
  });

  it("lists current questions first, keeps stale versions collapsed, marks removed answers and reports an answer", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(
      ok({
        items: [
          makeQuestion(),
          makeQuestion({
            qa_id: 11,
            question_text: "Kaldırılmış soru",
            answer_text: null,
            page_refs: [],
            is_removed: true,
            can_report: false,
            ask_count: 1,
          }),
          makeQuestion({
            qa_id: 12,
            document_version: 1,
            question_text: "Eski sürüm sorusu",
            answer_text: "Eski cevap",
            is_stale: true,
            answer_version: 1,
            ask_count: 2,
          }),
        ],
        next_cursor: null,
      }),
    );
    vi.mocked(api.POST).mockResolvedValueOnce(
      ok({
        id: 1,
        item_type: "answer",
        item_id: 10,
        answer_version: 2,
        reason: "Yanlış sayfa",
        created_at: "2026-12-11T11:00:00Z",
      }),
    );

    renderSection();

    expect(await screen.findByText("TCP nasıl kurulur?")).toBeTruthy();
    expect(screen.getByText("3 kez soruldu")).toBeTruthy();
    expect(screen.getByText("Bu cevap bir moderatör tarafından kaldırıldı.")).toBeTruthy();
    expect(screen.getByText("üçlü el sıkışma")).toBeTruthy();

    const staleSummary = screen.getByRole("button", { name: /Sürüm 1 · Önceki sürüm soruları/ });
    expect(staleSummary.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(staleSummary);
    expect(await screen.findByText("Eski sürüm sorusu")).toBeTruthy();

    expect(
      screen.queryByRole("button", { name: /Yanlış cevabı bildir: Kaldırılmış soru/ }),
    ).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Yanlış cevabı bildir: TCP nasıl kurulur/ }));
    expect(await screen.findByRole("dialog")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "  Yanlış sayfa  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bildirim moderasyon kuyruğuna iletildi.")).toBeTruthy();
    const reportedButton = screen.getByRole("button", {
      name: /Bildirildi: TCP nasıl kurulur/,
    }) as HTMLButtonElement;
    expect(reportedButton.disabled).toBe(true);
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/reports", {
      body: {
        item_type: "answer",
        item_id: 10,
        answer_version: 2,
        reason: "Yanlış sayfa",
      },
    });
  });

  it("keeps the dialog open with a clear message when the answer was already reported", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(ok({ items: [makeQuestion()], next_cursor: null }));
    vi.mocked(api.POST).mockResolvedValueOnce(fail(409, "ALREADY_REPORTED"));

    renderSection();
    fireEvent.click(
      await screen.findByRole("button", { name: /Yanlış cevabı bildir: TCP nasıl kurulur/ }),
    );
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Yanlış bilgi" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bu cevabı zaten bildirdiniz.")).toBeTruthy();
    await waitFor(() => expect(screen.getByRole("dialog")).toBeTruthy());
  });
  it.each([
    ["ITEM_REMOVED", "Bu cevap zaten moderatör tarafından kaldırıldı."],
    ["ANSWER_VERSION_OUTDATED", "Cevap yenilendi; güncel cevabı bildirebilirsiniz."],
  ])("closes the dialog, shows the message and refreshes questions on %s", async (code, message) => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce(ok({ items: [makeQuestion()], next_cursor: null }))
      .mockResolvedValueOnce(ok({ items: [], next_cursor: null }));
    vi.mocked(api.POST).mockResolvedValueOnce(fail(409, code));

    renderSection();
    fireEvent.click(
      await screen.findByRole("button", { name: /Yanlış cevabı bildir: TCP nasıl kurulur/ }),
    );
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Yanlış bilgi" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText(message)).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(vi.mocked(api.GET)).toHaveBeenCalledTimes(2));
  });

});
