/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createComment, fetchComments, type Comment } from "../api";
import { THREAD_POLL_INTERVAL_MS, ThreadComments } from "./ThreadComments";

vi.mock("../api", () => ({ fetchComments: vi.fn(), createComment: vi.fn(), reportContent: vi.fn() }));

const SCREEN = 700;
const ROW = 100;
/** Başlık, ilk mesaj, yazma kutusu ve boşluklar. */
const REST = 400;

let scrollY = 0;
let changes: Comment[];

const rows = () => document.querySelectorAll("[data-comment-id]").length;
const bottom = () => Math.max(0, REST + rows() * ROW - SCREEN);

function makeComment(id: number): Comment {
  const time = new Date(Date.parse("2026-12-10T08:00:00Z") + id * 60_000).toISOString();
  return {
    id,
    thread_id: 7,
    body: `Yorum ${id}`,
    author: { id: 1, full_name: "Ayşe Yılmaz" },
    created_at: time,
    updated_at: time,
    is_removed: false,
  };
}

const flush = () => act(async () => void (await vi.advanceTimersByTimeAsync(0)));
const poll = () => act(async () => void (await vi.advanceTimersByTimeAsync(THREAD_POLL_INTERVAL_MS)));
function userScrollsTo(y: number) {
  scrollY = y;
  act(() => void window.dispatchEvent(new Event("scroll")));
}

/** İlk sayfa, `answer()` çağrılınca gelir: kullanıcı ondan önce kaydırabilsin. */
function open(count: number) {
  const items = Array.from({ length: count }, (_, i) => makeComment(i + 1));
  let answer: () => void = () => {};
  vi.mocked(fetchComments).mockImplementation(async (_id, options = {}) => {
    if (options.since !== undefined) {
      const changed = changes;
      changes = [];
      return { items: changed, next_cursor: null, next_since: "s" };
    }
    if (options.cursor !== undefined) return { items: [makeComment(0)], next_cursor: null, next_since: null };
    await new Promise<void>((resolve) => (answer = resolve));
    return { items, next_cursor: "c", next_since: "s" };
  });
  const titleRef = createRef<HTMLHeadingElement>();
  render(
    <>
      <h1 ref={titleRef} tabIndex={-1}>
        Tartışma
      </h1>
      <ThreadComments threadId={7} titleRef={titleRef} />
    </>,
  );
  return async () => {
    answer();
    await flush();
  };
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers();
  scrollY = 0;
  changes = [];
  vi.stubGlobal("innerHeight", SCREEN);
  vi.spyOn(window, "scrollY", "get").mockImplementation(() => scrollY);
  vi.stubGlobal("scrollTo", (_x: number, y: number) => {
    scrollY = Math.min(Math.max(0, y), bottom());
    window.dispatchEvent(new Event("scroll"));
  });
  vi.stubGlobal("scrollBy", (_x: number, y: number) => {
    scrollY += y;
  });
  vi.spyOn(document.documentElement, "scrollHeight", "get").mockImplementation(() => REST + rows() * ROW);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const index = [...document.querySelectorAll("[data-comment-id]")].indexOf(this);
    const top = 200 + Math.max(index, 0) * ROW - scrollY;
    const height = index >= 0 ? ROW : 200 + rows() * ROW;
    return { top, bottom: top + height, height } as DOMRect;
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("açılış", () => {
  it("opens at the bottom once, without taking the focus", async () => {
    await open(30)();
    expect(scrollY).toBe(bottom());
    expect(document.activeElement).toBe(document.body);

    userScrollsTo(500);
    await poll();
    expect(scrollY).toBe(500);
  });

  it("stays at the top when the comments section fits on the screen", async () => {
    await open(4)();
    expect(bottom()).toBeGreaterThan(0);
    expect(scrollY).toBe(0);
  });

  it.each(["wheel", "touchmove", "pointerdown", "keydown"])(
    "does not move when the user already acted (%s)",
    async (type) => {
      const answer = open(30);
      await flush();
      fireEvent(window, new Event(type));
      await answer();
      expect(scrollY).toBe(0);
    },
  );
});

describe("yeni yorum gelince", () => {
  it.each([
    ["follows at 80 px from the bottom", 80, true],
    ["stays put at 81 px from the bottom", 81, false],
  ])("%s", async (_name, distance, follows) => {
    await open(30)();
    const before = bottom() - distance;
    userScrollsTo(before);
    changes = [makeComment(31)];
    await poll();
    expect(screen.getByText("Yorum 31")).toBeTruthy();
    expect(scrollY).toBe(follows ? bottom() : before);
  });

  it("keeps the text and the focus while following", async () => {
    await open(30)();
    const box = screen.getByLabelText("Yorum yaz") as HTMLTextAreaElement;
    box.focus();
    fireEvent.change(box, { target: { value: "Yarım kalan" } });
    changes = [makeComment(31)];
    await poll();
    expect(scrollY).toBe(bottom());
    expect(document.activeElement).toBe(box);
    expect(box.value).toBe("Yarım kalan");
  });

  it("does not go to the bottom when older comments are loaded", async () => {
    await open(30)();
    userScrollsTo(0);
    fireEvent.click(screen.getByRole("button", { name: "Daha eski yorumları göster" }));
    await flush();
    expect(scrollY).toBe(ROW);
  });

  it("always shows the user's own comment", async () => {
    await open(30)();
    userScrollsTo(100);
    vi.mocked(createComment).mockResolvedValueOnce(makeComment(31));
    fireEvent.change(screen.getByLabelText("Yorum yaz"), { target: { value: "Yorum 31" } });
    fireEvent.click(screen.getByRole("button", { name: "Yorumu gönder" }));
    await flush();
    expect(scrollY).toBe(bottom());
  });
});

describe("düğmeler", () => {
  it("'Yorum yaz' goes to the bottom and focuses the box", async () => {
    await open(30)();
    userScrollsTo(0);
    fireEvent.click(screen.getByRole("button", { name: "Yorum yaz" }));
    expect(scrollY).toBe(bottom());
    expect(document.activeElement).toBe(screen.getByLabelText("Yorum yaz"));
  });

  it("'Başa git' goes to the top and moves the focus to the title", async () => {
    await open(30)();
    fireEvent.click(screen.getByRole("button", { name: "Başa git" }));
    expect(scrollY).toBe(0);
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Tartışma" }));
  });
});
