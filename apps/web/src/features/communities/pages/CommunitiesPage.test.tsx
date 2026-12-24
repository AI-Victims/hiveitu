/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { CommunitiesPage } from "./CommunitiesPage";

vi.mock("../../../app/api", () => ({ api: { GET: vi.fn() } }));

function renderPage(path = "/communities") {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/communities" element={<CommunitiesPage />} />
          <Route path="/embed/communities" element={<CommunitiesPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function serve(response: unknown) {
  vi.mocked(api.GET).mockImplementation((async () => response) as never);
}

beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

describe("CommunitiesPage (#464)", () => {
  it.each([
    ["/communities", "/courses"],
    ["/embed/communities", "/embed/courses"],
  ])("üyelik yokken %s sayfası derslere yönlendirir", async (path, href) => {
    serve({ data: { items: [], next_cursor: null }, response: { status: 200, ok: true } });
    renderPage(path);

    expect(
      await screen.findByRole("heading", { name: "Henüz bir ders topluluğuna üye değilsiniz" }),
    ).toBeTruthy();
    expect(screen.getByTestId("empty-illustration-communities")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Derslere göz at" }).getAttribute("href")).toBe(href);
  });

  it("yüklenirken ve hatada boş durum göstermez", async () => {
    serve({ error: { error: { code: "VALIDATION_ERROR" } }, response: { status: 400, ok: false } });
    renderPage();

    expect(screen.getByText("Topluluklar yükleniyor…")).toBeTruthy();
    expect(screen.queryByTestId("empty-illustration-communities")).toBeNull();
    expect(await screen.findByRole("button", { name: "Tekrar dene" })).toBeTruthy();
    expect(screen.queryByTestId("empty-illustration-communities")).toBeNull();
  });
});

describe("CommunitiesPage listesi (#466)", () => {
  const COMMUNITY = {
    id: 3,
    course_id: 42,
    code: "BLG 223E",
    name: "Data Structures",
    member_count: 146,
    is_member: true,
  };

  it("ders kodu kutusunu, dersin adını, kodunu ve üye sayısını gösterir", async () => {
    serve({ data: { items: [COMMUNITY], next_cursor: null }, response: { status: 200, ok: true } });
    renderPage();

    // Kutu ada girmez: ekran okuyucu ders kodunu bir kez okur.
    const link = await screen.findByRole("link", { name: "Data Structures BLG 223E · 146 üye" });
    expect(link.getAttribute("href")).toBe("/communities/3");
    const badge = within(link).getByTestId("course-code-badge");
    expect(within(badge).getByText("BLG")).toBeTruthy();
    expect(within(badge).getByText("223E")).toBeTruthy();
  });

  it("üye olunmayan topluluğu belirtir", async () => {
    serve({
      data: { items: [{ ...COMMUNITY, is_member: false }], next_cursor: null },
      response: { status: 200, ok: true },
    });
    renderPage();

    expect(await screen.findByText("BLG 223E · 146 üye · Üye değilsiniz")).toBeTruthy();
  });
});
