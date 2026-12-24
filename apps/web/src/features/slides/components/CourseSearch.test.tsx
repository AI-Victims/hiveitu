/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { fail, ok, renderSlides, routeGet, signIn, signOut } from "../testUtils";

vi.mock("../../../app/api", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() } }));

afterEach(() => {
  cleanup();
  signOut();
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const MINE = "/api/v1/communities/mine";
const COURSES = "/api/v1/courses";

const course = (id: number, code: string, name: string) => ({
  id,
  code,
  name,
  crn: null,
  instructors: [],
  demand_count: 0,
});

type Options = { params?: { query?: { q?: string } } };
function withCourses(handler: (q: string | undefined) => unknown) {
  routeGet(api.GET, {
    [MINE]: () => ok({ items: [], next_cursor: null }),
    [COURSES]: (options) => handler((options as Options).params?.query?.q),
  });
}

const courseCalls = () =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([path]) => path === COURSES);

async function type(text: string) {
  const box = await screen.findByRole("searchbox", { name: "Ders ara" });
  fireEvent.change(box, { target: { value: text } });
}

const wait = (ms: number) => act(() => new Promise((resolve) => setTimeout(resolve, ms)));

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

describe("CourseSearch", () => {
  it("says that courses the user has not joined are searched too", async () => {
    withCourses(() => ok({ items: [], next_cursor: null }));
    renderSlides("/slides");
    const box = await screen.findByRole("searchbox", { name: "Ders ara" });
    const help = document.getElementById(box.getAttribute("aria-describedby") ?? "");
    expect(help?.textContent).toMatch(/üye olmadığınız dersler/i);
  });

  it("does not search for an empty term", async () => {
    withCourses(() => ok({ items: [], next_cursor: null }));
    renderSlides("/slides");
    await type("   ");
    await wait(500);
    expect(courseCalls()).toHaveLength(0);
  });

  it("waits before searching and links the result to the course documents", async () => {
    withCourses(() => ok({ items: [course(42, "BLG 101E", "Bilgisayara Giriş")], next_cursor: null }));
    renderSlides("/slides");
    await type("blg");
    expect(courseCalls()).toHaveLength(0);

    const link = await screen.findByRole("link", { name: /BLG 101E/ });
    expect(link.getAttribute("href")).toBe("/slides/courses/42");
    expect(courseCalls()).toHaveLength(1);
    expect(courseCalls()[0]?.[1]).toEqual({ params: { query: { q: "blg", limit: 20 } } });
  });

  it("shows results like the course rows below, with the code badge (#466)", async () => {
    withCourses(() => ok({ items: [course(42, "BLG 101E", "Bilgisayara Giriş")], next_cursor: null }));
    renderSlides("/slides");
    await type("blg");

    // Kutu ada girmez: ekran okuyucu ders kodunu bir kez okur.
    const link = await screen.findByRole("link", { name: "Bilgisayara Giriş BLG 101E" });
    expect(within(link).getByTestId("course-code-badge").textContent).toBe("BLG101E");
  });

  it("does not let a late result replace the newer one", async () => {
    const first = deferred<unknown>();
    withCourses((q) =>
      q === "mat" ? first.promise : ok({ items: [course(42, "BLG 101E", "Bilgisayara Giriş")], next_cursor: null }),
    );
    renderSlides("/slides");
    await type("mat");
    await waitFor(() => expect(courseCalls()).toHaveLength(1));
    await type("blg");
    expect(await screen.findByRole("link", { name: /BLG 101E/ })).toBeTruthy();

    first.resolve(ok({ items: [course(9, "MAT 103", "Matematik")], next_cursor: null }));
    await wait(50);
    expect(screen.queryByText("MAT 103")).toBeNull();
    expect(screen.getByRole("link", { name: /BLG 101E/ })).toBeTruthy();
  });

  it("asks to narrow the search when there are more results", async () => {
    withCourses(() => ok({ items: [course(42, "BLG 101E", "Bilgisayara Giriş")], next_cursor: "c2" }));
    renderSlides("/slides");
    await type("b");
    expect(await screen.findByText(/aramayı daraltın/)).toBeTruthy();
  });

  it("explains when the course list is not loaded", async () => {
    withCourses(() => fail(404, "COURSE_LIST_NOT_AVAILABLE"));
    renderSlides("/slides");
    await type("blg");
    expect(await screen.findByText("Bu dönemin ders listesi henüz yüklenmedi.")).toBeTruthy();
  });

  it("says when nothing matches", async () => {
    withCourses(() => ok({ items: [], next_cursor: null }));
    renderSlides("/slides");
    await type("xyz");
    expect(await screen.findByText(/eşleşen ders yok/)).toBeTruthy();
  });
});
