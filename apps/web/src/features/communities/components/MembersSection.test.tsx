/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { CommunityPage } from "../pages/CommunityPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const COMMUNITY = "/api/v1/communities/{community_id}";
const MEMBERS = "/api/v1/communities/{community_id}/members";
const MODERATORS = "/api/v1/communities/{community_id}/moderators";
const MODERATOR = "/api/v1/communities/{community_id}/moderators/{user_id}";
const ME = "/api/v1/users/me";

type Member = { id: number; full_name: string; is_moderator: boolean };
type Query = { q?: string; cursor?: string; limit?: number };

const ok = (data: unknown) => ({ data, response: { status: 200, ok: true } as Response });
const noContent = () => ({ response: { status: 204, ok: true } as Response });
const fail = (status: number, code: string, message = "Sunucu mesajı") => ({
  error: { error: { code, message, details: {} } },
  response: { status, ok: false } as Response,
});
const page = (items: Member[], next_cursor: string | null = null) => ok({ items, next_cursor });
const user = (...roles: string[]) =>
  ok({ id: 1, email: "x@itu.edu.tr", full_name: "Deniz", roles, email_verified: true });

const AYSE: Member = { id: 11, full_name: "Ayşe Yılmaz", is_moderator: false };
const ZEYNEP: Member = { id: 12, full_name: "Zeynep Kaya", is_moderator: true };

interface Setup {
  community?: { is_member?: boolean; can_moderate?: boolean };
  me?: () => unknown;
  members?: (query: Query) => unknown;
  moderators?: (query: Query) => unknown;
}

function setup({
  community,
  me = () => user("admin"),
  members = () => page([AYSE, ZEYNEP]),
  moderators = () => page([]),
}: Setup = {}) {
  vi.mocked(api.GET).mockImplementation((async (path: string, options: never) => {
    if (path === COMMUNITY) {
      return ok({
        id: 7,
        course_id: null,
        code: "BLG 101E",
        name: "Giriş",
        member_count: 2,
        is_member: false,
        can_moderate: true,
        ...community,
      });
    }
    if (path === MEMBERS) return members((options as { params: { query: Query } }).params.query);
    if (path === MODERATORS) {
      return moderators((options as { params: { query: Query } }).params.query);
    }
    if (path === ME) return me();
    return ok({ items: [], next_cursor: null });
  }) as never);
  const client = new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/communities/7"]}>
        <Routes>
          <Route path="/communities/:communityId" element={<CommunityPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const calls = (method: unknown, path: string) =>
  (method as ReturnType<typeof vi.fn>).mock.calls.filter(([called]) => called === path);

async function openMembers() {
  fireEvent.click(await screen.findByRole("button", { name: "Üyeleri göster" }));
  await screen.findByText("Ayşe Yılmaz");
}

async function openDialog(name: string) {
  fireEvent.click(await screen.findByRole("button", { name }));
  return screen.findByRole("dialog");
}

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  cleanup();
});

