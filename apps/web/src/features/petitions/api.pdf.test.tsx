/* @vitest-environment jsdom */
/** #452: çevrimdışıyken PDF isteği beklemeye alınmaz; kullanıcı hatayı hemen görür. */
import { QueryClient, QueryClientProvider, onlineManager } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../app/api";
import { usePetitionPdfDownload } from "./api";

vi.mock("../../app/api", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() } }));

function renderDownload() {
  const queryClient = new QueryClient();
  return renderHook(() => usePetitionPdfDownload(), {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  }).result;
}

describe("çevrimdışıyken PDF indirme", () => {
  beforeEach(() => onlineManager.setOnline(false));
  afterEach(() => {
    onlineManager.setOnline(true);
    vi.unstubAllGlobals();
    vi.mocked(api.GET).mockReset();
  });

  it("mobil uygulamaya isteği hemen iletir; uyarıyı uygulama gösterir", async () => {
    const postMessage = vi.fn();
    vi.stubGlobal("ReactNativeWebView", { postMessage });
    const result = renderDownload();

    act(() => result.current.mutate(5));

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(postMessage).toHaveBeenCalledExactlyOnceWith('{"type":"petition-pdf","petitionId":5}');
  });

  it("tarayıcıda düğme takılı kalmaz, ağ hatası görünür", async () => {
    vi.mocked(api.GET).mockRejectedValue(new TypeError("Failed to fetch"));
    const result = renderDownload();

    act(() => result.current.mutate(5));

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.isPending).toBe(false);
  });
});
