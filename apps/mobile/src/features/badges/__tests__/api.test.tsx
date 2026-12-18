import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";

import { BADGES, CHECKINS, checkIn, collection, fail, ok } from "../__fixtures__/badges";
import { badgeKeys, useBadges, useCheckIn } from "../api";
import { ApiError } from "../errors";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

let queryClient: QueryClient;

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}

beforeEach(() => {
  jest.clearAllMocks();
  queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === BADGES) return ok(collection());
    throw new Error(`beklenmeyen GET ${path}`);
  });
});

afterEach(() => queryClient.clear());

test("rozet koleksiyonunu GET /badges ile ister", async () => {
  const { result } = await renderHook(() => useBadges(), { wrapper });

  await waitFor(() => expect(result.current.data).toEqual(collection()));
  expect(mockClient.GET).toHaveBeenCalledWith(BADGES);
});

test("konumla check-in konumu, doğruluğu ve lokasyonu gönderir", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn(), 201));
  const { result } = await renderHook(() => useCheckIn(), { wrapper });

  let response: unknown;
  await act(async () => {
    response = await result.current.mutateAsync({
      locationId: 2,
      position: { latitude: 41.1, longitude: 29.03, accuracy_m: 12 },
    });
  });

  expect(response).toEqual(checkIn());
  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, {
    body: { location_id: 2, latitude: 41.1, longitude: 29.03, accuracy_m: 12 },
  });
});

test("cihaz doğruluk bildirmezse istekte doğruluk alanı olmaz", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn(), 201));
  const { result } = await renderHook(() => useCheckIn(), { wrapper });

  await act(async () => {
    await result.current.mutateAsync({
      locationId: 2,
      position: { latitude: 41.1, longitude: 29.03, accuracy_m: null },
    });
  });

  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, {
    body: { location_id: 2, latitude: 41.1, longitude: 29.03 },
  });
});

test("demo check-in konum göndermez (FR-35)", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn({ is_demo: true }), 201));
  const { result } = await renderHook(() => useCheckIn(), { wrapper });

  await act(async () => {
    await result.current.mutateAsync({ locationId: 2, position: null });
  });

  expect(mockClient.POST).toHaveBeenCalledWith(CHECKINS, { body: { location_id: 2 } });
});

test("check-in'den sonra rozet koleksiyonu ve profil yenilenir", async () => {
  mockClient.POST.mockResolvedValue(ok(checkIn(), 201));
  queryClient.setQueryData(badgeKeys.collection(), collection());
  queryClient.setQueryData(["profile", 42], { id: 42 });
  const { result } = await renderHook(() => useCheckIn(), { wrapper });

  await act(async () => {
    await result.current.mutateAsync({ locationId: 2, position: null });
  });

  await waitFor(() => {
    expect(queryClient.getQueryState(badgeKeys.collection())?.isInvalidated).toBe(true);
    expect(queryClient.getQueryState(["profile", 42])?.isInvalidated).toBe(true);
  });
});

test("hata zarfı kodlu ApiError'a çevrilir; yarıçap dışında sunucu mesajı kullanılır", async () => {
  mockClient.POST.mockResolvedValue(
    fail(422, "OUTSIDE_CHECKIN_RADIUS", "Bu noktaya yaklaşık 340 m uzaktasınız.", {
      distance_m: 340,
      checkin_radius_m: 60,
    }),
  );
  const { result } = await renderHook(() => useCheckIn(), { wrapper });

  let error: unknown;
  await act(async () => {
    error = await result.current
      .mutateAsync({ locationId: 2, position: { latitude: 41, longitude: 29, accuracy_m: 5 } })
      .catch((e: unknown) => e);
  });

  expect(error).toBeInstanceOf(ApiError);
  expect((error as ApiError).code).toBe("OUTSIDE_CHECKIN_RADIUS");
  expect((error as ApiError).message).toBe("Bu noktaya yaklaşık 340 m uzaktasınız.");
});
