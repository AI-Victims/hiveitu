/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createComment, fetchComments, reportContent, type Comment, type CommentPage } from "../api";
import { THREAD_POLL_INTERVAL_MS, ThreadComments } from "./ThreadComments";

vi.mock("../api", () => ({
  fetchComments: vi.fn(),
  createComment: vi.fn(),
  reportContent: vi.fn(),
}));

const OLDER = "Daha eski yorumları göster";
const BASE = Date.parse("2026-12-10T08:00:00Z");
const at = (minutes: number) => new Date(BASE + minutes * 60_000).toISOString();

function makeComment(id: number, overrides: Partial<Comment> = {}): Comment {
  return {
    id,
    thread_id: 7,
    body: `Yorum ${id}`,
    author: { id: 1, full_name: "Ayşe Yılmaz" },
    created_at: at(id),
    updated_at: at(id),
    is_removed: false,
    ...overrides,
  };
}

const removed = (id: number) =>
  makeComment(id, { body: null, is_removed: true, updated_at: at(1000) });

/** Backend gibi sayfalar: en yeni sayfa önce, sayfanın içi eskiden yeniye. */
let server: Comment[];
/** Sıradaki `since` yanıtı; boşsa değişiklik yok. */
let changes: Comment[];

function pageOf(options: { cursor?: string; limit?: number }, nextSince: string | null = "s0"): CommentPage {
  const limit = options.limit ?? 30;
  const before = options.cursor === undefined ? Infinity : Number(options.cursor);
  const all = server.filter((comment) => comment.id < before);
  const items = all.slice(-limit);
  return {
    items,
    next_cursor: all.length > limit ? String(items[0]!.id) : null,
    next_since: options.cursor === undefined ? nextSince : null,
  };
}

async function respond(options: { since?: string; cursor?: string; limit?: number } = {}): Promise<CommentPage> {
  if (options.since === undefined) return pageOf(options);
  const items = changes;
  changes = [];
  return { items, next_cursor: null, next_since: "s1" };
}

const flush = () => act(async () => void (await vi.advanceTimersByTimeAsync(0)));
const poll = () => act(async () => void (await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS)));
const olderButton = () => screen.queryByRole("button", { name: OLDER });
async function showOlder() {
  fireEvent.click(screen.getByRole("button", { name: OLDER }));
  await flush();
}
const shownIds = () =>
  screen.getAllByText(/^(Yorum \d+|Bu yorum bir moderatör)/).map((node) => {
    const id = /\d+/.exec(node.textContent ?? "");
    return id ? Number(id[0]) : "kaldırıldı";
  });
const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
const optionsSent = () => vi.mocked(fetchComments).mock.calls.map(([, options]) => options ?? {});

