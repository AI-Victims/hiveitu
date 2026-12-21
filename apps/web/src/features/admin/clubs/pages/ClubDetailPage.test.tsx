/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  ME,
  USERS,
  type Options,
  adminUser,
  calls,
  fail,
  me,
  noContent,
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

const REPS = "/api/v1/admin/clubs/{club_id}/representatives";
const REP = "/api/v1/admin/clubs/{club_id}/representatives/{user_id}";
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

const ayse = adminUser({ roles: ["student", "club_representative"] });
const mehmet = adminUser({ id: 3, full_name: "Mehmet Kaya", email: "mehmet@itu.edu.tr" });

function setup({
  current = ok(me()),
  reps = () => page([ayse]) as unknown,
  users = () => page([mehmet]) as unknown,
  put = () => noContent() as unknown,
  del = () => noContent() as unknown,
  path = "/admin/clubs/5",
}: {
  current?: unknown;
  reps?: (options: Options) => unknown;
  users?: (options: Options) => unknown;
  put?: (options: Options) => unknown;
  del?: (options: Options) => unknown;
  path?: string;
} = {}) {
  routeApi(api.GET, { [ME]: () => current, [REPS]: reps, [USERS]: users });
  routeApi(api.PUT, { [REP]: put });
  routeApi(api.DELETE, { [REP]: del });
  return renderRoutes(routes, path);
}

const SEARCH = () => screen.getByRole("searchbox", { name: "Temsilci eklemek için e-posta veya ad ara" });
const results = () => screen.findByRole("list", { name: "Arama sonuçları" });
const representatives = () => screen.findByRole("list", { name: "Temsilciler" });

describe("access", () => {
  it("shows the admin-only message to a non-admin and sends no admin request", async () => {
    setup({ current: ok(me(["student"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, REPS)).toHaveLength(0);
  });

  it("asks for sign-in without a session", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});

describe("representatives", () => {
  it("lists the club's representatives", async () => {
    setup();
    const list = await representatives();
    const row = within(list).getByRole("listitem", { name: "Ayşe Yılmaz" });
    expect(within(row).getByText("ayse@itu.edu.tr")).toBeTruthy();
    expect(calls(api.GET, REPS)[0]?.params?.path).toEqual({ club_id: 5 });
    expect(screen.getByRole("heading", { level: 1, name: "Kulüp #5" })).toBeTruthy();
  });

  it("shows an empty state", async () => {
    setup({ reps: () => page([]) });
    expect(await screen.findByText("Bu kulübün henüz temsilcisi yok.")).toBeTruthy();
  });

  it("shows 'club not found' with a way back for 404", async () => {
    setup({ reps: () => fail(404, "CLUB_NOT_FOUND", "Kulüp bulunamadı.") });
    expect(await screen.findByText("Kulüp bulunamadı.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Kulüplere dön" }).getAttribute("href")).toBe("/admin/clubs");
    expect(screen.queryByRole("searchbox")).toBeNull();
  });

  it("treats a non-numeric club id as not found without a request", async () => {
    setup({ path: "/admin/clubs/abc" });
    expect(await screen.findByText("Kulüp bulunamadı.")).toBeTruthy();
    expect(calls(api.GET, REPS)).toHaveLength(0);
  });
});

describe("assign", () => {
  it("searches users and assigns the chosen one, then refreshes the list", async () => {
    setup();
    await representatives();
    fireEvent.change(SEARCH(), { target: { value: "mehmet" } });
    const list = await results();
    fireEvent.click(within(within(list).getByRole("listitem", { name: "Mehmet Kaya" })).getByRole("button", {
      name: "Temsilci yap",
    }));
    expect(await screen.findByText("Mehmet Kaya temsilci olarak atandı.")).toBeTruthy();
    expect(calls(api.PUT, REP)[0]?.params?.path).toEqual({ club_id: 5, user_id: 3 });
    expect(calls(api.GET, USERS).at(-1)?.params?.query?.q).toBe("mehmet");
    await waitFor(() => expect(calls(api.GET, REPS).length).toBeGreaterThan(1));
  });

  it("does not search for an empty query", async () => {
    setup();
    await representatives();
    fireEvent.change(SEARCH(), { target: { value: "   " } });
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(calls(api.GET, USERS)).toHaveLength(0);
  });

  it("marks existing representatives and does not offer to assign them again", async () => {
    setup({ users: () => page([ayse]) });
    await representatives();
    fireEvent.change(SEARCH(), { target: { value: "ayse" } });
    const row = within(await results()).getByRole("listitem", { name: "Ayşe Yılmaz" });
    expect(within(row).getByText("Zaten temsilci")).toBeTruthy();
    expect(within(row).queryByRole("button", { name: "Temsilci yap" })).toBeNull();
  });

  it("disables assigning an unverified account", async () => {
    setup({ users: () => page([{ ...mehmet, email_verified: false }]) });
    await representatives();
    fireEvent.change(SEARCH(), { target: { value: "mehmet" } });
    const row = within(await results()).getByRole("listitem", { name: "Mehmet Kaya" });
    expect(within(row).getByRole("button", { name: "Temsilci yap" }).hasAttribute("disabled")).toBe(true);
    expect(within(row).getByText("E-posta doğrulanmamış")).toBeTruthy();
  });

  it("shows the Turkish message when the server refuses an unverified account (409)", async () => {
    setup({ put: () => fail(409, "USER_NOT_VERIFIED", "server text") });
    await representatives();
    fireEvent.change(SEARCH(), { target: { value: "mehmet" } });
    fireEvent.click(within(await results()).getByRole("button", { name: "Temsilci yap" }));
    expect(await screen.findByText("E-postası doğrulanmamış bir hesap kulüp temsilcisi yapılamaz.")).toBeTruthy();
  });
});

describe("revoke", () => {
  async function openRevoke() {
    const row = within(await representatives()).getByRole("listitem", { name: "Ayşe Yılmaz" });
    fireEvent.click(within(row).getByRole("button", { name: "Temsilciliği geri al" }));
    return screen.findByRole("dialog", { name: "Temsilciliği geri al" });
  }

  it("does nothing when cancelled", async () => {
    setup();
    const dialog = await openRevoke();
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.DELETE).not.toHaveBeenCalled();
  });

  it("revokes after confirmation and refreshes the list", async () => {
    setup();
    const dialog = await openRevoke();
    expect(within(dialog).getByText(/kulüp temsilcisi rolü de kalkar/)).toBeTruthy();
    expect(api.DELETE).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Geri al" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls(api.DELETE, REP)[0]?.params?.path).toEqual({ club_id: 5, user_id: 2 });
    await waitFor(() => expect(calls(api.GET, REPS).length).toBeGreaterThan(1));
  });

  it("keeps the dialog open with the message on failure", async () => {
    setup({ del: () => fail(404, "USER_NOT_FOUND", "x") });
    const dialog = await openRevoke();
    fireEvent.click(within(dialog).getByRole("button", { name: "Geri al" }));
    expect(await within(dialog).findByText("Kullanıcı bulunamadı.")).toBeTruthy();
  });
});
