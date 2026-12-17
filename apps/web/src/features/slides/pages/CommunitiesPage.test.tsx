/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { community, ok, renderSlides, routeGet, signIn, signOut } from "../testUtils";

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
    expect(screen.getByText("BLG 999")).toBeTruthy();
    expect(screen.queryByRole("link", { name: /BLG 999/ })).toBeNull();
  });

  it("shows an explanatory empty state", async () => {
    routeGet(api.GET, { [MINE]: () => ok({ items: [], next_cursor: null }) });
    renderSlides("/slides");
    expect(await screen.findByText(/henüz bir ders topluluğuna üye değilsin/i)).toBeTruthy();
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
});