async function open(count = 65) {
  server = range(1, count).map((id) => makeComment(id));
  render(<ThreadComments threadId={7} />);
  await flush();
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers();
  changes = [];
  vi.mocked(fetchComments).mockImplementation((_id, options) => respond(options));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("eski yorumlar", () => {
  it("shows all 65 comments in two presses, in order, then hides the button", async () => {
    await open();
    expect(shownIds()).toEqual(range(36, 65));

    await showOlder();
    expect(shownIds()).toEqual(range(6, 65));

    await showOlder();
    expect(shownIds()).toEqual(range(1, 65));
    expect(olderButton()).toBeNull();
  });

  it("does not show the button when everything fits on the first page", async () => {
    await open(30);
    expect(shownIds()).toHaveLength(30);
    expect(olderButton()).toBeNull();
  });

  it("keeps both the older page and a comment that arrives while it loads", async () => {
    await open();
    let finish: (page: CommentPage) => void = () => {};
    vi.mocked(fetchComments).mockImplementation((_id, options) =>
      options?.cursor ? new Promise((resolve) => (finish = resolve)) : respond(options),
    );
    fireEvent.click(screen.getByRole("button", { name: OLDER }));
    // İkinci basış ikinci istek atmaz.
    fireEvent.click(screen.getByRole("button", { name: "Yükleniyor…" }));

    changes = [makeComment(66)];
    await poll();
    finish(pageOf({ cursor: "36", limit: 30 }));
    await flush();

    expect(shownIds()).toEqual(range(6, 66));
    expect(optionsSent().filter((options) => options.cursor)).toHaveLength(1);
  });

  it("keeps the comments when an older page fails, and can try again", async () => {
    await open();
    vi.mocked(fetchComments).mockRejectedValueOnce(new TypeError("offline"));
    await showOlder();

    expect(screen.getByText(/Sunucuya ulaşılamadı/)).toBeTruthy();
    expect(shownIds()).toEqual(range(36, 65));

    await showOlder();
    expect(screen.queryByText(/Sunucuya ulaşılamadı/)).toBeNull();
    expect(shownIds()).toEqual(range(6, 65));
  });
});

describe("since ve cursor birlikte", () => {
  it("does not list a changed comment whose page is not loaded yet, then shows its latest state", async () => {
    await open();
    changes = [removed(10)];
    await poll();
    expect(shownIds()).toEqual(range(36, 65));

    // Sayfa, kaldırmadan önce hazırlanmış eski hâliyle gelse de kaldırılmış görünür.
    await showOlder();
    expect(screen.queryByText("Yorum 10")).toBeNull();
    expect(shownIds()).toEqual([...range(6, 9), "kaldırıldı", ...range(11, 65)]);
  });

  it("updates an older comment that is already loaded", async () => {
    await open();
    await showOlder();
    changes = [removed(10)];
    await poll();
    expect(screen.queryByText("Yorum 10")).toBeNull();
    expect(shownIds()).toHaveLength(60);
  });

  it("keeps the two tokens apart", async () => {
    await open();
    await poll();
    await showOlder();
    await poll();
    await showOlder();
    expect(optionsSent()).toEqual([
      { limit: 30 },
      { since: "s0", limit: 50 },
      { cursor: "36", limit: 30 },
      { since: "s1", limit: 50 },
      { cursor: "6", limit: 30 },
    ]);
  });

  it("does not let a refresh without since replace the older-page cursor", async () => {
    vi.mocked(fetchComments).mockImplementation(async (_id, options = {}) => pageOf(options, null));
    await open();
    await showOlder();
    expect(shownIds()).toEqual(range(6, 65));

    // `next_since` boş geldi: yenileme `since`'siz gider ve kendi `next_cursor`'ını döner ("16").
    await poll();
    expect(optionsSent().at(-1)).toEqual({ since: undefined, limit: 50 });
    expect(shownIds()).toEqual(range(6, 65));

    await showOlder();
    expect(optionsSent().at(-1)).toEqual({ cursor: "6", limit: 30 });
    expect(shownIds()).toEqual(range(1, 65));
    await poll();
    expect(olderButton()).toBeNull();
  });
});

describe("sıfırlama", () => {
  it("starts over on retry and ignores an older page of the previous thread", async () => {
    server = range(1, 65).map((id) => makeComment(id));
    const view = render(<ThreadComments threadId={7} />);
    await flush();
    let finish: (page: CommentPage) => void = () => {};
    vi.mocked(fetchComments).mockImplementationOnce(() => new Promise((resolve) => (finish = resolve)));
    fireEvent.click(screen.getByRole("button", { name: OLDER }));

    server = range(101, 140).map((id) => makeComment(id));
    view.rerender(<ThreadComments threadId={8} />);
    await flush();
    finish({ items: [makeComment(5)], next_cursor: null, next_since: null });
    await flush();

    expect(shownIds()).toEqual(range(111, 140));
    await showOlder();
    expect(shownIds()).toEqual(range(101, 140));
  });

  it("offers older comments after the first load failed, by retry or by itself", async () => {
    vi.mocked(fetchComments).mockRejectedValueOnce(new TypeError("offline"));
    await open();
    expect(screen.queryByText(/Henüz yorum yok/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Tekrar dene" }));
    await flush();
    expect(shownIds()).toEqual(range(36, 65));
    expect(olderButton()).toBeTruthy();

    cleanup();
    vi.mocked(fetchComments).mockRejectedValueOnce(new TypeError("offline"));
    await open();
    await poll();
    expect(shownIds()).toEqual(range(36, 65));
    expect(olderButton()).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull();
  });

  it("keeps the loaded older comments when a reported one turns out to be removed", async () => {
    await open();
    await showOlder();
    vi.mocked(reportContent).mockRejectedValueOnce({ error: { code: "ITEM_REMOVED" } });
    changes = [removed(10)];

    fireEvent.click(screen.getByRole("button", { name: /Yorumu bildir: .* Yorum 10$/ }));
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), { target: { value: "Uygunsuz" } });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));
    await flush();

    expect(screen.queryByText("Yorum 10")).toBeNull();
    expect(screen.getByText("Yorum 6")).toBeTruthy();
  });
});

describe("ekran okuyucu ve klavye", () => {
  it("puts older comments outside the live log and announces only their number", async () => {
    await open();
    await showOlder();
    const log = screen.getByRole("log");
    expect(within(log).queryByText("Yorum 35")).toBeNull();
    expect(within(log).getByText("Yorum 36")).toBeTruthy();
    const older = screen.getByRole("group", { name: "Daha eski yorumlar" });
    expect(within(older).getByText("Yorum 35")).toBeTruthy();
    expect(older.closest("[aria-live]")).toBeNull();
    expect(screen.getByRole("status").textContent).toBe("30 eski yorum yüklendi. Toplam 60 yorum gösteriliyor.");

    changes = [makeComment(66)];
    await poll();
    expect(within(log).getByText("Yorum 66")).toBeTruthy();
  });

  it("moves the focus to the heading when the button disappears", async () => {
    await open(40);
    screen.getByRole("button", { name: OLDER }).focus();
    await showOlder();
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Yorumlar" }));
  });

  it("keeps the text and the focus while a new comment arrives", async () => {
    await open();
    const box = screen.getByLabelText("Yorum yaz") as HTMLTextAreaElement;
    box.focus();
    fireEvent.change(box, { target: { value: "Yarım kalan" } });
    box.setSelectionRange(3, 3);

    changes = [makeComment(66)];
    await poll();
    await showOlder();

    expect(screen.getByText("Yorum 66")).toBeTruthy();
    expect(screen.getByLabelText("Yorum yaz")).toBe(box);
    expect(box.value).toBe("Yarım kalan");
    expect(document.activeElement).toBe(box);
    expect(box.selectionStart).toBe(3);
  });

  it("addresses the reader formally when there are no comments", async () => {
    await open(0);
    expect(screen.getByText("Henüz yorum yok. İlk yorumu siz yazabilirsiniz.")).toBeTruthy();
    expect(vi.mocked(createComment)).not.toHaveBeenCalled();
  });
});
