/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import { formatUnreadCount, UnreadNavBadge } from "./UnreadNavBadge";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn() },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

function mockCount(count: number) {
  vi.mocked(api.GET).mockResolvedValue({ data: { count } } as never);
}

function renderBadge() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <UnreadNavBadge />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("UnreadNavBadge", () => {
  it("okunmamış sayısını ve ekran okuyucu metnini gösterir", async () => {
    mockCount(3);
    renderBadge();

    const badge = await screen.findByTestId("unread-nav-badge");
    expect(badge.textContent).toBe("33 okunmamış");
    expect(screen.getByText("3 okunmamış")).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/notifications/unread-count");
  });

  it("sayı sıfırsa hiçbir şey çizmez", async () => {
    mockCount(0);
    renderBadge();

    await waitFor(() => expect(api.GET).toHaveBeenCalled());
    expect(screen.queryByTestId("unread-nav-badge")).toBeNull();
  });

  it("oturum yoksa istek atmaz ve çizmez", () => {
    vi.mocked(hasSession).mockReturnValue(false);
    mockCount(5);
    renderBadge();

    expect(screen.queryByTestId("unread-nav-badge")).toBeNull();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("99'dan büyük sayıları kısaltır", () => {
    expect(formatUnreadCount(7)).toBe("7");
    expect(formatUnreadCount(99)).toBe("99");
    expect(formatUnreadCount(120)).toBe("99+");
  });
});
