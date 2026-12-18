/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { ThreadPage } from "./ThreadPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

function renderThreadPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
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
});
