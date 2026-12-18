import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";

import { type Listing, useCreateListing, useListing, useListingAction, useListings } from "../api";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

type Result = { data?: unknown; error?: unknown; response: { status: number } };

const LIST = "/api/v1/listings";
const DETAIL = "/api/v1/listings/{listing_id}";

function listing(overrides: Partial<Listing> = {}): Listing {
  return {
    id: 1,
    category: "sport",
    title: "Halı saha maçı",
    description: "",
    place: "Saha",
    starts_at: "2026-12-20T15:00:00Z",
    capacity: 9,
    participant_count: 3,
    status: "active",
    is_removed: false,
    author: { id: 7, full_name: "Ayşe Yılmaz" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: "2026-12-17T06:00:00Z",
    updated_at: "2026-12-17T06:00:00Z",
    ...overrides,
  };
}

function ok(data: unknown): Result {
  return { data, response: { status: 200 } };
}

function calls(path: string): number {
  return mockClient.GET.mock.calls.filter(([called]) => called === path).length;
}

/** İlk liste isteği yanıtlanır; sonrakiler (yenileme) hiç bitmez. */
function serveWithHangingListRefetch() {
  mockClient.GET.mockImplementation((path: string) => {
    if (path === DETAIL) return Promise.resolve(ok(listing()));
    if (path === LIST) {
      return calls(LIST) === 1
        ? Promise.resolve(ok({ items: [listing()], next_cursor: null }))
        : new Promise<Result>(() => undefined);
    }
    throw new Error(`beklenmeyen GET ${path}`);
  });
}

let queryClient: QueryClient;

async function renderListingHooks() {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  const hook = await renderHook(
    () => ({
      list: useListings(null),
      detail: useListing(1),
      action: useListingAction(1),
      create: useCreateListing(),
    }),
    { wrapper },
  );
  await waitFor(() => expect(hook.result.current.list.isSuccess && hook.result.current.detail.isSuccess).toBe(true));
  return hook;
}

beforeEach(() => {
  jest.clearAllMocks();
  queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
});

afterEach(() => {
  queryClient.clear();
});

test("katılım başarılıysa dönen ilan yazılır, detay yeniden istenmez, liste yenilenir", async () => {
  serveWithHangingListRefetch();
  mockClient.POST.mockResolvedValue(ok(listing({ is_participant: true, participant_count: 4 })));
  const { result } = await renderListingHooks();

  // Liste yenilemesi hiç bitmese de işlem tamamlanır.
  await act(async () => {
    await result.current.action.mutateAsync("join");
  });

  // Önbellek güncellemesi gözlemciye bir sonraki tick'te ulaşır.
  await waitFor(() => expect(result.current.detail.data?.participant_count).toBe(4));
  expect(calls(DETAIL)).toBe(1);
  expect(calls(LIST)).toBe(2);
});

test("işlem hata verirse detay yenilenir ve hata yenilenmiş detayla birlikte gelir", async () => {
  let full = false;
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === DETAIL) return ok(listing(full ? { participant_count: 9 } : {}));
    if (path === LIST) return ok({ items: [listing()], next_cursor: null });
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.POST.mockImplementation(async () => {
    full = true;
    return {
      error: { error: { code: "LISTING_FULL", message: "Full", details: {} } },
      response: { status: 409 },
    };
  });
  const { result } = await renderListingHooks();

  let failure: unknown;
  await act(async () => {
    failure = await result.current.action.mutateAsync("join").catch((error: unknown) => error);
  });

  expect((failure as Error).message).toBe("İlanın kapasitesi doldu.");
  expect(calls(DETAIL)).toBe(2);
  expect(queryClient.getQueryData<Listing>(["listings", "detail", 1])?.participant_count).toBe(9);
});

test("yeni ilan, liste yenilemesini beklemeden tamamlanır ve detay önbelleğe yazılır", async () => {
  serveWithHangingListRefetch();
  mockClient.POST.mockResolvedValue({ data: listing({ id: 42, can_manage: true }), response: { status: 201 } });
  const { result } = await renderListingHooks();

  let created: Listing | undefined;
  await act(async () => {
    created = await result.current.create.mutateAsync({
      category: "sport",
      title: "Maç",
      place: "Saha",
      description: "",
      capacity: 4,
      starts_at: "2026-12-20T15:00:00Z",
    });
  });

  expect(created?.id).toBe(42);
  expect(queryClient.getQueryData<Listing>(["listings", "detail", 42])?.can_manage).toBe(true);
  expect(calls(LIST)).toBe(2);
});
