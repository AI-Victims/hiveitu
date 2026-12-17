import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react-native";
import type { ReactNode } from "react";

import { UNREAD_POLL_MS, useUnreadCount } from "../api";

const mockClient = { GET: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

afterEach(() => {
  jest.useRealTimers();
});

test("okunmamış sayısı ön plandayken 30 saniyede bir sorulur (ADR-0009 §2.3)", async () => {
  jest.useFakeTimers();
  mockClient.GET.mockResolvedValue({ data: { count: 3 }, response: { status: 200 } });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );

  const { result } = await renderHook(() => useUnreadCount(), { wrapper });
  await act(async () => {
    await jest.advanceTimersByTimeAsync(0);
  });
  expect(result.current.data).toBe(3);
  expect(mockClient.GET).toHaveBeenCalledTimes(1);

  await act(async () => {
    await jest.advanceTimersByTimeAsync(UNREAD_POLL_MS);
  });

  expect(UNREAD_POLL_MS).toBe(30_000);
  expect(mockClient.GET).toHaveBeenCalledTimes(2);
  expect(mockClient.GET).toHaveBeenLastCalledWith("/api/v1/notifications/unread-count");
  queryClient.clear();
});
