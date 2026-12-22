/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { CommunityPage } from "./CommunityPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

function ok(data: unknown) {
  return { data, response: { status: 200, ok: true } as Response };
}

function community(overrides: Record<string, unknown> = {}) {
  return {
    id: 7,
    course_id: 42,
    code: "BLG 101E",
    name: "Bilgisayar Mühendisliğine Giriş",
    member_count: 3,
    is_member: false,
    can_moderate: false,
    ...overrides,
  };
}

function renderCommunityPage(path = "/courses/42/community") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/courses/:courseId/community" element={<CommunityPage />} />
          <Route path="/communities/:communityId" element={<CommunityPage />} />
          <Route path="/communities" element={<div>Topluluk listesi</div>} />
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

describe("CommunityPage", () => {
  it("shows announcements to non-members, hides member areas, and reveals them after joining", async () => {
    let member = false;
    const announcement = {
      id: 1,
      community_id: 7,
      title: "İlk ders",
      body: "Pazartesi 10.00",
      author: { id: 99, full_name: "Cenk Yılmaz" },
      created_at: "2026-12-10T09:00:00Z",
      is_pinned: false,
    };
    vi.mocked(api.GET).mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/courses/{course_id}") {
        return ok(community({ is_member: member }));
      }
      if (path === "/api/v1/communities/{community_id}/announcements") {
        return ok({ items: [announcement], next_cursor: null });
      }
      if (path === "/api/v1/communities/{community_id}/threads") {
        return ok({ items: [], next_cursor: null });
      }
      throw new Error(`Beklenmeyen GET ${path}`);
    });
    vi.mocked(api.PUT).mockImplementation(async () => {
      member = true;
      return ok(community({ is_member: true }));
    });

    renderCommunityPage();

    expect(await screen.findByText("İlk ders")).toBeTruthy();
    expect(screen.queryByText("Ders Dokümanları")).toBeNull();
    expect(screen.queryByText("Çalışma Grupları")).toBeNull();
    const calledBefore = (vi.mocked(api.GET).mock.calls as unknown[][]).map(([path]) => path);
    expect(calledBefore).not.toContain("/api/v1/communities/{community_id}/threads");

    fireEvent.click(screen.getByRole("button", { name: "Topluluğa katıl" }));

    expect(await screen.findByText("Ders Dokümanları")).toBeTruthy();
    expect(screen.getByText("Çalışma Grupları")).toBeTruthy();
    await waitFor(() => {
      expect(vi.mocked(api.PUT)).toHaveBeenCalledWith(
        "/api/v1/communities/{community_id}/membership",
        { params: { path: { community_id: 7 } } },
      );
    });
  });

  it("shows the announcement form only to moderators and publishes an announcement", async () => {
    const announcements: Record<string, unknown>[] = [];
    vi.mocked(api.GET).mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/{community_id}") {
        return ok(community({ is_member: true, can_moderate: true }));
      }
      if (path === "/api/v1/communities/{community_id}/announcements") {
        return ok({ items: announcements, next_cursor: null });
      }
      if (path === "/api/v1/communities/{community_id}/threads") {
        return ok({ items: [], next_cursor: null });
      }
      throw new Error(`Beklenmeyen GET ${path}`);
    });
    vi.mocked(api.POST).mockImplementation(async (_path, options: { body?: unknown }) => {
      const payload = (options.body ?? {}) as { title: string; body: string };
      const created = {
        id: 2,
        community_id: 7,
        title: payload.title,
        body: payload.body,
        author: { id: 5, full_name: "Moderatör" },
        created_at: "2026-12-10T11:00:00Z",
        is_pinned: false,
      };
      announcements.unshift(created);
      return ok(created);
    });

    renderCommunityPage("/communities/7");

    expect(
      await screen.findByRole("button", { name: "Duyuru yayımla" }),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Duyuru yayımla" }));
    fireEvent.change(screen.getByLabelText(/Duyuru başlığı/), {
      target: { value: "Sınav tarihi" },
    });
    fireEvent.change(screen.getByLabelText(/Duyuru metni/), {
      target: { value: "Final 25 Aralık'ta." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Yayımla" }));

    expect(await screen.findByText("Duyuru yayımlandı.")).toBeTruthy();
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith(
      "/api/v1/communities/{community_id}/announcements",
      {
        params: { path: { community_id: 7 } },
        body: { title: "Sınav tarihi", body: "Final 25 Aralık'ta." },
      },
    );
    expect(await screen.findByText("Sınav tarihi")).toBeTruthy();
  });

  it("hides the announcement form from regular members", async () => {
    vi.mocked(api.GET).mockImplementation(async (path: string) => {
      if (path === "/api/v1/communities/{community_id}") {
        return ok(community({ is_member: true, can_moderate: false }));
      }
      if (path === "/api/v1/communities/{community_id}/announcements") {
        return ok({ items: [], next_cursor: null });
      }
      if (path === "/api/v1/communities/{community_id}/threads") {
        return ok({ items: [], next_cursor: null });
      }
      throw new Error(`Beklenmeyen GET ${path}`);
    });

    renderCommunityPage("/communities/7");

    expect(await screen.findByText("Duyurular")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Duyuru yayımla" })).toBeNull();
  });
});
