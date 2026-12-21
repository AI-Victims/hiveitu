/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  act,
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
  makeCommunityMember,
  makeGroup,
  makeJoinRequest,
  makeMember,
  makeMessage,
  noContentResponse,
  okResponse,
} from "../testData";
import { StudyGroupDetailPage } from "./StudyGroupDetailPage";

function setDocumentVisibility(state: DocumentVisibilityState) {
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => state,
  });
  document.dispatchEvent(new Event("visibilitychange"));
}

function renderDetailPage(
  client: ReturnType<typeof createMockStudyGroupsClient>["client"],
  initialEntry = "/study-groups/10",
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
            path="/study-groups/:groupId"
            element={<StudyGroupDetailPage client={client} />}
          />
          <Route
            path="/embed/study-groups/:groupId"
            element={<StudyGroupDetailPage client={client} />}
          />
          <Route path="/study-groups" element={<div>Liste</div>} />
          <Route path="/embed/study-groups" element={<div>Embed Liste</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  setDocumentVisibility("visible");
});

beforeEach(() => {
  vi.clearAllMocks();
  setDocumentVisibility("visible");
});

describe("StudyGroupDetailPage", () => {
  it("hides thread and member list from non-members (FR-21)", async () => {
    const mock = createMockStudyGroupsClient();
    const group = makeGroup({
      id: 10,
      name: "Gizli Başlıklı Grup",
      visibility: "private",
      my_status: "none",
    });
    mock.GET.mockResolvedValueOnce(okResponse(group));

    renderDetailPage(mock.client);

    expect(
      await screen.findByText(
        "Grup başlığı ve üye listesi yalnızca grubun üyelerine görünür.",
      ),
    ).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Katılma isteği gönder" }),
    ).toBeTruthy();
    expect(screen.queryByTestId("group-thread-section")).toBeNull();
    expect(screen.queryByTestId("group-members-section")).toBeNull();

    const calledPaths = mock.GET.mock.calls.map((call) => call[0]);
    expect(calledPaths).toEqual(["/api/v1/study-groups/{group_id}"]);
  });

  it("renders messages with removed placeholder, sends new message, loads older page, and leaves group", async () => {
    const mock = createMockStudyGroupsClient();
    const group = makeGroup({ id: 10, my_status: "member", member_count: 2 });
    const members = [
      makeMember(100, "Ayşe Yılmaz"),
      makeMember(200, "Mehmet Demir"),
    ];

    mock.GET.mockImplementation(
      async (path: string, opts?: { params?: { query?: { cursor?: string } } }) => {
        if (path === "/api/v1/study-groups/{group_id}") {
          return okResponse(group);
        }
        if (path === "/api/v1/study-groups/{group_id}/members") {
          return okResponse({ items: members, next_cursor: null });
        }
        if (path === "/api/v1/study-groups/{group_id}/messages") {
          if (opts?.params?.query?.cursor === "older-1") {
            return okResponse({
              items: [makeMessage(1, "Eski mesaj")],
              next_cursor: null,
              next_since: null,
            });
          }
          return okResponse({
            items: [
              makeMessage(2, "Merhaba arkadaşlar"),
              makeMessage(3, null, { is_removed: true }),
            ],
            next_cursor: "older-1",
            next_since: "since-1",
          });
        }
        throw new Error(`Unexpected GET ${path}`);
      },
    );

    mock.POST.mockResolvedValueOnce(
      okResponse(makeMessage(4, "Yarın saat 14.00 uygun mu?"), 201),
    );
    mock.DELETE.mockResolvedValueOnce(noContentResponse());

    renderDetailPage(mock.client);

    expect(await screen.findByText("Merhaba arkadaşlar")).toBeTruthy();
    expect(
      screen.getByText("Bu mesaj bir moderatör tarafından kaldırıldı."),
    ).toBeTruthy();

    fireEvent.click(
      screen.getByRole("button", { name: "Daha eski mesajları yükle" }),
    );
    expect(await screen.findByText("Eski mesaj")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Mesajınız"), {
      target: { value: "Yarın saat 14.00 uygun mu?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Gönder" }));
    expect(
      await screen.findByText("Yarın saat 14.00 uygun mu?"),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Gruptan ayrıl" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Gruptan ayrıl" }));

    await waitFor(() => {
      expect(mock.DELETE).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/membership",
        { params: { path: { group_id: 10 } } },
      );
    });
  });

  it("supports owner actions: approve/reject join requests, invite (with 422), remove member, and transfer ownership", async () => {
    const mock = createMockStudyGroupsClient();
    const ownerGroup = makeGroup({
      id: 10,
      community_id: 7,
      visibility: "private",
      my_status: "owner",
      owner: { id: 100, full_name: "Ayşe Yılmaz" },
      member_count: 2,
    });
    const members = [
      makeMember(100, "Ayşe Yılmaz"),
      makeMember(200, "Zeynep Kaya"),
    ];
    const joinRequests = [
      makeJoinRequest(301, "Ali Veli"),
      makeJoinRequest(302, "Deniz Ak"),
    ];

    mock.GET.mockImplementation(async (path: string) => {
      if (path === "/api/v1/study-groups/{group_id}") {
        return okResponse(ownerGroup);
      }
      if (path === "/api/v1/study-groups/{group_id}/members") {
        return okResponse({ items: members, next_cursor: null });
      }
      if (path === "/api/v1/study-groups/{group_id}/join-requests") {
        return okResponse({ items: joinRequests, next_cursor: null });
      }
      if (path === "/api/v1/communities/{community_id}/members") {
        return okResponse({
          items: [
            makeCommunityMember(200, "Zeynep Kaya"),
            makeCommunityMember(999, "Zeynep Su"),
          ],
          next_cursor: null,
        });
      }
      if (path === "/api/v1/study-groups/{group_id}/messages") {
        return okResponse({
          items: [],
          next_cursor: null,
          next_since: "since-0",
        });
      }
      throw new Error(`Unexpected GET ${path}`);
    });

    mock.POST.mockImplementation(async (path: string) => {
      if (
        path ===
        "/api/v1/study-groups/{group_id}/join-requests/{user_id}/accept"
      ) {
        return noContentResponse();
      }
      if (
        path ===
        "/api/v1/study-groups/{group_id}/join-requests/{user_id}/reject"
      ) {
        return errorResponse(404, "JOIN_REQUEST_NOT_FOUND", "İstek yok.");
      }
      if (path === "/api/v1/study-groups/{group_id}/invitations") {
        return errorResponse(
          422,
          "NOT_COMMUNITY_MEMBER",
          "Topluluk üyesi değil.",
        );
      }
      throw new Error(`Unexpected POST ${path}`);
    });
    mock.DELETE.mockResolvedValueOnce(noContentResponse());
    mock.PUT.mockResolvedValueOnce(
      okResponse({
        ...ownerGroup,
        my_status: "member",
        owner: { id: 200, full_name: "Zeynep Kaya" },
      }),
    );

    renderDetailPage(mock.client);

    const req1 = await screen.findByTestId("join-request-301");
    fireEvent.click(within(req1).getByRole("button", { name: "Onayla" }));
    expect(await screen.findByText("Katılma isteği onaylandı.")).toBeTruthy();

    const req2 = await screen.findByTestId("join-request-302");
    fireEvent.click(within(req2).getByRole("button", { name: "Reddet" }));
    expect(
      await screen.findByText("Bu katılma isteği zaten yanıtlandı."),
    ).toBeTruthy();

    fireEvent.change(
      screen.getByRole("combobox", { name: "Topluluk üyesi ara" }),
      { target: { value: "zeynep" } },
    );
    const candidate = await screen.findByRole("option", { name: "Zeynep Su" });
    expect(mock.GET).toHaveBeenCalledWith(
      "/api/v1/communities/{community_id}/members",
      {
        params: { path: { community_id: 7 }, query: { q: "zeynep", limit: 20 } },
      },
    );
    expect(
      screen
        .getByRole("option", { name: /Zeynep Kaya/ })
        .getAttribute("aria-disabled"),
    ).toBe("true");
    fireEvent.click(candidate);
    fireEvent.click(screen.getByRole("button", { name: "Davet et" }));
    expect(
      await screen.findByText("Yalnızca topluluğun üyeleri bu işlemi yapabilir."),
    ).toBeTruthy();
    expect(mock.POST).toHaveBeenCalledWith(
      "/api/v1/study-groups/{group_id}/invitations",
      { params: { path: { group_id: 10 } }, body: { user_id: 999 } },
    );

    const memberRow = await screen.findByTestId("member-row-200");
    fireEvent.click(within(memberRow).getByRole("button", { name: "Çıkar" }));
    let dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Üyeyi çıkar" }));
    await waitFor(() => {
      expect(mock.DELETE).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/members/{user_id}",
        { params: { path: { group_id: 10, user_id: 200 } } },
      );
      expect(screen.queryByRole("dialog")).toBeNull();
    });

    fireEvent.click(
      within(memberRow).getByRole("button", { name: "Sahipliği devret" }),
    );
    dialog = await screen.findByRole("dialog");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Sahipliği devret" }),
    );
    await waitFor(() => {
      expect(mock.PUT).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/owner",
        { params: { path: { group_id: 10 } }, body: { user_id: 200 } },
      );
    });
  });

  describe("5s ?since= polling and visibility (ADR-0009, MT-US07-04)", () => {
    beforeEach(() => {
      vi.useFakeTimers();
    });

    it("polls every 5s when visible, merges updates by id, pauses when hidden, and stops on 403 NOT_GROUP_MEMBER", async () => {
      const mock = createMockStudyGroupsClient();
      let groupStatus: "member" | "removed" = "member";
      let messageCallIndex = 0;

      mock.GET.mockImplementation(async (path: string) => {
        if (path === "/api/v1/study-groups/{group_id}") {
          return okResponse(makeGroup({ id: 10, my_status: groupStatus }));
        }
        if (path === "/api/v1/study-groups/{group_id}/members") {
          return okResponse({
            items: [makeMember(100, "Ayşe Yılmaz")],
            next_cursor: null,
          });
        }
        if (path === "/api/v1/study-groups/{group_id}/messages") {
          messageCallIndex += 1;
          if (messageCallIndex === 1) {
            return okResponse({
              items: [makeMessage(1, "İlk mesaj")],
              next_cursor: null,
              next_since: "since-1",
            });
          }
          if (messageCallIndex === 2) {
            return okResponse({
              items: [
                makeMessage(1, null, { is_removed: true }),
                makeMessage(2, "Canlı gelen mesaj"),
              ],
              next_cursor: null,
              next_since: "since-2",
            });
          }
          if (messageCallIndex === 3) {
            groupStatus = "removed";
            return errorResponse(
              403,
              "NOT_GROUP_MEMBER",
              "Bu içerik yalnızca grubun üyelerine açık.",
            );
          }
          return okResponse({ items: [], next_cursor: null, next_since: "since-2" });
        }
        throw new Error(`Unexpected GET ${path}`);
      });

      renderDetailPage(mock.client, "/embed/study-groups/10");

      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText("İlk mesaj")).toBeTruthy();

      // 5 sn sonra ?since=since-1 ile polling çalışır ve id üzerinden günceller
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(screen.getByText("Canlı gelen mesaj")).toBeTruthy();
      expect(
        screen.getByText("Bu mesaj bir moderatör tarafından kaldırıldı."),
      ).toBeTruthy();
      expect(screen.queryByText("İlk mesaj")).toBeNull();
      expect(mock.GET).toHaveBeenCalledWith(
        "/api/v1/study-groups/{group_id}/messages",
        {
          params: {
            path: { group_id: 10 },
            query: { since: "since-1", cursor: undefined, limit: 50 },
          },
        },
      );

      // Sekme gizlendiğinde polling tamamen durur
      const callsBeforeHidden = mock.GET.mock.calls.filter(
        (call) => call[0] === "/api/v1/study-groups/{group_id}/messages",
      ).length;
      act(() => {
        setDocumentVisibility("hidden");
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15000);
      });
      const callsWhileHidden = mock.GET.mock.calls.filter(
        (call) => call[0] === "/api/v1/study-groups/{group_id}/messages",
      ).length;
      expect(callsWhileHidden).toBe(callsBeforeHidden);

      // Sekme tekrar görünür olunca hemen kontrol eder; 403 NOT_GROUP_MEMBER alınca başlığı gizler
      await act(async () => {
        setDocumentVisibility("visible");
        await vi.advanceTimersByTimeAsync(0);
      });

      expect(
        screen.getByText(
          "Grup başlığı ve üye listesi yalnızca grubun üyelerine görünür.",
        ),
      ).toBeTruthy();
      expect(screen.queryByTestId("group-thread-section")).toBeNull();

      // Erişim kalktıktan sonra ekstra polling yapılmaz
      const callsAfterRevoke = mock.GET.mock.calls.filter(
        (call) => call[0] === "/api/v1/study-groups/{group_id}/messages",
      ).length;
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10000);
      });
      const callsLater = mock.GET.mock.calls.filter(
        (call) => call[0] === "/api/v1/study-groups/{group_id}/messages",
      ).length;
      expect(callsLater).toBe(callsAfterRevoke);
    });
  });
});
