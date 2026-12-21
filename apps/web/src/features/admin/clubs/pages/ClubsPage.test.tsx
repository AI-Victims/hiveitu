/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  ME,
  type Options,
  calls,
  fail,
  me,
  ok,
  page,
  renderRoutes,
  routeApi,
  signIn,
  signOut,
  takeUnexpected,
} from "../../common/testUtils";
import routes from "../routes";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const CLUBS = "/api/v1/clubs";
const CREATE = "/api/v1/admin/clubs";
const FORBIDDEN_TEXT = "Bu sayfa yalnızca yöneticiler içindir.";

afterEach(() => {
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const club = (id: number, name: string) => ({ id, name, can_manage: true });

function setup({
  current = ok(me()),
  clubs = () => page([club(1, "Satranç Kulübü")]) as unknown,
  post = () => ok({ id: 9, name: "Dağcılık Kulübü" }, 201) as unknown,
}: {
  current?: unknown;
  clubs?: (options: Options) => unknown;
  post?: (options: Options) => unknown;
} = {}) {
  routeApi(api.GET, { [ME]: () => current, [CLUBS]: clubs });
  routeApi(api.POST, { [CREATE]: post });
  return renderRoutes(routes, "/admin/clubs");
}

const NAME = () => screen.getByRole("textbox", { name: "Kulüp adı" });
const CREATE_BUTTON = () => screen.getByRole("button", { name: "Kulüp oluştur" });

describe("access", () => {
  it("asks for sign-in without a session and sends no request", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("shows the admin-only message to a non-admin and lists nothing", async () => {
    setup({ current: ok(me(["student", "club_representative"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, CLUBS)).toHaveLength(0);
    expect(screen.queryByRole("textbox", { name: "Kulüp adı" })).toBeNull();
  });

  it("shows the admin-only message when the server answers 403", async () => {
    setup({ clubs: () => fail(403, "FORBIDDEN") });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
  });

  it("is admin-only in the menu and never in embed mode", () => {
    for (const route of routes) {
      expect(route.embed).toBeFalsy();
      if (route.navLabel) expect(route.navRoles).toEqual(["admin"]);
    }
    expect(routes.find((r) => r.navLabel)?.navLabel).toBe("Kulüpler");
  });
});

describe("club list", () => {
  it("lists clubs with a link to their representatives", async () => {
    setup({ clubs: () => page([club(1, "Satranç Kulübü"), club(2, "Müzik Kulübü")]) });
    const chess = await screen.findByRole("listitem", { name: "Satranç Kulübü" });
    const link = within(chess).getByRole("link", { name: "Temsilciler" });
    expect(link.getAttribute("href")).toBe("/admin/clubs/1");
    expect(screen.getByRole("listitem", { name: "Müzik Kulübü" })).toBeTruthy();
  });

  it("shows an empty state", async () => {
    setup({ clubs: () => page([]) });
    expect(await screen.findByText("Henüz kulüp yok.")).toBeTruthy();
  });

  it("loads the next page with the cursor", async () => {
    setup({
      clubs: (o) =>
        o.params?.query?.cursor === "c2" ? page([club(2, "Müzik Kulübü")]) : page([club(1, "Satranç Kulübü")], "c2"),
    });
    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    expect(await screen.findByRole("listitem", { name: "Müzik Kulübü" })).toBeTruthy();
    expect(screen.getByRole("listitem", { name: "Satranç Kulübü" })).toBeTruthy();
  });
});

describe("create club", () => {
  it("creates a club with the trimmed name and refreshes the list", async () => {
    setup();
    await screen.findByRole("listitem", { name: "Satranç Kulübü" });
    fireEvent.change(NAME(), { target: { value: "  Dağcılık Kulübü " } });
    fireEvent.click(CREATE_BUTTON());
    expect(await screen.findByText("“Dağcılık Kulübü” kulübü oluşturuldu.")).toBeTruthy();
    expect(calls(api.POST, CREATE)[0]?.body).toEqual({ name: "Dağcılık Kulübü" });
    await waitFor(() => expect(calls(api.GET, CLUBS).length).toBeGreaterThan(1));
    expect((NAME() as HTMLInputElement).value).toBe("");
  });

  it("does not send an empty or blank name", async () => {
    setup();
    await screen.findByRole("listitem", { name: "Satranç Kulübü" });
    expect(CREATE_BUTTON().hasAttribute("disabled")).toBe(true);
    fireEvent.change(NAME(), { target: { value: "   " } });
    expect(CREATE_BUTTON().hasAttribute("disabled")).toBe(true);
    fireEvent.submit(NAME().closest("form")!);
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("limits the name to 120 characters", async () => {
    setup();
    expect((await screen.findByRole("textbox", { name: "Kulüp adı" })).getAttribute("maxlength")).toBe("120");
  });

  it("shows the Turkish message for a taken name (409)", async () => {
    setup({ post: () => fail(409, "CLUB_NAME_TAKEN", "Bu adla bir kulüp zaten var.") });
    fireEvent.change(await screen.findByRole("textbox", { name: "Kulüp adı" }), {
      target: { value: "Satranç Kulübü" },
    });
    fireEvent.click(CREATE_BUTTON());
    expect(await screen.findByText("Bu adla bir kulüp zaten var.")).toBeTruthy();
  });

  it("shows the server message for an unknown validation error (422)", async () => {
    setup({ post: () => fail(422, "VALIDATION_ERROR", "Gönderilen veriler geçersiz.") });
    fireEvent.change(await screen.findByRole("textbox", { name: "Kulüp adı" }), { target: { value: "X" } });
    fireEvent.click(CREATE_BUTTON());
    expect(await screen.findByText("Gönderilen veriler geçersiz.")).toBeTruthy();
  });
});
