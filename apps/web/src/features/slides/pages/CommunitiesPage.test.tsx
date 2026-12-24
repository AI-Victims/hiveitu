/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { community, fail, ok, renderSlides, routeGet, signIn, signOut } from "../testUtils";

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

const firstPageCalls = (path: string) =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(
    ([p, options]) => p === path && !(options as { params?: { query?: { cursor?: string } } })?.params?.query?.cursor,
  ).length;

describe("CommunitiesPage", () => {
  it("lists my communities; a community without a course cannot be opened", async () => {
    routeGet(api.GET, {
      [MINE]: () =>
        ok({
          items: [community, { ...community, id: 8, course_id: null, code: "BLG 999", name: "Eski ders" }],
          next_cursor: null,
        }),
    });
    renderSlides("/slides");

    const link = await screen.findByRole("link", { name: /BLG 101E/ });
    expect(link.getAttribute("href")).toBe("/slides/courses/42");
    // Kutu ada girmez: ekran okuyucu ders kodunu bir kez okur.
    expect(screen.getByRole("link", { name: `${community.name} BLG 101E` })).toBe(link);
    expect(within(link).getByTestId("course-code-badge").textContent).toBe("BLG101E");

    const closed = within(screen.getByRole("listitem"));
    expect(closed.getByText("Eski ders")).toBeTruthy();
    expect(closed.getByText(/^BLG 999 · Bu topluluk bir derse bağlı olmadığı için/)).toBeTruthy();
    expect(closed.getByTestId("course-code-badge").textContent).toBe("BLG999");
    expect(screen.queryByRole("link", { name: /BLG 999/ })).toBeNull();
  });

  it("shows an explanatory empty state", async () => {
    routeGet(api.GET, { [MINE]: () => ok({ items: [], next_cursor: null }) });
    renderSlides("/slides");
    expect(await screen.findByRole("heading", { name: "Henüz bir ders topluluğuna üye değilsiniz" })).toBeTruthy();
    expect(screen.getByTestId("empty-illustration-slides")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Derslere göz at" }).getAttribute("href")).toBe("/courses");
  });

  it("keeps the courses link of the empty state inside /embed (#464)", async () => {
    routeGet(api.GET, { [MINE]: () => ok({ items: [], next_cursor: null }) });
    renderSlides("/embed/slides");
    const link = await screen.findByRole("link", { name: "Derslere göz at" });
    expect(link.getAttribute("href")).toBe("/embed/courses");
  });

  it("does not show the empty state on errors (#464)", async () => {
    routeGet(api.GET, { [MINE]: () => fail(400, "VALIDATION_ERROR") });
    renderSlides("/slides");
    expect(await screen.findByRole("button", { name: "Tekrar dene" })).toBeTruthy();
    expect(screen.queryByTestId("empty-illustration-slides")).toBeNull();
  });

  it("loads the next page with the cursor", async () => {
    routeGet(api.GET, {
      [MINE]: ({ params }) =>
        params?.query?.cursor === "c2"
          ? ok({ items: [{ ...community, id: 9, course_id: 43, code: "MAT 103E" }], next_cursor: null })
          : ok({ items: [community], next_cursor: "c2" }),
    });
    renderSlides("/slides");

    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    expect(await screen.findByRole("link", { name: /MAT 103E/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: /BLG 101E/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("retries a failed background refresh with a refetch, not the next page", async () => {
    let broken = false;
    routeGet(api.GET, {
      [MINE]: () =>
        broken
          ? { error: { error: { code: "VALIDATION_ERROR" } }, response: { status: 400 } }
          : ok({ items: [community], next_cursor: null }),
    });
    const { queryClient } = renderSlides("/slides");
    expect(await screen.findByRole("link", { name: /BLG 101E/ })).toBeTruthy();

    broken = true;
    await act(() => queryClient.refetchQueries());
    const retry = await screen.findByRole("button", { name: "Tekrar dene" });
    const calls = vi.mocked(api.GET).mock.calls.length;

    broken = false;
    fireEvent.click(retry);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull());
    expect(vi.mocked(api.GET).mock.calls.length).toBe(calls + 1);
  });

  it("retries INVALID_CURSOR on the next page from the first page", async () => {
    routeGet(api.GET, {
      [MINE]: ({ params }) =>
        params?.query?.cursor === "c2" ? fail(400, "INVALID_CURSOR") : ok({ items: [community], next_cursor: "c2" }),
    });
    renderSlides("/slides");
    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    fireEvent.click(await screen.findByRole("button", { name: "Tekrar dene" }));
    await waitFor(() => expect(firstPageCalls(MINE)).toBe(2));
  });

  it("keeps links inside /embed", async () => {
    routeGet(api.GET, { [MINE]: () => ok({ items: [community], next_cursor: null }) });
    renderSlides("/embed/slides");
    const link = await screen.findByRole("link", { name: /BLG 101E/ });
    expect(link.getAttribute("href")).toBe("/embed/slides/courses/42");
  });

  it("asks to sign in without sending a request when there is no session", async () => {
    signOut();
    renderSlides("/slides");
    const login = await screen.findByRole("link", { name: "Giriş yap" });
    expect(login.getAttribute("href")).toBe("/auth/login");
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("in embed mode without a session tells the user to sign in on the app", async () => {
    signOut();
    renderSlides("/embed/slides/courses/42/documents/5");
    expect(await screen.findByText(/uygulamada oturum açtıktan sonra/)).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
    expect(api.POST).not.toHaveBeenCalled();
  });

  describe("course search position", () => {
    const COURSES = "/api/v1/courses";
    const found = { id: 77, code: "FIZ 101", name: "Fizik I", crn: null, instructors: [], demand_count: 0 };
    const searchBox = () => screen.getByRole("searchbox", { name: "Ders ara" });
    const isBefore = (first: Element, second: Element) =>
      (first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
    const myCoursesHeading = () => screen.queryByRole("heading", { level: 2, name: "Derslerim" });

    async function searchWorks() {
      fireEvent.change(searchBox(), { target: { value: "fiz" } });
      expect(await screen.findByRole("link", { name: /FIZ 101/ })).toBeTruthy();
    }

    it("puts the search between the description and my courses, without taking the focus", async () => {
      routeGet(api.GET, { [MINE]: () => ok({ items: [community], next_cursor: null }) });
      renderSlides("/slides");

      const link = await screen.findByRole("link", { name: /BLG 101E/ });
      const heading = screen.getByRole("heading", { level: 2, name: "Derslerim" });
      expect(isBefore(screen.getByText(/^Bir ders seçin/), searchBox())).toBe(true);
      expect(isBefore(searchBox(), heading)).toBe(true);
      expect(isBefore(heading, link)).toBe(true);
      expect(document.activeElement).toBe(document.body);
    });

    it("keeps the search results apart from my courses", async () => {
      routeGet(api.GET, {
        [MINE]: () => ok({ items: [community], next_cursor: null }),
        [COURSES]: () => ok({ items: [found], next_cursor: null }),
      });
      renderSlides("/slides");
      await screen.findByRole("link", { name: /BLG 101E/ });
      await searchWorks();

      const results = within(screen.getByRole("list", { name: "Arama sonuçları" }));
      const mine = within(screen.getByRole("list", { name: "Derslerim" }));
      expect(results.getByRole("link", { name: /FIZ 101/ })).toBeTruthy();
      expect(results.queryByRole("link", { name: /BLG 101E/ })).toBeNull();
      expect(mine.getByRole("link", { name: /BLG 101E/ })).toBeTruthy();
      expect(mine.queryByRole("link", { name: /FIZ 101/ })).toBeNull();
      expect(isBefore(screen.getByRole("link", { name: /FIZ 101/ }), myCoursesHeading()!)).toBe(true);
    });

    it.each([
      ["loading", () => new Promise(() => {}), () => screen.findByLabelText("Yükleniyor")],
      ["empty", () => ok({ items: [], next_cursor: null }), () => screen.findByRole("heading", { name: /üye değilsiniz/ })],
      ["failed", () => fail(400, "VALIDATION_ERROR"), () => screen.findByRole("button", { name: "Tekrar dene" })],
    ])("can search while my courses are %s, without a heading for them", async (_state, mine, findState) => {
      routeGet(api.GET, { [MINE]: mine, [COURSES]: () => ok({ items: [found], next_cursor: null }) });
      renderSlides("/slides");

      expect(isBefore(searchBox(), await findState())).toBe(true);
      expect(myCoursesHeading()).toBeNull();
      await searchWorks();
    });
  });
});
