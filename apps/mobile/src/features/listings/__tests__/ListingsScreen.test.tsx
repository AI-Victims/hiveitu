import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { router } from "expo-router";
import { act, fireEvent, renderRouter, screen } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { StyleSheet, Text } from "react-native";

import type { Listing } from "../api";
import ListingsScreen from "../screens/ListingsScreen";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

type Query = { category?: string; cursor?: string; limit?: number };
type Result = { data?: unknown; error?: unknown; response: { status: number } };

function at(day: number, hour: number): string {
  return new Date(2026, 11, day, hour, 0).toISOString();
}

function listing(id: number, overrides: Partial<Listing> = {}): Listing {
  return {
    id,
    category: "sport",
    title: `İlan ${id}`,
    description: "",
    place: "Halı saha",
    starts_at: at(20, 18),
    capacity: 10,
    participant_count: 2,
    status: "active",
    is_removed: false,
    author: { id: 7, full_name: "Ayşe Yılmaz" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: at(17, 9),
    updated_at: at(17, 9),
    ...overrides,
  };
}

const MATCH = listing(1, { title: "Halı saha maçı", participant_count: 3, capacity: 9 });
const CHESS = listing(2, {
  title: "Satranç turnuvası",
  category: "game",
  place: "Kütüphane",
  starts_at: at(18, 18),
  is_participant: true,
});
const CANCELLED = listing(3, { title: "Kampüs yürüyüşü", category: "other", status: "cancelled" });

function ok(items: Listing[], next_cursor: string | null = null): Result {
  return { data: { items, next_cursor }, response: { status: 200 } };
}

const SERVER_ERROR: Result = {
  error: { error: { code: "INTERNAL", message: "İlanlar alınamadı.", details: {} } },
  response: { status: 500 },
};

function serve(
  handler: (query: Query) => Promise<Result> | Result = () => ok([MATCH, CHESS, CANCELLED]),
  roles: string[] = ["student"],
) {
  mockClient.GET.mockImplementation(async (path: string, init: { params: { query: Query } }) => {
    if (path === "/api/v1/listings") return handler(init.params.query);
    if (path === "/api/v1/users/me") return { data: { id: 7, roles }, response: { status: 200 } };
    throw new Error(`beklenmeyen GET ${path}`);
  });
}

function listingsCalls(): Query[] {
  return mockClient.GET.mock.calls
    .filter(([path]) => path === "/api/v1/listings")
    .map(([, init]) => (init as { params: { query: Query } }).params.query);
}

let queryClient: QueryClient;

function Detail() {
  return <Text>detay ekranı</Text>;
}
function NewListing() {
  return <Text>yeni ilan ekranı</Text>;
}

async function renderScreen() {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderRouter(
    { "listings/index": ListingsScreen, "listings/[id]": Detail, "listings/new": NewListing },
    { initialUrl: "/listings", wrapper },
  );
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.useFakeTimers({ now: new Date(2026, 11, 18, 9, 30), advanceTimers: true });
});

afterEach(() => {
  queryClient.clear();
  jest.useRealTimers();
});

test("ilanları zaman, yer, doluluk ve durum etiketleriyle listeler", async () => {
  serve();
  await renderScreen();

  expect(await screen.findByText("Halı saha maçı")).toBeOnTheScreen();
  expect(screen.getByText("3/9 kişi")).toBeOnTheScreen();
  expect(screen.getByText("Satranç turnuvası")).toBeOnTheScreen();
  expect(screen.getByText("Katıldın")).toBeOnTheScreen();
  expect(screen.getByText("Kampüs yürüyüşü")).toBeOnTheScreen();
  expect(screen.getByText("İptal edildi")).toBeOnTheScreen();
  expect(
    screen.getByLabelText("Satranç turnuvası, Oyun, Bugün 18:00, Kütüphane, 2/10 kişi, katıldın"),
  ).toBeOnTheScreen();
  expect(listingsCalls()).toEqual([{ limit: 20 }]);
});

test("kendi ilanı kartta işaretlenir", async () => {
  serve(() => ok([listing(4, { title: "Basket maçı", can_manage: true }), MATCH]));
  await renderScreen();

  expect(await screen.findByText("Senin ilanın")).toBeOnTheScreen();
  expect(screen.getAllByText("Senin ilanın")).toHaveLength(1);
  expect(
    screen.getByLabelText("Basket maçı, Spor, 20 Aralık Pazar 18:00, Halı saha, 2/10 kişi, senin ilanın"),
  ).toBeOnTheScreen();
});

test("kategori filtresi API'ye category ile sorar ve seçili görünür", async () => {
  serve((query) => (query.category === "game" ? ok([CHESS]) : ok([MATCH, CHESS, CANCELLED])));
  await renderScreen();
  await screen.findByText("Halı saha maçı");

  await fireEvent.press(screen.getByRole("button", { name: "Oyun" }));

  expect(await screen.findByText("Satranç turnuvası")).toBeOnTheScreen();
  expect(screen.queryByText("Halı saha maçı")).toBeNull();
  expect(listingsCalls()).toContainEqual({ limit: 20, category: "game" });
  expect(screen.getByRole("button", { name: "Oyun" })).toBeSelected();
  expect(screen.getByRole("button", { name: "Tümü" })).not.toBeSelected();

  await fireEvent.press(screen.getByRole("button", { name: "Tümü" }));
  expect(await screen.findByText("Halı saha maçı")).toBeOnTheScreen();
});

test("boş listede ve boş kategoride açıklayıcı mesaj gösterir", async () => {
  serve((query) => (query.category ? ok([]) : ok([])));
  await renderScreen();

  expect(await screen.findByRole("header", { name: "Henüz ilan yok" })).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole("button", { name: "Spor" }));
  expect(await screen.findByRole("header", { name: "Bu kategoride ilan yok" })).toBeOnTheScreen();
});

