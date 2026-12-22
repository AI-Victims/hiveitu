/* @vitest-environment jsdom */
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  DEMO,
  ME,
  ROLES,
  STATUS,
  USERS,
  type Options,
  adminUser,
  calls,
  fail,
  me,
  ok,
  page,
  renderUsers,
  routeApi,
  signIn,
  signOut,
  takeUnexpected,
} from "../testUtils";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), PUT: vi.fn() },
}));

afterEach(() => {
  vi.useRealTimers();
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const FORBIDDEN_TEXT = "Bu sayfa yalnızca yöneticiler içindir.";

function setup({
  current = ok(me()),
  users = () => page([adminUser()]) as unknown,
  put = {},
}: {
  /** Sabit yanıt ya da her `users/me` çağrısında yeniden hesaplanan yanıt. */
  current?: unknown;
  users?: (options: Options) => unknown;
  put?: Record<string, (options: Options) => unknown>;
} = {}) {
  const meHandler = typeof current === "function" ? (current as () => unknown) : () => current;
  routeApi(api.GET, { [ME]: meHandler, [USERS]: users });
  routeApi(api.PUT, put);
  return renderUsers();
}

const row = (name: string) => screen.findByRole("listitem", { name });

const NETWORK_TEXT = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";
const SEARCH = () => screen.getByRole("searchbox", { name: "E-posta veya ad ara" });
const typeSearch = (value: string) => fireEvent.change(SEARCH(), { target: { value } });
const queries = () => calls(api.GET, USERS).map((c) => c.params?.query?.q);

/** Önce yönetici, sonraki her `users/me` çağrısında yetkisini kaybetmiş kişi. */
function losesAdminAfterFirstMe() {
  let n = 0;
  return () => (n++ === 0 ? ok(me()) : ok(me(["student"])));
}

async function openRoles(name = "Ayşe Yılmaz") {
  fireEvent.click(within(await row(name)).getByRole("button", { name: "Rolleri düzenle" }));
  return screen.findByRole("dialog", { name: "Rolleri düzenle" });
}

describe("access", () => {
  it("asks for sign-in without a session and sends no request", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("shows the admin-only message to a non-admin and does not list users", async () => {
    setup({ current: ok(me(["student", "community_moderator"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, USERS)).toHaveLength(0);
  });

  it("shows the admin-only message when the server answers 403", async () => {
    setup({ users: () => fail(403, "FORBIDDEN") });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
  });
});

describe("user list", () => {
  it("shows name, e-mail, Turkish role labels, status and markers", async () => {
    setup({
      users: () =>
        page([
          adminUser({ roles: ["student", "community_moderator", "club_representative"] }),
          adminUser({
            id: 3,
            full_name: "Mehmet Kaya",
            email: "mehmet@itu.edu.tr",
            email_verified: false,
            status: "suspended",
            is_demo: true,
          }),
        ]),
    });
    const ayse = await row("Ayşe Yılmaz");
    expect(within(ayse).getByText("ayse@itu.edu.tr")).toBeTruthy();
    expect(within(ayse).getByText("Öğrenci")).toBeTruthy();
    expect(within(ayse).getByText("Topluluk moderatörü")).toBeTruthy();
    expect(within(ayse).getByText("Kulüp temsilcisi")).toBeTruthy();
    expect(within(ayse).getByText("Etkin")).toBeTruthy();

    const mehmet = await row("Mehmet Kaya");
    expect(within(mehmet).getByText("Askıda")).toBeTruthy();
    expect(within(mehmet).getByText("E-posta doğrulanmamış")).toBeTruthy();
    expect(within(mehmet).getByRole("button", { name: "Rolleri düzenle" })).toHaveProperty(
      "disabled",
      true,
    );
  });

  it("searches with q", async () => {
    setup({
      users: ({ params }) =>
        params?.query?.q === "mehmet"
          ? page([adminUser({ id: 3, full_name: "Mehmet Kaya" })])
          : page([adminUser()]),
    });
    await row("Ayşe Yılmaz");
    fireEvent.change(screen.getByRole("searchbox", { name: "E-posta veya ad ara" }), {
      target: { value: "mehmet" },
    });
    expect(await row("Mehmet Kaya")).toBeTruthy();
    expect(screen.queryByRole("listitem", { name: "Ayşe Yılmaz" })).toBeNull();
  });

  it("waits for typing to pause before searching", async () => {
    setup();
    await row("Ayşe Yılmaz");
    vi.useFakeTimers();
    typeSearch("m");
    act(() => vi.advanceTimersByTime(100));
    typeSearch("me");
    act(() => vi.advanceTimersByTime(100));
    typeSearch("meh");
    act(() => vi.advanceTimersByTime(299));
    expect(queries()).toEqual([undefined]);
    act(() => vi.advanceTimersByTime(1));
    vi.useRealTimers();
    await waitFor(() => expect(queries()).toEqual([undefined, "meh"]));
  });

  it("keeps the previous results on screen while a new search loads", async () => {
    let resolve: (value: unknown) => void = () => {};
    setup({
      users: ({ params }) =>
        params?.query?.q === "mehmet"
          ? new Promise((r) => (resolve = r))
          : page([adminUser()]),
    });
    await row("Ayşe Yılmaz");
    typeSearch("mehmet");
    await waitFor(() => expect(queries()).toContain("mehmet"));
    expect(screen.getByRole("listitem", { name: "Ayşe Yılmaz" })).toBeTruthy();
    expect(screen.queryByRole("progressbar", { name: "Yükleniyor" })).toBeNull();

    resolve(page([adminUser({ id: 3, full_name: "Mehmet Kaya" })]));
    expect(await row("Mehmet Kaya")).toBeTruthy();
    expect(screen.queryByRole("listitem", { name: "Ayşe Yılmaz" })).toBeNull();
  });

  it("shows a network error when the list cannot be reached", async () => {
    setup({
      users: () => {
        throw new TypeError("Failed to fetch");
      },
    });
    expect(await screen.findByText(NETWORK_TEXT)).toBeTruthy();
  });

  it("loads the next page with next_cursor", async () => {
    setup({
      users: ({ params }) =>
        params?.query?.cursor === "c1"
          ? page([adminUser({ id: 3, full_name: "Mehmet Kaya" })])
          : page([adminUser()], "c1"),
    });
    await row("Ayşe Yılmaz");
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
    expect(await row("Mehmet Kaya")).toBeTruthy();
    expect(screen.getByRole("listitem", { name: "Ayşe Yılmaz" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("marks the signed-in admin and offers no suspend button or admin removal there", async () => {
    setup({ users: () => page([adminUser({ id: 1, full_name: "Yönetici Kişi", roles: ["student", "admin"] })]) });
    const self = await row("Yönetici Kişi");
    expect(within(self).getByText("Siz")).toBeTruthy();
    expect(within(self).queryByRole("button", { name: "Askıya al" })).toBeNull();
    const dialog = await openRoles("Yönetici Kişi");
    expect(within(dialog).getByRole("checkbox", { name: "Yönetici" })).toHaveProperty("disabled", true);
  });
});

describe("roles", () => {
  it("saves the chosen roles and keeps club_representative as it was", async () => {
    const updated = adminUser({ roles: ["student", "community_moderator", "club_representative"] });
    setup({
      users: () => page([adminUser({ roles: ["student", "club_representative"] })]),
      put: { [ROLES]: () => ok(updated) },
    });
    const dialog = await openRoles();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));

    await waitFor(() => expect(calls(api.PUT, ROLES)).toHaveLength(1));
    const [request] = calls(api.PUT, ROLES);
    expect(request?.params?.path).toEqual({ user_id: 2 });
    expect([...((request?.body as { roles: string[] }).roles ?? [])].sort()).toEqual(
      ["club_representative", "community_moderator", "student"],
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(within(await row("Ayşe Yılmaz")).getByText("Topluluk moderatörü")).toBeTruthy();
  });

  const REACTIVATION_TEXT = "Kullanıcının önceki topluluk atamaları varsa bunlar yeniden etkin olur.";

  it("warns that earlier community assignments come back when the moderator role is added", async () => {
    setup({ users: () => page([adminUser({ roles: ["student"] })]) });
    const dialog = await openRoles();
    expect(within(dialog).queryByText(REACTIVATION_TEXT)).toBeNull();
    const moderator = within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" });
    fireEvent.click(moderator);
    expect(within(dialog).getByText(REACTIVATION_TEXT)).toBeTruthy();
    fireEvent.click(moderator);
    expect(within(dialog).queryByText(REACTIVATION_TEXT)).toBeNull();
  });

  it("shows no reactivation warning when the user already is a moderator or loses the role", async () => {
    setup({ users: () => page([adminUser({ roles: ["student", "community_moderator"] })]) });
    const dialog = await openRoles();
    expect(within(dialog).queryByText(REACTIVATION_TEXT)).toBeNull();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    expect(within(dialog).queryByText(REACTIVATION_TEXT)).toBeNull();
  });

  it("refetches the signed-in user after saving their own roles", async () => {
    const self = adminUser({ id: 1, full_name: "Yönetici Kişi", roles: ["student", "admin"] });
    setup({
      users: () => page([self]),
      put: { [ROLES]: () => ok({ ...self, roles: ["student", "community_moderator", "admin"] }) },
    });
    const dialog = await openRoles("Yönetici Kişi");
    expect(calls(api.GET, ME)).toHaveLength(1);
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(2));
  });

  it("does not refetch the signed-in user after saving someone else's roles", async () => {
    setup({ put: { [ROLES]: () => ok(adminUser({ roles: ["student", "community_moderator"] })) } });
    const dialog = await openRoles();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls(api.GET, ME)).toHaveLength(1);
  });

  it("shows club_representative read-only with a note", async () => {
    setup({ users: () => page([adminUser({ roles: ["student", "club_representative"] })]) });
    const dialog = await openRoles();
    const club = within(dialog).getByRole("checkbox", { name: "Kulüp temsilcisi" });
    expect(club).toHaveProperty("disabled", true);
    expect(club).toHaveProperty("checked", true);
    expect(within(dialog).getByText("Kulüp temsilciliği kulüp ekranından yönetilir.")).toBeTruthy();
    expect(within(dialog).getByText("Topluluğa atama, topluluk sayfasındaki Üyeler bölümünden yapılır.")).toBeTruthy();
  });

  it("disables save with a hint when no role is left", async () => {
    setup({ users: () => page([adminUser({ roles: ["student"] })]) });
    const dialog = await openRoles();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Öğrenci" }));
    expect(within(dialog).getByText("En az bir rol seçilmeli.")).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "Kaydet" })).toHaveProperty("disabled", true);
    expect(calls(api.PUT, ROLES)).toHaveLength(0);
  });

  it.each([
    ["ADMIN_SELF_DEMOTION", "Kendi yönetici rolünüzü kaldıramazsınız."],
    ["USER_NOT_VERIFIED", "E-postası doğrulanmamış bir hesabın rolleri değiştirilemez."],
    [
      "CLUB_ROLE_MANAGED",
      "Kulüp temsilcisi rolü kulüp üyeliğinden gelir; kulübün temsilcileri üzerinden atayın veya geri alın.",
    ],
  ])("shows %s in Turkish", async (code, text) => {
    setup({ put: { [ROLES]: () => fail(409, code, "server text") } });
    const dialog = await openRoles();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText(text)).toBeTruthy();
  });

  it("shows a generic message for an unknown code", async () => {
    setup({ put: { [ROLES]: () => fail(422, "VALIDATION_ERROR", "server text") } });
    const dialog = await openRoles();
    fireEvent.click(within(dialog).getByRole("checkbox", { name: "Topluluk moderatörü" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText("İşlem tamamlanamadı. Lütfen tekrar deneyin.")).toBeTruthy();
  });
});

describe("status", () => {
  it("suspends after confirmation with the right body", async () => {
    setup({ put: { [STATUS]: () => ok(adminUser({ status: "suspended" })) } });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });
    expect(within(dialog).getByText("Kullanıcının açık oturumları hemen kapanır.")).toBeTruthy();
    expect(calls(api.PUT, STATUS)).toHaveLength(0);

    fireEvent.click(within(dialog).getByRole("button", { name: "Askıya al" }));
    await waitFor(() => expect(calls(api.PUT, STATUS)).toHaveLength(1));
    expect(calls(api.PUT, STATUS)[0]).toMatchObject({
      params: { path: { user_id: 2 } },
      body: { status: "suspended" },
    });
    expect(await within(await row("Ayşe Yılmaz")).findByText("Askıda")).toBeTruthy();
  });

  it("sends nothing when the confirmation is cancelled", async () => {
    setup({ put: { [STATUS]: () => ok(adminUser({ status: "suspended" })) } });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls(api.PUT, STATUS)).toHaveLength(0);
  });

  it("activates a suspended account after confirmation", async () => {
    setup({
      users: () => page([adminUser({ status: "suspended" })]),
      put: { [STATUS]: () => ok(adminUser()) },
    });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Etkinleştir" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı etkinleştir" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Etkinleştir" }));
    await waitFor(() => expect(calls(api.PUT, STATUS)).toHaveLength(1));
    expect(calls(api.PUT, STATUS)[0]?.body).toEqual({ status: "active" });
  });

  it("keeps the action chosen when the dialog opened even if the row changes meanwhile", async () => {
    let n = 0;
    const { queryClient } = setup({
      users: () => page([adminUser({ status: n++ === 0 ? "active" : "suspended" })]),
      put: { [STATUS]: () => ok(adminUser({ status: "suspended" })) },
    });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });

    await act(() => queryClient.invalidateQueries({ queryKey: ["admin", "users", "list"] }));
    await waitFor(() => expect(calls(api.GET, USERS)).toHaveLength(2));
    // Modal açıkken liste aria-hidden olur.
    const item = screen.getByRole("listitem", { name: "Ayşe Yılmaz", hidden: true });
    expect(await within(item).findByText("Askıda")).toBeTruthy();

    expect(screen.getByRole("dialog", { name: "Hesabı askıya al" })).toBe(dialog);
    expect(within(dialog).queryByRole("button", { name: "Etkinleştir" })).toBeNull();
    fireEvent.click(within(dialog).getByRole("button", { name: "Askıya al" }));
    await waitFor(() => expect(calls(api.PUT, STATUS)).toHaveLength(1));
    expect(calls(api.PUT, STATUS)[0]?.body).toEqual({ status: "suspended" });
  });

  it("rechecks the signed-in user when an action answers 403", async () => {
    setup({ current: losesAdminAfterFirstMe(), put: { [STATUS]: () => fail(403, "FORBIDDEN") } });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Askıya al" }));

    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(2));
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(screen.queryByRole("listitem", { name: "Ayşe Yılmaz" })).toBeNull();
  });

  it("does not recheck the signed-in user on other errors", async () => {
    setup({ put: { [STATUS]: () => fail(409, "ADMIN_SELF_SUSPENSION") } });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Askıya al" }));
    await within(dialog).findByText("Kendi hesabınızı askıya alamazsınız.");
    expect(calls(api.GET, ME)).toHaveLength(1);
  });

  it("shows ADMIN_SELF_SUSPENSION in Turkish", async () => {
    setup({ put: { [STATUS]: () => fail(409, "ADMIN_SELF_SUSPENSION", "server text") } });
    fireEvent.click(within(await row("Ayşe Yılmaz")).getByRole("button", { name: "Askıya al" }));
    const dialog = await screen.findByRole("dialog", { name: "Hesabı askıya al" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Askıya al" }));
    expect(await within(dialog).findByText("Kendi hesabınızı askıya alamazsınız.")).toBeTruthy();
  });
});

describe("demo account", () => {
  it("toggles the demo flag", async () => {
    setup({ put: { [DEMO]: () => ok(adminUser({ is_demo: true })) } });
    const toggle = within(await row("Ayşe Yılmaz")).getByRole("switch", { name: "Demo hesabı" });
    expect(toggle).toHaveProperty("checked", false);
    fireEvent.click(toggle);
    await waitFor(() => expect(calls(api.PUT, DEMO)).toHaveLength(1));
    expect(calls(api.PUT, DEMO)[0]).toMatchObject({
      params: { path: { user_id: 2 } },
      body: { is_demo: true },
    });
    await waitFor(() =>
      expect(
        within(screen.getByRole("listitem", { name: "Ayşe Yılmaz" })).getByRole("switch", {
          name: "Demo hesabı",
        }),
      ).toHaveProperty("checked", true),
    );
  });

  it("shows the error under the row when the demo flag cannot be saved", async () => {
    setup({ put: { [DEMO]: () => fail(404, "USER_NOT_FOUND") } });
    const item = await row("Ayşe Yılmaz");
    fireEvent.click(within(item).getByRole("switch", { name: "Demo hesabı" }));
    expect(await within(item).findByText("Kullanıcı bulunamadı.")).toBeTruthy();
    expect(within(item).getByRole("switch", { name: "Demo hesabı" })).toHaveProperty("checked", false);
  });
});
