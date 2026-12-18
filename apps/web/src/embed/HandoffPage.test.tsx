/* @vitest-environment jsdom */
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { StrictMode } from "react";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../app/api";
import { getAccessToken, getRefreshToken, setTokens } from "../features/auth";
import { HANDOFF_ERROR_MESSAGE, HandoffPage } from "./HandoffPage";

vi.mock("../app/api", () => ({ api: { POST: vi.fn() } }));

function renderAt(url: string) {
  const router = createMemoryRouter(
    [
      { path: "/embed/handoff", element: <HandoffPage /> },
      { path: "/embed/*", element: <p>Hedef sayfa</p> },
    ],
    { initialEntries: [url] },
  );
  render(
    <StrictMode>
      <RouterProvider router={router} />
    </StrictMode>,
  );
  return router;
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
});

describe("HandoffPage", () => {
  it("kodu takas eder, eski oturumun üzerine yazar ve geçmişi değiştirerek yönlendirir", async () => {
    setTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    vi.mocked(api.POST).mockResolvedValueOnce({
      data: { access_token: "new-access", refresh_token: "new-refresh" },
    } as never);

    const router = renderAt("/embed/handoff?code=abc123&next=/embed/courses/7");

    expect(await screen.findByText("Hedef sayfa")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/embed/courses/7");
    expect(router.state.historyAction).toBe("REPLACE");
    expect(api.POST).toHaveBeenCalledTimes(1);
    expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/handoff/exchange", {
      body: { code: "abc123" },
    });
    expect(getAccessToken()).toBe("new-access");
    expect(getRefreshToken()).toBe("new-refresh");
  });

  it("güvensiz next değerinde ders kataloğuna yönlendirir", async () => {
    vi.mocked(api.POST).mockResolvedValueOnce({
      data: { access_token: "a", refresh_token: "r" },
    } as never);

    const router = renderAt("/embed/handoff?code=abc123&next=https://evil.example/");

    await screen.findByText("Hedef sayfa");
    expect(router.state.location.pathname).toBe("/embed/courses");
  });

  it("kod yoksa hata gösterir ve eski oturumu siler", async () => {
    setTokens({ accessToken: "old-access", refreshToken: "old-refresh" });

    renderAt("/embed/handoff?next=/embed/courses");

    expect(await screen.findByText(HANDOFF_ERROR_MESSAGE)).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
    expect(getAccessToken()).toBeNull();
  });

  it("takas reddedilirse hata gösterir, oturum açmaz ve kodu URL'den siler", async () => {
    setTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    vi.mocked(api.POST).mockResolvedValueOnce({
      error: { error: { code: "INVALID_HANDOFF_CODE", message: "invalid" } },
    } as never);

    const router = renderAt("/embed/handoff?code=used&next=/embed/courses");

    expect(await screen.findByText(HANDOFF_ERROR_MESSAGE)).toBeTruthy();
    await waitFor(() => expect(router.state.location.search).toBe(""));
    expect(router.state.historyAction).toBe("REPLACE");
    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });

  it("sunucuya ulaşılamazsa hata gösterir ve kodu URL'den siler", async () => {
    vi.mocked(api.POST).mockRejectedValueOnce(new TypeError("Failed to fetch"));

    const router = renderAt("/embed/handoff?code=abc123");

    expect(await screen.findByText(HANDOFF_ERROR_MESSAGE)).toBeTruthy();
    await waitFor(() => expect(router.state.location.search).toBe(""));
    expect(router.state.historyAction).toBe("REPLACE");
    expect(getAccessToken()).toBeNull();
  });
});
