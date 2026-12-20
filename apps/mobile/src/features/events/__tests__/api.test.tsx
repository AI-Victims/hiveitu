import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";

import { useEvents, useLocations } from "../api";

const mockClient = { GET: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

function wrapperFor(queryClient: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  };
}

function location(id: number) {
  return {
    id,
    code: `loc-${id}`,
    name: `Lokasyon ${id}`,
    category: "academic",
    latitude: 41.1,
    longitude: 29.02,
    checkin_radius_m: 50,
  };
}

let queryClient: QueryClient;

beforeEach(() => {
  jest.clearAllMocks();
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});

afterEach(() => {
  queryClient.clear();
});

test("lokasyonların bütün sayfaları cursor ile okunur", async () => {
  mockClient.GET.mockImplementation(
    async (_path: string, init: { params: { query: { cursor?: string } } }) => {
      const cursor = init.params.query.cursor;
      return cursor === "c2"
        ? { data: { items: [location(3)], next_cursor: null }, response: { status: 200 } }
        : { data: { items: [location(1), location(2)], next_cursor: "c2" }, response: { status: 200 } };
    },
  );

  const { result } = await renderHook(() => useLocations(), { wrapper: wrapperFor(queryClient) });

  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(result.current.data?.map((l) => l.id)).toEqual([1, 2, 3]);
  expect(mockClient.GET).toHaveBeenCalledTimes(2);
  expect(mockClient.GET).toHaveBeenNthCalledWith(1, "/api/v1/locations", {
    params: { query: { limit: 100 } },
  });
  expect(mockClient.GET).toHaveBeenNthCalledWith(2, "/api/v1/locations", {
    params: { query: { limit: 100, cursor: "c2" } },
  });
});

test("filtre kapalıyken henüz bitmemiş etkinlikler istenir (API varsayılanı)", async () => {
  mockClient.GET.mockResolvedValue({
    data: { items: [], next_cursor: null },
    response: { status: 200 },
  });

  const { result } = await renderHook(() => useEvents({ kind: "upcoming" }), {
    wrapper: wrapperFor(queryClient),
  });

  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/events", {
    params: { query: { limit: 100 } },
  });
});

test("'Şu an' filtresi happening_now=true ile sorar (FR-32)", async () => {
  mockClient.GET.mockResolvedValue({
    data: { items: [], next_cursor: null },
    response: { status: 200 },
  });

  const { result } = await renderHook(() => useEvents({ kind: "happening_now" }), {
    wrapper: wrapperFor(queryClient),
  });

  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/events", {
    params: { query: { limit: 100, happening_now: true } },
  });
});

test("hafta/gün filtresi from ve to ile sorar (#371)", async () => {
  mockClient.GET.mockResolvedValue({
    data: { items: [], next_cursor: null },
    response: { status: 200 },
  });
  const range = { from: "2026-12-13T21:00:00.000Z", to: "2026-12-20T21:00:00.000Z" };

  const { result } = await renderHook(() => useEvents({ kind: "range", ...range }), {
    wrapper: wrapperFor(queryClient),
  });

  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/events", {
    params: { query: { limit: 100, ...range } },
  });
});

test("sunucu hatası ekranda gösterilecek mesajla döner", async () => {
  mockClient.GET.mockResolvedValue({
    error: { error: { code: "UNAUTHORIZED", message: "Oturum süresi doldu.", details: {} } },
    response: { status: 401 },
  });

  const { result } = await renderHook(() => useEvents({ kind: "upcoming" }), {
    wrapper: wrapperFor(queryClient),
  });

  await waitFor(() => expect(result.current.isError).toBe(true));
  expect((result.current.error as Error).message).toBe("Oturum süresi doldu.");
});
