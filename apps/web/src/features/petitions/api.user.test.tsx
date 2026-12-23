/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../app/api";
import { useCurrentUserId, useIsStudent } from "./api";

vi.mock("../../app/api", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() } }));

function mockUser(roles: string[]) {
  vi.mocked(api.GET).mockResolvedValue({
    data: { id: 7, roles },
    response: new Response(null, { status: 200 }),
  } as never);
}

function open() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return renderHook(() => ({ id: useCurrentUserId(), isStudent: useIsStudent() }), {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  });
}

describe("dilekçe sayfalarında oturumdaki kullanıcı (#464)", () => {
  beforeEach(() => vi.clearAllMocks());

  it.each([
    [["student"], true],
    [["student", "admin"], true],
    [["admin"], false],
  ])("%s rolleri için öğrenci mi: %s", async (roles, expected) => {
    mockUser(roles);
    const { result } = open();

    await waitFor(() => expect(result.current.isStudent.data).toBe(expected));
    expect(result.current.id.data).toBe(7);
    // Kimlik ve rol tek istekten okunur.
    expect(api.GET).toHaveBeenCalledTimes(1);
    expect(api.GET).toHaveBeenCalledWith("/api/v1/users/me");
  });
});
