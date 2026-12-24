/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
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
