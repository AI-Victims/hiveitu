/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { ThreadPage } from "./ThreadPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const ok = (data: unknown) => ({ data, response: { status: 200 } as Response });
const fail = (status: number, code: string) => ({
  error: { error: { code } },
  response: { status } as Response,
});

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
  is_pinned: false,
};

function mockThreadGet(threadValue: unknown = thread) {
  vi.mocked(api.GET).mockImplementation(async (path: string) => {
    if (path === "/api/v1/communities/threads/{thread_id}") return ok(threadValue);
    if (path === "/api/v1/communities/threads/{thread_id}/comments") {
      return ok({ items: [], next_cursor: null, next_since: null });
    }
    throw new Error(`Beklenmeyen GET ${path}`);
  });
}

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
        is_pinned: false,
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
    expect(screen.queryByRole("button", { name: "Bildir" })).toBeNull();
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
      is_pinned: false,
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

  it("reports a thread with a reason and disables the button after success", async () => {
    mockThreadGet();
    vi.mocked(api.POST).mockResolvedValueOnce(
      ok({
        id: 1,
        item_type: "thread",
        item_id: 11,
        answer_version: null,
        reason: "Uygunsuz",
        created_at: "2026-12-10T11:00:00Z",
      }),
    );
    renderThreadPage();

    fireEvent.click(await screen.findByRole("button", { name: "Bildir" }));
    expect(await screen.findByRole("dialog")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "  Uygunsuz  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bildirim moderasyon kuyruğuna iletildi.")).toBeTruthy();
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/reports", {
      body: { item_type: "thread", item_id: 11, reason: "Uygunsuz" },
    });
    const reportedButton = (await screen.findByRole("button", { name: "Bildirildi" })) as HTMLButtonElement;
    expect(reportedButton.disabled).toBe(true);
  });

  it("keeps the dialog open with the Turkish message when the thread is the user's own content", async () => {
    mockThreadGet();
    vi.mocked(api.POST).mockResolvedValueOnce(fail(409, "CANNOT_REPORT_OWN_ITEM"));
    renderThreadPage();

    fireEvent.click(await screen.findByRole("button", { name: "Bildir" }));
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Uygunsuz" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Kendi içeriğinizi bildiremezsiniz.")).toBeTruthy();
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("refreshes the thread and closes the dialog when the reported thread was already removed", async () => {
    let threadCalls = 0;
    vi.mocked(api.GET).mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/threads/{thread_id}") {
        threadCalls += 1;
        return ok(
          threadCalls === 1
            ? thread
            : { ...thread, title: null, body: null, is_removed: true },
        );
      }
      if (path === "/api/v1/communities/threads/{thread_id}/comments") {
        return ok({ items: [], next_cursor: null, next_since: null });
      }
      throw new Error(`Beklenmeyen GET ${path}`);
    });
    vi.mocked(api.POST).mockResolvedValueOnce(fail(409, "ITEM_REMOVED"));
    renderThreadPage();

    fireEvent.click(await screen.findByRole("button", { name: "Bildir" }));
    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Uygunsuz" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bu içerik zaten moderatör tarafından kaldırıldı.")).toBeTruthy();
    expect(await screen.findByText("Bu başlık bir moderatör tarafından kaldırıldı. Yorumlar gizlendi.")).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(threadCalls).toBeGreaterThanOrEqual(2));
  });

});