test("boş listede öğrenci tek bir İlan ver düğmesi görür ve ilan ekranına gider (#464)", async () => {
  serve(() => ok([]));
  await renderScreen();

  expect(await screen.findByText("Maç, oyun ya da buluşma için ilk ilanı sen aç.")).toBeOnTheScreen();
  // Yüzen "+" aynı işi yapar; ikisi birden görünmez.
  expect(screen.getAllByRole("button", { name: "İlan ver" })).toHaveLength(1);
  expect(screen.getByText("İlan ver")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "İlan ver" }));
  expect(screen).toHavePathname("/listings/new");
});

test("boş liste yenilenemezse de tek İlan ver düğmesi kalır (#464)", async () => {
  let fail = false;
  serve(() => (fail ? SERVER_ERROR : ok([])));
  await renderScreen();
  await screen.findByText("Maç, oyun ya da buluşma için ilk ilanı sen aç.");
  fail = true;

  await act(async () => {
    await screen.getByTestId("listings-list").props.refreshControl.props.onRefresh();
  });

  expect(await screen.findByText(/İlanlar güncellenemedi/)).toBeOnTheScreen();
  expect(screen.getAllByRole("button", { name: "İlan ver" })).toHaveLength(1);
});

test("ilan açamayan hesaba boş listede İlan ver önerilmez (#464)", async () => {
  serve(() => ok([]), ["club_representative"]);
  await renderScreen();

  expect(await screen.findByRole("header", { name: "Henüz ilan yok" })).toBeOnTheScreen();
  await act(async () => {});
  expect(screen.queryByText("İlan ver")).toBeNull();
  expect(screen.queryByText("Maç, oyun ya da buluşma için ilk ilanı sen aç.")).toBeNull();
});

test("ilk sayfa yüklenemezse mesaj ve tekrar dene gösterir", async () => {
  let fail = true;
  serve(() => (fail ? SERVER_ERROR : ok([MATCH])));
  await renderScreen();

  expect(await screen.findByText("İlanlar alınamadı.")).toBeOnTheScreen();
  expect(screen.queryByText("Henüz ilan yok")).toBeNull();
  fail = false;
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByText("Halı saha maçı")).toBeOnTheScreen();
});

test("liste sonuna gelince sonraki sayfayı cursor ile ister", async () => {
  serve((query) => (query.cursor === "c2" ? ok([CANCELLED]) : ok([MATCH, CHESS], "c2")));
  await renderScreen();
  await screen.findByText("Halı saha maçı");

  await act(async () => {
    screen.getByTestId("listings-list").props.onEndReached();
  });

  expect(await screen.findByText("Kampüs yürüyüşü")).toBeOnTheScreen();
  expect(listingsCalls()).toContainEqual({ limit: 20, cursor: "c2" });
});

test("sonraki sayfa yüklenemezse altta tekrar dene çıkar ve aynı cursor'ı ister", async () => {
  let failNext = true;
  serve((query) => {
    if (query.cursor === "c2") return failNext ? SERVER_ERROR : ok([CANCELLED]);
    return ok([MATCH], "c2");
  });
  await renderScreen();
  await screen.findByText("Halı saha maçı");

  await act(async () => {
    screen.getByTestId("listings-list").props.onEndReached();
  });
  const retry = await screen.findByRole("button", { name: "Daha fazla ilanı yeniden yükle" });
  // Yan boşluğu liste verir; düğme de verirse kartlardan dar kalır.
  const style = StyleSheet.flatten(retry.props.style);
  expect(style.margin ?? style.marginHorizontal ?? 0).toBe(0);
  expect(screen.getByText("Halı saha maçı")).toBeOnTheScreen();

  failNext = false;
  await fireEvent.press(retry);

  expect(await screen.findByText("Kampüs yürüyüşü")).toBeOnTheScreen();
  expect(listingsCalls().filter((query) => query.cursor === "c2")).toHaveLength(2);
});

test("sonraki sayfa hatasının nedeni de gösterilir (geçersiz cursor)", async () => {
  serve((query) => {
    if (query.cursor === "c2") {
      return {
        error: { error: { code: "INVALID_CURSOR", message: "Invalid cursor.", details: {} } },
        response: { status: 400 },
      };
    }
    return ok([MATCH], "c2");
  });
  await renderScreen();
  await screen.findByText("Halı saha maçı");

  await act(async () => {
    screen.getByTestId("listings-list").props.onEndReached();
  });

  expect(
    await screen.findByText("İlanlar güncellenemedi. Sayfa bilgisi geçersizleşti. Listeyi yenileyin."),
  ).toBeOnTheScreen();
});

test("aşağı çekince liste yenilenir", async () => {
  let items = [MATCH];
  serve(() => ok(items));
  await renderScreen();
  await screen.findByText("Halı saha maçı");

  items = [MATCH, CHESS];
  await act(async () => {
    await screen.getByTestId("listings-list").props.onRefresh();
  });

  expect(await screen.findByText("Satranç turnuvası")).toBeOnTheScreen();
});

test("ilana dokununca detayına, + (İlan ver) düğmesiyle oluşturma ekranına gider", async () => {
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByText("Halı saha maçı"));
  expect(screen).toHavePathname("/listings/1");
  expect(screen.getByText("detay ekranı")).toBeOnTheScreen();

  await act(async () => {
    router.back();
  });
  await fireEvent.press(await screen.findByRole("button", { name: "İlan ver" }));
  expect(screen).toHavePathname("/listings/new");
});
