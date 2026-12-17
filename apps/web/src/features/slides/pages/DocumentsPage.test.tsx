/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { community, doc, fail, ok, renderSlides, routeGet, signIn, signOut } from "../testUtils";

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
const COURSE_COMMUNITY = "/api/v1/communities/courses/{course_id}";
const docCalls = () =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([path]) => path === DOCS).length;

const firstPageCalls = (path: string) =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(
    ([p, options]) => p === path && !(options as { params?: { query?: { cursor?: string } } })?.params?.query?.cursor,
  ).length;

describe("DocumentsPage", () => {
  it("lists the course documents with links and a back link", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
    });
    renderSlides("/slides/courses/42");

    const link = await screen.findByRole("link", { name: /Hafta 5/ });
    expect(link.getAttribute("href")).toBe("/slides/courses/42/documents/5");
    expect(screen.getByRole("link", { name: /Derslerim/ }).getAttribute("href")).toBe("/slides");
    expect(await screen.findByText(/BLG 101E/)).toBeTruthy();
  });

  it("keeps document and back links inside /embed", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
    });
    renderSlides("/embed/slides/courses/42");

    const link = await screen.findByRole("link", { name: /Hafta 5/ });
    expect(link.getAttribute("href")).toBe("/embed/slides/courses/42/documents/5");
    expect(screen.getByRole("link", { name: /Derslerim/ }).getAttribute("href")).toBe(
      "/embed/slides",
    );
  });

  it("loads more documents with the cursor", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) =>
        params?.query?.cursor === "c2"
          ? ok({ items: [doc(6)], next_cursor: null })
          : ok({ items: [doc(5)], next_cursor: "c2" }),
    });
    renderSlides("/slides/courses/42");

    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    expect(await screen.findByRole("link", { name: /Hafta 6/ })).toBeTruthy();
  });

  it("does not block the page when the course title request fails", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => fail(404, "COURSE_NOT_FOUND"),
      [DOCS]: () => ok({ items: [doc(5)], next_cursor: null }),
    });
    renderSlides("/slides/courses/42");
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Ders dokümanları" })).toBeTruthy();
  });

  it.each(["abc", "0", "-1", "1.5"])("shows not found for invalid id %s without a request", async (id) => {
    renderSlides(`/slides/courses/${id}`);
    expect(await screen.findByText("Ders bulunamadı.")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("offers to join on 403 and reloads the list after joining", async () => {
    let member = false;
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok({ ...community, is_member: member }),
      [DOCS]: () =>
        member
          ? ok({ items: [doc(5)], next_cursor: null })
          : fail(403, "NOT_COMMUNITY_MEMBER"),
    });
    vi.mocked(api.PUT).mockImplementation((async () => {
      member = true;
      return ok({ ...community, is_member: true });
    }) as never);
    renderSlides("/slides/courses/42");

    fireEvent.click(await screen.findByRole("button", { name: "Topluluğa katıl" }));
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();
    expect(api.PUT).toHaveBeenCalledWith("/api/v1/communities/{community_id}/membership", {
      params: { path: { community_id: 7 } },
    });
    expect(screen.queryByRole("button", { name: "Topluluğa katıl" })).toBeNull();
  });

  it("explains that only students can join when joining returns 403 FORBIDDEN", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok({ ...community, is_member: false }),
      [DOCS]: () => fail(403, "NOT_COMMUNITY_MEMBER"),
    });
    vi.mocked(api.PUT).mockResolvedValue(fail(403, "FORBIDDEN") as never);
    renderSlides("/slides/courses/42");

    fireEvent.click(await screen.findByRole("button", { name: "Topluluğa katıl" }));
    expect(await screen.findByText("Topluluğa yalnızca öğrenci hesapları katılabilir.")).toBeTruthy();
  });

  it("hides a cached list when a refresh returns 403", async () => {
    let forbidden = false;
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () =>
        forbidden ? fail(403, "NOT_COMMUNITY_MEMBER") : ok({ items: [doc(5)], next_cursor: null }),
    });
    const { queryClient } = renderSlides("/slides/courses/42");
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();

    forbidden = true;
    await act(() => queryClient.refetchQueries());
    await waitFor(() => expect(screen.queryByRole("link", { name: /Hafta 5/ })).toBeNull());
    expect(screen.getByRole("button", { name: "Topluluğa katıl" })).toBeTruthy();
  });

  it("retries a failed background refresh with a refetch, not the next page", async () => {
    let broken = false;
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () =>
        broken ? fail(400, "VALIDATION_ERROR") : ok({ items: [doc(5)], next_cursor: null }),
    });
    const { queryClient } = renderSlides("/slides/courses/42");
    expect(await screen.findByRole("link", { name: /Hafta 5/ })).toBeTruthy();

    broken = true;
    await act(() => queryClient.refetchQueries({ queryKey: ["slides", "documents"] }));
    const retry = await screen.findByRole("button", { name: "Tekrar dene" });
    const before = docCalls();

    broken = false;
    fireEvent.click(retry);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull());
    expect(docCalls()).toBe(before + 1);
  });

  it("retries INVALID_CURSOR on the next page from the first page", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: ({ params }) =>
        params?.query?.cursor === "c2" ? fail(400, "INVALID_CURSOR") : ok({ items: [doc(5)], next_cursor: "c2" }),
    });
    renderSlides("/slides/courses/42");
    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    fireEvent.click(await screen.findByRole("button", { name: "Tekrar dene" }));
    await waitFor(() => expect(firstPageCalls(DOCS)).toBe(2));
  });

  it("shows the server message for an unknown code", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => ({ error: { error: { code: "NEW_CODE", message: "Sunucudan gelen açıklama." } }, response: { status: 409 } }),
    });
    renderSlides("/slides/courses/42");
    expect(await screen.findByText("Sunucudan gelen açıklama.")).toBeTruthy();
  });

  it("does not retry 4xx and retries a 5xx once", async () => {
    routeGet(api.GET, {
      [COURSE_COMMUNITY]: () => ok(community),
      [DOCS]: () => fail(503, "SLIDES_INDEX_UNAVAILABLE"),
    });
    renderSlides("/slides/courses/42");
    expect(await screen.findByText(/Slayt arama servisi/)).toBeTruthy();
    expect(docCalls()).toBe(2);
  });
});
