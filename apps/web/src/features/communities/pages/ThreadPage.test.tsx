/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { ThreadPage } from "./ThreadPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

function renderThreadPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retryDelay: 0 }, mutations: { retryDelay: 0 } },
  });
  const view = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/communities/7/threads/11"]}>
        <Routes>
          <Route
            path="/communities/:communityId/threads/:threadId"
            element={<ThreadPage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...view, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
});

describe("ThreadPage", () => {
  it("hides the comments when the thread has been removed by a moderator", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      data: {
        id: 11,
        community_id: 7,
        title: null,
        body: null,
        author: { id: 2, full_name: "Öğrenci" },
        created_at: "2026-12-10T10:00:00Z",
        last_activity_at: "2026-12-10T10:00:00Z",
        comment_count: 0,
        is_removed: true,
      },
      response: { status: 200 } as Response,
    });

    renderThreadPage();

    expect(
      await screen.findByText(
        "Bu başlık bir moderatör tarafından kaldırıldı. Yorumlar gizlendi.",
      ),
    ).toBeTruthy();
    const called = (vi.mocked(api.GET).mock.calls as unknown[][]).map(([path]) => path);
    expect(called).toEqual(["/api/v1/communities/threads/{thread_id}"]);
    expect(screen.queryByText("Yorumlar")).toBeNull();
  });
  it("keeps the thread and comments visible when a background refresh fails", async () => {
    const thread = {
      id: 11,
      community_id: 7,
      title: "Hafta 5 tartışması",
      body: "Bu başlık korunmalı.",
      author: { id: 2, full_name: "Öğrenci" },
      created_at: "2026-12-10T10:00:00Z",
      last_activity_at: "2026-12-10T10:00:00Z",
      comment_count: 0,
      is_removed: false,
    };
    let threadCalls = 0;
    vi.mocked(api.GET).mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/threads/{thread_id}") {
        threadCalls += 1;
        if (threadCalls === 1) return { data: thread, response: { status: 200 } as Response };
        throw new TypeError("offline");
      }
      if (path === "/api/v1/communities/threads/{thread_id}/comments") {
        return { data: { items: [], next_cursor: null, next_since: null }, response: { status: 200 } as Response };
      }
      throw new Error(`Beklenmeyen GET ${path}`);
    });

    const { queryClient } = renderThreadPage();
    expect(await screen.findByRole("heading", { name: "Hafta 5 tartışması" })).toBeTruthy();
    expect(await screen.findByText("Yorumlar")).toBeTruthy();

    await act(async () => {
      await queryClient.refetchQueries({ queryKey: ["communities", "thread", 11] });
    });

    expect(await screen.findByText(/Başlık yenilenemedi/)).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Hafta 5 tartışması" })).toBeTruthy();
    expect(screen.getByText("Yorumlar")).toBeTruthy();
  });

});
