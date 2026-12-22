/* @vitest-environment jsdom */
import { act, cleanup, render } from "@testing-library/react";
import { useRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useKeepPosition } from "./useKeepPosition";

const ROW = 100;
let scrollY = 0;
/** Bölümün üstündeki başlık ve ilk mesajın yüksekliği. */
let above = 300;

/** Sahte yerleşim: her satır 100 px, bölüm `above`'dan başlar. */
function fakeRect(this: HTMLElement): DOMRect {
  const rows = [...document.querySelectorAll("[data-row]")];
  const index = rows.indexOf(this);
  const top = above + Math.max(index, 0) * ROW - scrollY;
  const height = index < 0 ? rows.length * ROW : ROW;
  return { top, bottom: top + height, height } as DOMRect;
}

function List({ ids, notice = false }: { ids: number[]; notice?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useKeepPosition(ref, ids[0] ?? null);
  return (
    <section ref={ref}>
      {notice ? <p data-row="">Uyarı</p> : null}
      {ids.map((id) => (
        <p key={id} data-row="" data-comment-id={id} />
      ))}
    </section>
  );
}

const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
const topOf = (id: number) =>
  document.querySelector(`[data-comment-id="${id}"]`)!.getBoundingClientRect().top;
function scrollTo(y: number) {
  scrollY = y;
  act(() => void window.dispatchEvent(new Event("scroll")));
}

beforeEach(() => {
  scrollY = 0;
  above = 300;
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(fakeRect);
  vi.spyOn(window, "scrollY", "get").mockImplementation(() => scrollY);
  vi.stubGlobal("scrollBy", (_x: number, y: number) => {
    scrollY += y;
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("useKeepPosition", () => {
  it("keeps the comment on screen in place when older ones are added above", () => {
    const view = render(<List ids={range(36, 65)} />);
    scrollTo(250);
    const before = topOf(36);
    view.rerender(<List ids={range(6, 65)} />);
    expect(topOf(36)).toBe(before);
    expect(scrollY).toBe(3250);

    view.rerender(<List ids={range(1, 65)} />);
    expect(scrollY).toBe(3750);
  });

  it("does not move when comments are added below", () => {
    const view = render(<List ids={range(1, 30)} />);
    scrollTo(1000);
    view.rerender(<List ids={range(1, 31)} />);
    expect(scrollY).toBe(1000);
  });

  it("does not undo scrolling that happened just before the update", () => {
    const view = render(<List ids={range(36, 65)} />);
    scrollTo(1000);
    scrollY = 1040; // tarayıcı `scroll` olayını henüz göndermedi
    view.rerender(<List ids={range(6, 65)} />);
    expect(scrollY).toBe(4040);
  });

  it("absorbs a notice above the list only when the top of the section is out of view", () => {
    const view = render(<List ids={range(1, 30)} />);
    view.rerender(<List ids={range(1, 30)} notice />);
    expect(scrollY).toBe(0);

    view.rerender(<List ids={range(1, 30)} />);
    scrollTo(1000);
    view.rerender(<List ids={range(1, 30)} notice />);
    expect(scrollY).toBe(1100);
  });
});