describe("Üyeler bölümü: görünürlük", () => {
  it("is hidden from people who are neither members nor moderators", async () => {
    setup({ community: { is_member: false, can_moderate: false } });
    expect(await screen.findByText("Duyurular")).toBeTruthy();
    expect(screen.queryByText("Üyeler")).toBeNull();
    expect(calls(api.GET, MEMBERS)).toHaveLength(0);
  });

  it("starts closed and loads the members only when opened", async () => {
    setup({ community: { is_member: true, can_moderate: false } });
    const toggle = await screen.findByRole("button", { name: "Üyeleri göster" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(calls(api.GET, MEMBERS)).toHaveLength(0);

    fireEvent.click(toggle);

    const row = (await screen.findByText("Zeynep Kaya")).closest("li") as HTMLElement;
    expect(within(row).getByText("Moderatör")).toBeTruthy();
    const other = screen.getByText("Ayşe Yılmaz").closest("li") as HTMLElement;
    expect(within(other).queryByText("Moderatör")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Üyeleri gizle" }));
    expect(screen.queryByText("Ayşe Yılmaz")).toBeNull();
  });

  it("does not ask who a regular member is and shows no buttons", async () => {
    setup({ community: { is_member: true, can_moderate: false } });
    await openMembers();
    expect(calls(api.GET, ME)).toHaveLength(0);
    expect(screen.queryByRole("button", { name: /Moderatör yap/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Moderatörlükten çıkar/ })).toBeNull();
  });

  it("shows the buttons to an admin who is not a member", async () => {
    setup();
    await openMembers();
    expect(await screen.findByRole("button", { name: "Moderatör yap: Ayşe Yılmaz" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Moderatörlükten çıkar: Zeynep Kaya" })).toBeTruthy();
    // #424: üye olmayan yetkili tartışma listesini de görür; ders alanları kapalı kalır.
    expect(screen.getByText("Tartışma Başlıkları")).toBeTruthy();
    expect(screen.queryByText("Topluluk Alanları")).toBeNull();
  });

  it("shows no buttons to a community moderator", async () => {
    setup({ me: () => user("student", "community_moderator") });
    await openMembers();
    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(1));
    expect(screen.queryByRole("button", { name: /Moderatör yap/ })).toBeNull();
  });

  it("shows no buttons when the role check fails", async () => {
    setup({ me: () => fail(500, "INTERNAL_ERROR") });
    await openMembers();
    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(2)); // bir kez yeniden denenir
    expect(screen.queryByRole("button", { name: /Moderatör yap/ })).toBeNull();
  });
});

describe("Üyeler bölümü: arama ve sayfalama", () => {
  it("searches after typing stops, with collapsed whitespace", async () => {
    setup({ members: ({ q }) => page(q ? [ZEYNEP] : [AYSE, ZEYNEP]) });
    await openMembers();
    const box = screen.getByLabelText("Ada göre ara");
    fireEvent.change(box, { target: { value: "zey" } });
    fireEvent.change(box, { target: { value: "  zeynep   k " } });
    await waitFor(() => expect(screen.queryByText("Ayşe Yılmaz")).toBeNull());
    const queries = calls(api.GET, MEMBERS).map(([, options]) => options.params.query.q);
    expect(queries).toEqual([undefined, "zeynep k"]);
  });

  it("tells when nobody matches", async () => {
    setup({ members: ({ q }) => page(q ? [] : [AYSE]) });
    await openMembers();
    fireEvent.change(screen.getByLabelText("Ada göre ara"), { target: { value: "yok" } });
    expect(await screen.findByText("Bu adla bir üye bulunamadı.")).toBeTruthy();
  });

  it("loads the next page with the cursor", async () => {
    setup({ members: ({ cursor }) => (cursor === "c1" ? page([ZEYNEP]) : page([AYSE], "c1")) });
    await openMembers();
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
    expect(await screen.findByText("Zeynep Kaya")).toBeTruthy();
    expect(screen.getByText("Ayşe Yılmaz")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("shows a Turkish message when the list is refused", async () => {
    setup({ members: () => fail(403, "COMMUNITY_MEMBERS_ONLY") });
    fireEvent.click(await screen.findByRole("button", { name: "Üyeleri göster" }));
    expect(await screen.findByText("Bu içeriği görmek için topluluğa katılın.")).toBeTruthy();
  });
});

describe("Üyeler bölümü: moderatör atama ve kaldırma", () => {
  it("assigns after confirmation and refreshes the list", async () => {
    let assigned = false;
    setup({ members: () => page([{ ...AYSE, is_moderator: assigned }]) });
    vi.mocked(api.PUT).mockImplementation((async () => {
      assigned = true;
      return noContent();
    }) as never);
    await openMembers();
    const dialog = await openDialog("Moderatör yap: Ayşe Yılmaz");
    expect(within(dialog).getByText("Ayşe Yılmaz bu topluluğun moderatörü olsun mu?")).toBeTruthy();
    expect(
      within(dialog).getByText(
        "Moderatör rolü yoksa birlikte verilir. Başka topluluklarda eski ataması varsa o da yeniden etkin olur.",
      ),
    ).toBeTruthy();
    expect(api.PUT).not.toHaveBeenCalled();

    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatör yap" }));

    expect(await screen.findByText("Ayşe Yılmaz artık bu topluluğun moderatörü.")).toBeTruthy();
    expect(await screen.findByRole("button", { name: "Moderatörlükten çıkar: Ayşe Yılmaz" })).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.PUT).toHaveBeenCalledWith(MODERATOR, {
      params: { path: { community_id: 7, user_id: 11 } },
    });
  });

  it("removes after confirmation and refreshes the list", async () => {
    let assigned = true;
    setup({ members: () => page([AYSE, { ...ZEYNEP, is_moderator: assigned }]) });
    vi.mocked(api.DELETE).mockImplementation((async () => {
      assigned = false;
      return noContent();
    }) as never);
    await openMembers();
    const dialog = await openDialog("Moderatörlükten çıkar: Zeynep Kaya");
    expect(
      within(dialog).getByText("Zeynep Kaya bu topluluğun moderatörlüğünden çıkarılsın mı?"),
    ).toBeTruthy();
    expect(
      within(dialog).getByText(
        "Topluluk moderatörü rolü kalır; rolü Kullanıcılar sayfasından kaldırabilirsiniz.",
      ),
    ).toBeTruthy();

    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatörlükten çıkar" }));

    expect(await screen.findByRole("button", { name: "Moderatör yap: Zeynep Kaya" })).toBeTruthy();
    expect(api.DELETE).toHaveBeenCalledWith(MODERATOR, {
      params: { path: { community_id: 7, user_id: 12 } },
    });
  });

  it("changes nothing when cancelled", async () => {
    setup();
    await openMembers();
    const dialog = await openDialog("Moderatör yap: Ayşe Yılmaz");
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("keeps the 403 message open and hides the buttons once the admin role is gone", async () => {
    let admin = true;
    setup({ me: () => (admin ? user("admin") : user("student")) });
    vi.mocked(api.PUT).mockImplementation((async () => {
      admin = false;
      return fail(403, "FORBIDDEN");
    }) as never);
    await openMembers();
    const dialog = await openDialog("Moderatör yap: Ayşe Yılmaz");
    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatör yap" }));
    expect(await within(dialog).findByText("Bu işlem için yetkiniz yok.")).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(2));
    fireEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByRole("button", { name: /Moderatör yap/ })).toBeNull();
  });

  it.each([
    [404, "USER_NOT_FOUND", "Kullanıcı bulunamadı.", 2],
    [409, "USER_NOT_VERIFIED", "E-postası doğrulanmamış bir hesap moderatör yapılamaz.", 1],
  ])("shows the %i %s message in the dialog", async (status, code, message, listCalls) => {
    setup();
    vi.mocked(api.PUT).mockImplementation((async () => fail(status, code)) as never);
    await openMembers();
    const dialog = await openDialog("Moderatör yap: Ayşe Yılmaz");
    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatör yap" }));
    expect(await within(dialog).findByText(message)).toBeTruthy();
    // 404: kişi artık yok, liste de eskidi.
    await waitFor(() => expect(calls(api.GET, MEMBERS)).toHaveLength(listCalls));
  });
});

describe("Üyeler bölümü: moderatörler", () => {
  const ASISTAN: Member = { id: 13, full_name: "Can Asistan", is_moderator: true };
  const moderatorList = () => screen.findByRole("list", { name: "Moderatörler" });

  it("lists the moderators above the search box, also when they are not members", async () => {
    setup({ moderators: () => page([ASISTAN, ZEYNEP]) });
    await openMembers();
    const list = await moderatorList();
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    const box = screen.getByLabelText("Ada göre ara");
    expect(list.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // Üye olan moderatör üye listesinde de etiketiyle kalır; üye olmayan orada yoktur.
    const members = screen.getByRole("list", { name: "Üye listesi" });
    const row = within(members).getByText("Zeynep Kaya").closest("li") as HTMLElement;
    expect(within(row).getByText("Moderatör")).toBeTruthy();
    expect(within(members).queryByText("Can Asistan")).toBeNull();
  });

  it("is hidden when there are no moderators", async () => {
    setup();
    await openMembers();
    await waitFor(() => expect(calls(api.GET, MODERATORS)).toHaveLength(1));
    expect(screen.queryByText("Moderatörler")).toBeNull();
  });

  it("is hidden while the search box has text", async () => {
    setup({ moderators: () => page([ASISTAN]) });
    await openMembers();
    await moderatorList();
    const box = screen.getByLabelText("Ada göre ara");
    fireEvent.change(box, { target: { value: "a" } });
    expect(screen.queryByText("Moderatörler")).toBeNull();
    fireEvent.change(box, { target: { value: "" } });
    expect(await moderatorList()).toBeTruthy();
  });

  it("loads more moderators with the cursor", async () => {
    setup({ moderators: ({ cursor }) => (cursor === "m1" ? page([ZEYNEP]) : page([ASISTAN], "m1")) });
    await openMembers();
    const list = await moderatorList();
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle: Moderatörler" }));
    expect(await within(list).findByText("Zeynep Kaya")).toBeTruthy();
    expect(within(list).getByText("Can Asistan")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Daha fazla yükle/ })).toBeNull();
  });

  it("lets an admin remove a moderator who is not a member and refreshes both lists", async () => {
    let moderators = [ASISTAN];
    setup({ moderators: () => page(moderators) });
    vi.mocked(api.DELETE).mockImplementation((async () => {
      moderators = [];
      return noContent();
    }) as never);
    await openMembers();
    const dialog = await openDialog("Moderatörlükten çıkar: Can Asistan");
    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatörlükten çıkar" }));

    expect(await screen.findByText("Can Asistan artık bu topluluğun moderatörü değil.")).toBeTruthy();
    await waitFor(() => expect(screen.queryByText("Moderatörler")).toBeNull());
    expect(calls(api.GET, MODERATORS)).toHaveLength(2);
    expect(calls(api.GET, MEMBERS)).toHaveLength(2);
    expect(api.DELETE).toHaveBeenCalledWith(MODERATOR, {
      params: { path: { community_id: 7, user_id: 13 } },
    });
  });

  it("shows a newly assigned member among the moderators", async () => {
    let assigned = false;
    setup({
      members: () => page([{ ...AYSE, is_moderator: assigned }]),
      moderators: () => page(assigned ? [{ ...AYSE, is_moderator: true }] : []),
    });
    vi.mocked(api.PUT).mockImplementation((async () => {
      assigned = true;
      return noContent();
    }) as never);
    await openMembers();
    const dialog = await openDialog("Moderatör yap: Ayşe Yılmaz");
    fireEvent.click(within(dialog).getByRole("button", { name: "Moderatör yap" }));
    expect(within(await moderatorList()).getByText("Ayşe Yılmaz")).toBeTruthy();
  });

  it.each([
    ["a community moderator", { is_member: false, can_moderate: true }, ["student", "community_moderator"]],
    ["a student member", { is_member: true, can_moderate: false }, ["student"]],
  ])("shows no buttons to %s", async (_who, community, roles) => {
    setup({ community, me: () => user(...roles), moderators: () => page([ASISTAN]) });
    await openMembers();
    await moderatorList();
    await waitFor(() => expect(calls(api.GET, ME)).toHaveLength(community.can_moderate ? 1 : 0));
    expect(screen.queryByRole("button", { name: /Moderatör yap|Moderatörlükten çıkar/ })).toBeNull();
  });

  it("keeps the member list working when the moderators cannot be loaded", async () => {
    let broken = true;
    setup({
      moderators: () => (broken ? fail(403, "FORBIDDEN") : page([ASISTAN])),
    });
    await openMembers();
    expect(await screen.findByText("Bu işlem için yetkiniz yok.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Moderatör yap: Ayşe Yılmaz" })).toBeTruthy();
    broken = false;
    fireEvent.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(within(await moderatorList()).getByText("Can Asistan")).toBeTruthy();
    expect(screen.queryByText("Bu işlem için yetkiniz yok.")).toBeNull();
  });
});
