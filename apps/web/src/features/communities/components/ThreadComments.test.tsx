/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createComment, fetchComments, reportContent, type Comment } from "../api";
import { THREAD_POLL_INTERVAL_MS, ThreadComments } from "./ThreadComments";

vi.mock("../api", () => ({
  fetchComments: vi.fn(),
  createComment: vi.fn(),
  reportContent: vi.fn(),
}));

const AUTHOR = { id: 1, full_name: "Ayşe Yılmaz" };

const fail = (_status: number, code: string) => ({
  error: { code },
});

function makeComment(id: number, body: string | null, overrides: Partial<Comment> = {}): Comment {
  return {
    id,
    body,
    author: AUTHOR,
    created_at: `2026-12-10T10:0${id}:00Z`,
    updated_at: `2026-12-10T10:0${id}:00Z`,
    is_removed: false,
    ...overrides,
  } as Comment;
}

function setDocumentVisibility(state: DocumentVisibilityState) {
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => state,
  });
  document.dispatchEvent(new Event("visibilitychange"));
}

beforeEach(() => {
  vi.clearAllMocks();
  setDocumentVisibility("visible");
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  setDocumentVisibility("visible");
});

describe("ThreadComments", () => {
  it("shows removed placeholder, posts a new comment and refreshes comments by id", async () => {
    vi.mocked(fetchComments).mockResolvedValueOnce({
      items: [
        makeComment(1, "İlk yorum"),
        makeComment(2, null, { is_removed: true }),
      ],
      next_cursor: null,
      next_since: "since-1",
    } as never);
    vi.mocked(createComment).mockResolvedValueOnce(makeComment(3, "Yeni yorum"));

    render(<ThreadComments threadId={7} />);

    expect(await screen.findByText("İlk yorum")).toBeTruthy();
    expect(
      screen.getByText("Bu yorum bir moderatör tarafından kaldırıldı."),
    ).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Yorum yaz"), {
      target: { value: "Yeni yorum" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Yorumu gönder" }));

    expect(await screen.findByText("Yeni yorum")).toBeTruthy();
    expect(vi.mocked(createComment)).toHaveBeenCalledWith(7, "Yeni yorum");
  });

  it("polls with next_since and stops when the tab is hidden", async () => {
    vi.useFakeTimers();
    vi.mocked(fetchComments)
      .mockResolvedValueOnce({
        items: [makeComment(1, "İlk yorum")],
        next_cursor: null,
        next_since: "since-1",
      } as never)
      .mockResolvedValueOnce({
        items: [makeComment(2, "Polling yorumu")],
        next_cursor: null,
        next_since: "since-2",
      } as never)
      .mockResolvedValue({
        items: [],
        next_cursor: null,
        next_since: "since-2",
      } as never);

    render(<ThreadComments threadId={7} />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText("İlk yorum")).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS);
    });
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(vi.mocked(fetchComments)).toHaveBeenCalledWith(7, {
      since: "since-1",
      limit: 50,
    });
    expect(screen.getByText("Polling yorumu")).toBeTruthy();

    act(() => {
      setDocumentVisibility("hidden");
    });
    const callsWhileHidden = vi.mocked(fetchComments).mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS * 3);
    });
    expect(vi.mocked(fetchComments).mock.calls.length).toBe(callsWhileHidden);

    act(() => {
      setDocumentVisibility("visible");
    });
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(vi.mocked(fetchComments).mock.calls.length).toBe(callsWhileHidden + 1);
  });
  it("shows a polling error without dropping comments and clears it on the next successful poll", async () => {
    vi.useFakeTimers();
    vi.mocked(fetchComments)
      .mockResolvedValueOnce({
        items: [makeComment(1, "İlk yorum")],
        next_cursor: null,
        next_since: "since-1",
      } as never)
      .mockRejectedValueOnce(new TypeError("offline"))
      .mockResolvedValueOnce({
        items: [makeComment(2, "Sonraki yorum")],
        next_cursor: null,
        next_since: "since-2",
      } as never);

    render(<ThreadComments threadId={7} />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText("İlk yorum")).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS);
    });
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText(/Sunucuya ulaşılamadı/)).toBeTruthy();
    expect(screen.getByText("İlk yorum")).toBeTruthy();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS);
    });
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText("Sonraki yorum")).toBeTruthy();
    expect(screen.queryByText(/Sunucuya ulaşılamadı/)).toBeNull();
  });

  it("reports a comment, disables its button after success and hides the button on removed comments", async () => {
    vi.mocked(fetchComments).mockResolvedValueOnce({
      items: [makeComment(1, "Bildirilecek yorum"), makeComment(2, null, { is_removed: true })],
      next_cursor: null,
      next_since: "since-1",
    } as never);
    vi.mocked(reportContent).mockResolvedValueOnce({
      id: 1,
      item_type: "comment",
      item_id: 1,
      answer_version: null,
      reason: "Uygunsuz",
      created_at: "2026-12-10T11:00:00Z",
    } as never);

    render(<ThreadComments threadId={7} />);

    expect(await screen.findByText("Bildirilecek yorum")).toBeTruthy();
    const buttons = screen.getAllByRole("button", { name: /Yorumu bildir/ });
    expect(buttons).toHaveLength(1);

    fireEvent.click(buttons[0]!);
    expect(await screen.findByRole("dialog")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "  Uygunsuz  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bildirim moderasyon kuyruğuna iletildi.")).toBeTruthy();
    expect(vi.mocked(reportContent)).toHaveBeenCalledWith("comment", 1, "Uygunsuz");
    const reportedButton = (await screen.findByRole("button", { name: /Bildirildi/ })) as HTMLButtonElement;
    expect(reportedButton.disabled).toBe(true);
  });

  it("keeps the comment report dialog open on ALREADY_REPORTED and validates an empty reason", async () => {
    vi.mocked(fetchComments).mockResolvedValueOnce({
      items: [makeComment(1, "Bildirilecek yorum")],
      next_cursor: null,
      next_since: "since-1",
    } as never);
    vi.mocked(reportContent).mockRejectedValueOnce(fail(409, "ALREADY_REPORTED"));

    render(<ThreadComments threadId={7} />);
    fireEvent.click(await screen.findByRole("button", { name: /Yorumu bildir/ }));

    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));
    expect(await screen.findByText("Bildirim gerekçesi boş olamaz.")).toBeTruthy();
    expect(vi.mocked(reportContent)).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Uygunsuz" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bu içeriği zaten bildirdiniz.")).toBeTruthy();
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("closes the comment report dialog, shows the message and reloads comments on ITEM_REMOVED", async () => {
    vi.mocked(fetchComments)
      .mockResolvedValueOnce({
        items: [makeComment(1, "Bildirilecek yorum")],
        next_cursor: null,
        next_since: "since-1",
      } as never)
      .mockResolvedValueOnce({
        items: [makeComment(1, null, { is_removed: true })],
        next_cursor: null,
        next_since: "since-1",
      } as never);
    vi.mocked(reportContent).mockRejectedValueOnce(fail(409, "ITEM_REMOVED"));

    render(<ThreadComments threadId={7} />);
    fireEvent.click(await screen.findByRole("button", { name: /Yorumu bildir/ }));
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Uygunsuz" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bu içerik zaten moderatör tarafından kaldırıldı.")).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(vi.mocked(fetchComments)).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Bu yorum bir moderatör tarafından kaldırıldı.")).toBeTruthy();
  });

});
