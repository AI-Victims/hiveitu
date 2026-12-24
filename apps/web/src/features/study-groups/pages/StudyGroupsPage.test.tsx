/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  createMockStudyGroupsClient,
  errorResponse,
  makeCommunity,
  makeGroup,
  makeInvitation,
  noContentResponse,
  okResponse,
} from "../testData";
import { StudyGroupsPage } from "./StudyGroupsPage";

function renderStudyGroupsPage(
  client: ReturnType<typeof createMockStudyGroupsClient>["client"],
  initialEntry = "/study-groups",
) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route
            path="/study-groups"
            element={<StudyGroupsPage client={client} />}
          />
          <Route
            path="/study-groups/:groupId"
            element={<div data-testid="detail-route">Detay</div>}
          />
          <Route
            path="/embed/study-groups"
            element={<StudyGroupsPage client={client} />}
          />
          <Route
            path="/embed/study-groups/:groupId"
            element={<div data-testid="embed-detail-route">Embed Detay</div>}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
});

beforeEach(() => {
  vi.clearAllMocks();
});

describe("StudyGroupsPage", () => {
  it("lists invitations, community groups (including removed state), and my groups", async () => {
    const mock = createMockStudyGroupsClient();
    const c1 = makeCommunity({ id: 1, code: "BLG 101E" });
    const publicGroup = makeGroup({
      id: 10,
      name: "Açık Grup",
      visibility: "public",
      my_status: "none",
    });
    const removedGroup = makeGroup({
      id: 11,
      name: "Çıkarıldığım Açık Grup",
      visibility: "public",
      my_status: "removed",
    });
    const invitedGroup = makeGroup({
      id: 12,
      name: "Davetli Grup",
      visibility: "private",
      my_status: "invited",
    });
    const myGroup = makeGroup({
      id: 13,
      name: "Üyesi Olduğum Grup",
      my_status: "member",
    });

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: [c1], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations") {
        return okResponse({
          items: [makeInvitation(invitedGroup)],
          next_cursor: null,
        });
      }
      if (path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [myGroup], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({
          items: [publicGroup, removedGroup],
          next_cursor: null,
        });
      }
      throw new Error(`Unexpected GET ${path}`);
    });

    renderStudyGroupsPage(mock.client);

    const invCard = await screen.findByTestId("invitation-item-12");
    expect(within(invCard).getByText("Davetli Grup")).toBeTruthy();

    const openCard = await screen.findByTestId("group-card-10");
    expect(within(openCard).getByRole("button", { name: "Katıl" })).toBeTruthy();

    const removedCard = await screen.findByTestId("group-card-11");
    expect(
      within(removedCard).getByText(/Gruptan çıkarıldınız/),
    ).toBeTruthy();
    expect(within(removedCard).queryByRole("button", { name: "Katıl" })).toBeNull();

    fireEvent.click(screen.getByRole("tab", { name: "Üyesi Olduğum Gruplar" }));
    expect(await screen.findByText("Üyesi Olduğum Grup")).toBeTruthy();
    const memberCard = screen.getByTestId("group-card-13");
    expect(within(memberCard).getByRole("link", { name: "Gruba git" }).getAttribute("href")).toBe(
      "/study-groups/13",
    );
  });

  it("creates a private group and navigates to its detail route", async () => {
    const mock = createMockStudyGroupsClient();
    const c1 = makeCommunity({ id: 1, code: "BLG 101E" });
    const createdGroup = makeGroup({
      id: 77,
      name: "Özel Vize Grubu",
      visibility: "private",
      my_status: "owner",
    });

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: [c1], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({ items: [], next_cursor: null });
      }
      throw new Error(`Unexpected GET ${path}`);
    });
    mock.POST.mockResolvedValueOnce(okResponse(createdGroup, 201));

    renderStudyGroupsPage(mock.client);

    const openDialogButton = await screen.findByRole("button", {
      name: "Yeni grup oluştur",
    });
    await waitFor(() => {
      expect((openDialogButton as HTMLButtonElement).disabled).toBe(false);
    });
    fireEvent.click(openDialogButton);

    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText(/Grup adı/), {
      target: { value: "Özel Vize Grubu" },
    });
    fireEvent.change(within(dialog).getByLabelText(/Açıklama/), {
      target: { value: "Kütüphane 2. kat" },
    });
    fireEvent.click(within(dialog).getByLabelText(/Özel/));
    fireEvent.click(within(dialog).getByRole("button", { name: "Grubu oluştur" }));

    await waitFor(() => {
      expect(mock.POST).toHaveBeenCalledWith("/api/v1/study-groups", {
        body: {
          community_id: 1,
          name: "Özel Vize Grubu",
          description: "Kütüphane 2. kat",
          visibility: "private",
        },
      });
    });

    expect(await screen.findByTestId("detail-route")).toBeTruthy();
  });

  it("joins a public group and sends join request to a private group", async () => {
    const mock = createMockStudyGroupsClient();
    const c1 = makeCommunity({ id: 1 });
    const openGroup = makeGroup({
      id: 10,
      name: "Açık Grup",
      visibility: "public",
      my_status: "none",
    });
    const privateGroup = makeGroup({
      id: 20,
      name: "Özel Grup",
      visibility: "private",
      my_status: "none",
    });

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: [c1], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({
          items: [openGroup, privateGroup],
          next_cursor: null,
        });
      }
      throw new Error(`Unexpected GET ${path}`);
    });
    mock.PUT.mockResolvedValueOnce(
      okResponse({ ...openGroup, my_status: "member", member_count: 4 }),
    );
    mock.POST.mockResolvedValueOnce(noContentResponse());

    renderStudyGroupsPage(mock.client);

    const openCard = await screen.findByTestId("group-card-10");
    fireEvent.click(within(openCard).getByRole("button", { name: "Katıl" }));
    await waitFor(() => {
      expect(mock.PUT).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/membership",
        { params: { path: { group_id: 10 } } },
      );
    });

    const privateCard = await screen.findByTestId("group-card-20");
    fireEvent.click(
      within(privateCard).getByRole("button", { name: "Katılma isteği gönder" }),
    );
    await waitFor(() => {
      expect(mock.POST).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/join-requests",
        { params: { path: { group_id: 20 } } },
      );
    });
  });

  it("disables invitation buttons while in-flight and handles 404 INVITATION_NOT_FOUND as info (#135)", async () => {
    const mock = createMockStudyGroupsClient();
    const c1 = makeCommunity({ id: 1 });
    const invitedGroup = makeGroup({
      id: 30,
      name: "Eşzamanlı Davet Grubu",
      visibility: "private",
      my_status: "invited",
    });

    let invitationsFetches = 0;
    let resolveAccept!: (value: unknown) => void;

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: [c1], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations") {
        invitationsFetches += 1;
        return okResponse({
          items:
            invitationsFetches === 1 ? [makeInvitation(invitedGroup)] : [],
          next_cursor: null,
        });
      }
      if (path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({ items: [], next_cursor: null });
      }
      throw new Error(`Unexpected GET ${path}`);
    });

    mock.POST.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveAccept = resolve;
        }),
    );

    renderStudyGroupsPage(mock.client);

    const invCard = await screen.findByTestId("invitation-item-30");
    const acceptButton = within(invCard).getByRole("button", {
      name: "Kabul et",
    }) as HTMLButtonElement;
    const declineButton = within(invCard).getByRole("button", {
      name: "Reddet",
    }) as HTMLButtonElement;

    fireEvent.click(acceptButton);

    await waitFor(() => {
      expect(acceptButton.disabled).toBe(true);
      expect(declineButton.disabled).toBe(true);
    });

    // İkinci tıklama devre dışı olduğundan yeni POST gönderilmez.
    fireEvent.click(declineButton);
    expect(mock.POST).toHaveBeenCalledTimes(1);

    resolveAccept(errorResponse(404, "INVITATION_NOT_FOUND", "Davet bulunamadı."));

    const infoText = await screen.findByText("Bu davet zaten yanıtlandı.");
    expect(infoText).toBeTruthy();
    const alertRoot = infoText.closest(".MuiAlert-root");
    expect(alertRoot?.className).toContain("MuiAlert-colorInfo");
    expect(alertRoot?.className).not.toContain("MuiAlert-colorError");

    await waitFor(() => {
      expect(invitationsFetches).toBeGreaterThanOrEqual(2);
    });
  });

  it("preselects the member community matching the courseId deep link", async () => {
    const mock = createMockStudyGroupsClient();
    const communities = [
      makeCommunity({ id: 1, course_id: 101, code: "BLG 101E" }),
      makeCommunity({ id: 2, course_id: 202, code: "MAT 202" }),
    ];
    mock.GET.mockImplementation(async (path: string, init?: { params?: { query?: { community_id?: number } } }) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: communities, next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations" || path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({ items: [], next_cursor: null });
      }
      throw new Error(`Unexpected GET ${path} ${String(init?.params?.query?.community_id)}`);
    });

    renderStudyGroupsPage(mock.client, "/study-groups?courseId=202");

    await waitFor(() => {
      expect(mock.GET).toHaveBeenCalledWith("/api/v1/study-groups", {
        params: { query: { community_id: 2, cursor: undefined, limit: 20 } },
      });
    });
    expect(await screen.findByText(/MAT 202/)).toBeTruthy();
  });

  it.each(["999", "abc", "-1"])("falls back to the first community for invalid/unmatched courseId %s", async (courseId) => {
    const mock = createMockStudyGroupsClient();
    const communities = [makeCommunity({ id: 1, course_id: 101, code: "BLG 101E" })];
    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: communities, next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations" || path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({ items: [], next_cursor: null });
      }
      throw new Error(`Unexpected GET ${path}`);
    });

    renderStudyGroupsPage(mock.client, `/study-groups?courseId=${courseId}`);

    await waitFor(() => {
      expect(mock.GET).toHaveBeenCalledWith("/api/v1/study-groups", {
        params: { query: { community_id: 1, cursor: undefined, limit: 20 } },
      });
    });
  });

  it("preserves /embed/study-groups prefix for links and group creation navigation", async () => {
    const mock = createMockStudyGroupsClient();
    const c1 = makeCommunity({ id: 1 });
    const group = makeGroup({ id: 44, name: "Embed Grubu", my_status: "member" });

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/mine") {
        return okResponse({ items: [c1], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/invitations") {
        return okResponse({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/study-groups/mine") {
        return okResponse({ items: [group], next_cursor: null });
      }
      if (path === "/api/v1/study-groups") {
        return okResponse({ items: [group], next_cursor: null });
      }
      throw new Error(`Unexpected GET ${path}`);
    });
    mock.POST.mockResolvedValueOnce(
      okResponse(makeGroup({ id: 88, name: "Yeni Embed", my_status: "owner" }), 201),
    );

    renderStudyGroupsPage(mock.client, "/embed/study-groups");

    const link = (await screen.findByRole("link", {
      name: "Embed Grubu",
    })) as HTMLAnchorElement;
    expect(link.getAttribute("href")).toBe("/embed/study-groups/44");

    const newGroupButton = screen.getByRole("button", {
      name: "Yeni grup oluştur",
    });
    await waitFor(() => {
      expect((newGroupButton as HTMLButtonElement).disabled).toBe(false);
    });
    fireEvent.click(newGroupButton);

    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText(/Grup adı/), {
      target: { value: "Yeni Embed" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Grubu oluştur" }));

    expect(await screen.findByTestId("embed-detail-route")).toBeTruthy();
  });

  describe("empty states (#464)", () => {
    const emptyPage = { items: [], next_cursor: null };

    it.each([
      ["/study-groups", "/courses"],
      ["/embed/study-groups", "/embed/courses"],
    ])("without a community on %s, points to the courses", async (entry, href) => {
      const mock = createMockStudyGroupsClient();
      mock.GET.mockImplementation(async () => okResponse(emptyPage));
      renderStudyGroupsPage(mock.client, entry);

      expect(
        await screen.findByRole("heading", { name: "Henüz bir topluluğa üye değilsiniz" }),
      ).toBeTruthy();
      expect(screen.getByRole("link", { name: "Derslere göz at" }).getAttribute("href")).toBe(href);
    });

    it("in a community without groups, opens the create dialog; my groups leads back to the community", async () => {
      const mock = createMockStudyGroupsClient();
      mock.GET.mockImplementation(async (path: string) =>
        okResponse(
          path === "/api/v1/communities/mine" ? { ...emptyPage, items: [makeCommunity({ id: 1 })] } : emptyPage,
        ),
      );
      renderStudyGroupsPage(mock.client);

      expect(
        await screen.findByRole("heading", { name: "Bu toplulukta henüz çalışma grubu yok" }),
      ).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "Grup oluştur" }));
      expect(await screen.findByRole("dialog")).toBeTruthy();
      cleanup();

      renderStudyGroupsPage(mock.client);
      fireEvent.click(screen.getByRole("tab", { name: "Üyesi Olduğum Gruplar" }));
      expect(
        await screen.findByRole("heading", { name: "Henüz bir çalışma grubuna üye değilsiniz" }),
      ).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "Topluluk gruplarına bak" }));
      expect(
        await screen.findByRole("heading", { name: "Bu toplulukta henüz çalışma grubu yok" }),
      ).toBeTruthy();
    });

    it("does not offer creating a group in a linked community the user has not joined", async () => {
      const mock = createMockStudyGroupsClient();
      mock.GET.mockImplementation(async (path: string) => {
        if (path === "/api/v1/communities/mine") {
          return okResponse({ ...emptyPage, items: [makeCommunity({ id: 1 })] });
        }
        if (path === "/api/v1/communities/{community_id}") {
          return okResponse({ ...makeCommunity({ id: 2 }), is_member: false });
        }
        return okResponse(emptyPage);
      });
      renderStudyGroupsPage(mock.client, "/study-groups?communityId=2");

      expect(
        await screen.findByRole("heading", { name: "Bu toplulukta henüz çalışma grubu yok" }),
      ).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Grup oluştur" })).toBeNull();
      expect(screen.queryByText("Birlikte çalışmak için ilk grubu siz açabilirsiniz.")).toBeNull();
    });

    it("announces again when moving between empty communities that were already loaded", async () => {
      const mock = createMockStudyGroupsClient();
      const communities = [
        makeCommunity({ id: 1, code: "BLG 101E" }),
        makeCommunity({ id: 2, code: "MAT 103E" }),
      ];
      mock.GET.mockImplementation(async (path: string) =>
        okResponse(path === "/api/v1/communities/mine" ? { ...emptyPage, items: communities } : emptyPage),
      );
      renderStudyGroupsPage(mock.client);
      const title = "Bu toplulukta henüz çalışma grubu yok";
      const choose = async (code: RegExp) => {
        fireEvent.mouseDown(screen.getByRole("combobox"));
        fireEvent.click(await screen.findByRole("option", { name: code }));
      };
      await screen.findByText(title);
      await choose(/MAT 103E/);
      await waitFor(() => expect(screen.getByRole("combobox").textContent).toContain("MAT 103E"));
      await screen.findByText(title);
      const status = document.querySelector("[role='status']");
      expect(status).toBeTruthy();

      await choose(/BLG 101E/);

      expect(screen.getByRole("combobox", { hidden: true }).textContent).toContain("BLG 101E");
      expect(screen.getByText(title)).toBeTruthy();
      // Metin aynı kaldığı için ancak alan baştan kurulursa yeniden okunur.
      expect(document.querySelector("[role='status']")).not.toBe(status);
    });

    it("asks to sign in instead of showing an empty state when the session is invalid", async () => {
      const mock = createMockStudyGroupsClient();
      mock.GET.mockImplementation(async () => errorResponse(401, "UNAUTHORIZED", "Oturum yok"));
      renderStudyGroupsPage(mock.client);

      expect(await screen.findByText(/giriş yapmalısınız/)).toBeTruthy();
      expect(screen.queryByText("Henüz bir topluluğa üye değilsiniz")).toBeNull();
      fireEvent.click(screen.getByRole("tab", { name: "Üyesi Olduğum Gruplar" }));
      expect(screen.queryByText("Henüz bir çalışma grubuna üye değilsiniz")).toBeNull();
    });
  });
});
