/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { api } from "../../app/api";
import {
  aiQuotaKey,
  aiQuotaOptions,
  useAiQuota,
  usePetitionDraft,
  type PetitionsApi,
} from "./api";

vi.mock("../../app/api", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() } }));

const QUOTA = { limit: 1000, used: 650, remaining: 350, resets_at: "2026-12-16T00:00:00Z" };
const BODY = { type: "new_section", course_id: 1, reason: "Şube dolu" } as never;

function wrapper(queryClient: QueryClient) {
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}

describe("kalan AI hakkı (#403)", () => {
  it("hakkı /api/v1/ai-usage/me'den ister", async () => {
    const GET = vi.fn().mockResolvedValue({ data: QUOTA, response: new Response(null, { status: 200 }) });

    const result = await new QueryClient().fetchQuery(aiQuotaOptions({ GET } as unknown as PetitionsApi));

    expect(result).toEqual(QUOTA);
    expect(GET).toHaveBeenCalledWith("/api/v1/ai-usage/me");
  });

  it("hata verirse tekrar denemez", () => {
    expect(aiQuotaOptions({} as PetitionsApi).retry).toBe(false);
  });

  it.each([
    ["taslak gelince", { data: { title: "T", body: "B" }, response: new Response(null, { status: 200 }) }],
    [
      "429'da",
      {
        error: { error: { code: "AI_USER_LIMIT_REACHED", message: "x" } },
        response: new Response(null, { status: 429 }),
      },
    ],
  ])("%s hak yenilenir", async (_case, reply) => {
    vi.mocked(api.POST).mockResolvedValue(reply as never);
    const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    const { result } = renderHook(() => usePetitionDraft(), { wrapper: wrapper(queryClient) });

    await act(async () => {
      await result.current.mutateAsync(BODY).catch(() => undefined);
    });

    expect(invalidate).toHaveBeenCalledWith({ queryKey: aiQuotaKey });
  });

  it("taslak, kalan hak sorgusu bitmeden görünür (#414)", async () => {
    const draft = { title: "T", body: "B" };
    vi.mocked(api.POST).mockResolvedValue({
      data: draft,
      response: new Response(null, { status: 200 }),
    } as never);
    // İlk hak isteği cevaplanır, taslaktan sonraki yenileme hiç bitmez.
    vi.mocked(api.GET)
      .mockReset()
      .mockResolvedValueOnce({ data: QUOTA, response: new Response(null, { status: 200 }) } as never)
      .mockReturnValue(new Promise(() => undefined) as never);
    const { result } = renderHook(() => ({ quota: useAiQuota(), draft: usePetitionDraft() }), {
      wrapper: wrapper(new QueryClient()),
    });
    await waitFor(() => expect(result.current.quota.isSuccess).toBe(true));

    act(() => result.current.draft.mutate(BODY));

    await waitFor(() => expect(result.current.draft.isSuccess).toBe(true));
    expect(result.current.draft.data).toEqual(draft);
    expect(api.GET).toHaveBeenCalledTimes(2);
    expect(result.current.quota.isFetching).toBe(true);
  });
});
