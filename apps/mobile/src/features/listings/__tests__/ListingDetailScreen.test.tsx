import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import type { ReactNode } from "react";
import { Alert, type AlertButton } from "react-native";

import type { Listing } from "../api";
import ListingDetailScreen from "../screens/ListingDetailScreen";

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

type Result = { data?: unknown; error?: unknown; response: { status: number } };

const DETAIL = "/api/v1/listings/{listing_id}";
const JOIN = "/api/v1/listings/{listing_id}/join";
const LEAVE = "/api/v1/listings/{listing_id}/leave";
const CANCEL = "/api/v1/listings/{listing_id}/cancel";

function at(day: number, hour: number): string {
  return new Date(2026, 11, day, hour, 0).toISOString();
}

function listing(overrides: Partial<Listing> = {}): Listing {
  return {
    id: 1,
    category: "sport",
    title: "Halı saha maçı",
    description: "Krampon getirin.",
    place: "Stadyum yanı halı saha",
    starts_at: at(20, 18),
    capacity: 9,
    participant_count: 3,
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

function ok(data: unknown): Result {
  return { data, response: { status: 200 } };
}

function fail(status: number, code: string, message = "Sunucu mesajı"): Result {
  return { error: { error: { code, message, details: {} } }, response: { status } };
}

/** Detay her istekte `current`'ı döner; testler mutation'dan sonra onu değiştirir. */
let current: Listing;

function serve(post: (path: string) => Result = () => ok(current)) {
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === DETAIL) return ok(current);
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.POST.mockImplementation(async (path: string) => post(path));
}

function detailCalls(): number {
  return mockClient.GET.mock.calls.filter(([path]) => path === DETAIL).length;
}

let queryClient: QueryClient;

async function renderScreen(initialUrl = "/listings/1") {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderRouter({ "listings/[id]": ListingDetailScreen }, { initialUrl, wrapper });
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.useFakeTimers({ now: new Date(2026, 11, 18, 9, 30), advanceTimers: true });
  current = listing();
});

afterEach(() => {
  queryClient.clear();
  jest.useRealTimers();
  jest.restoreAllMocks();
});

test("ilanın ayrıntılarını gösterir ve detayı id ile ister", async () => {
  serve();
  await renderScreen();

  expect(await screen.findByText("Halı saha maçı")).toBeOnTheScreen();
  expect(screen.getByText("Krampon getirin.")).toBeOnTheScreen();
  expect(screen.getByText("Stadyum yanı halı saha")).toBeOnTheScreen();
  expect(screen.getByText("20 Aralık Pazar 18:00")).toBeOnTheScreen();
  expect(screen.getByText("3/9 kişi")).toBeOnTheScreen();
  expect(screen.getByText("Açan: Ayşe Yılmaz")).toBeOnTheScreen();
  expect(screen.getByText("Spor")).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith(DETAIL, { params: { path: { listing_id: 1 } } });
});

test("ayrıntının üstünde kategorinin görseli var ve ekran okuyucudan gizli", async () => {
  serve();
  await renderScreen();

  await screen.findByText("Halı saha maçı");
  expect(screen.getByTestId("listing-image-sport", { includeHiddenElements: true })).toBeOnTheScreen();
  expect(screen.queryByTestId("listing-image-sport")).toBeNull();
});

test("kaldırılmış ilanda görsel yok", async () => {
  current = listing({ is_removed: true, title: "", description: "", place: "" });
  serve();
  await renderScreen();

  expect(await screen.findByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeOnTheScreen();
  expect(screen.queryByTestId(/^listing-image-/, { includeHiddenElements: true })).toBeNull();
});

test("katıl isteği gönderir; sonra ayrıl düğmesi ve katılımcılar görünür", async () => {
  serve((path) => {
    if (path === JOIN) {
      current = listing({
        is_participant: true,
        participant_count: 4,
        participants: [{ id: 9, full_name: "Can Demir" }],
      });
      return ok(current);
    }
    throw new Error(`beklenmeyen POST ${path}`);
  });
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlana katıl" }));

  expect(mockClient.POST).toHaveBeenCalledWith(JOIN, { params: { path: { listing_id: 1 } } });
  expect(await screen.findByRole("button", { name: "İlandan ayrıl" })).toBeOnTheScreen();
  expect(screen.getByText("4/9 kişi")).toBeOnTheScreen();
  expect(screen.getByText("Can Demir")).toBeOnTheScreen();
  expect(screen.getByText("Katıldın")).toBeOnTheScreen();
});

test("ayrıl isteği gönderir ve katıl düğmesine döner", async () => {
  current = listing({ is_participant: true, participants: [{ id: 9, full_name: "Can Demir" }] });
  serve((path) => {
    if (path === LEAVE) {
      current = listing({ is_participant: false, participant_count: 2 });
      return ok(current);
    }
    throw new Error(`beklenmeyen POST ${path}`);
  });
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlandan ayrıl" }));

  expect(mockClient.POST).toHaveBeenCalledWith(LEAVE, { params: { path: { listing_id: 1 } } });
  expect(await screen.findByRole("button", { name: "İlana katıl" })).toBeOnTheScreen();
  expect(screen.getByText("2/9 kişi")).toBeOnTheScreen();
});

test.each([
  ["LISTING_FULL", 409, "İlanın kapasitesi doldu."],
  ["CANNOT_JOIN_OWN_LISTING", 409, "Kendi ilanınıza katılamazsınız."],
  ["LISTING_STARTED", 409, "İlanın başlangıç zamanı geçti."],
  ["LISTING_CANCELLED", 409, "Bu ilan iptal edildi."],
  ["ITEM_REMOVED", 409, "Bu ilan bir moderatör tarafından kaldırıldı."],
])("katılırken %s gelirse Türkçe mesaj gösterir ve detayı yeniler", async (code, status, message) => {
  serve(() => fail(status, code));
  await renderScreen();
  await screen.findByText("Halı saha maçı");
  const before = detailCalls();

  await fireEvent.press(screen.getByRole("button", { name: "İlana katıl" }));

  expect(await screen.findByText(message)).toBeOnTheScreen();
  await waitFor(() => expect(detailCalls()).toBeGreaterThan(before));
});

test("ağ hatasında bağlantı mesajı gösterir", async () => {
  mockClient.GET.mockImplementation(async () => ok(current));
  mockClient.POST.mockRejectedValue(new TypeError("Network request failed"));
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlana katıl" }));

  expect(
    await screen.findByText("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin."),
  ).toBeOnTheScreen();
});

test("dolu ilanda katılma düğmesi pasif", async () => {
  current = listing({ participant_count: 9 });
  serve();
  await renderScreen();

  expect(await screen.findByRole("button", { name: "İlan dolu" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
});

test("başlamış ilanda katıl ya da ayrıl yok, açıklama var", async () => {
  current = listing({ starts_at: at(18, 9), is_participant: true });
  serve();
  await renderScreen();

  expect(await screen.findByText("İlanın başlangıç zamanı geçti.")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
  expect(screen.queryByRole("button", { name: "İlandan ayrıl" })).toBeNull();
});

test("iptal edilmiş ilanda katılınamaz ama katılımcı ayrılabilir", async () => {
  current = listing({ status: "cancelled", is_participant: true });
  serve();
  await renderScreen();

  expect(await screen.findByText("Bu ilan iptal edildi.")).toBeOnTheScreen();
  expect(screen.getByRole("button", { name: "İlandan ayrıl" })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
});

test("iptal edilmiş ilanda katılımcı olmayan için düğme yok", async () => {
  current = listing({ status: "cancelled" });
  serve();
  await renderScreen();

  expect(await screen.findByText("Bu ilan iptal edildi.")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
  expect(screen.queryByRole("button", { name: "İlan dolu" })).toBeNull();
});

function removed(overrides: Partial<Listing> = {}): Listing {
  return listing({ is_removed: true, title: "", description: "", place: "", ...overrides });
}

test("kaldırılmış ilanın içeriği ve katılımcıları gösterilmez", async () => {
  current = removed({ is_participant: true, participants: [{ id: 5, full_name: "Mehmet Kaya" }] });
  serve();
  await renderScreen();

  expect(await screen.findByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
  expect(screen.queryByText("Halı saha maçı")).toBeNull();
  expect(screen.queryByText("Mehmet Kaya")).toBeNull();
});

test("kaldırılmış ilandan katılımcı ayrılabilir; ayrılınca düğme kalkar (API ve web ile aynı)", async () => {
  current = removed({ is_participant: true, participants: [{ id: 5, full_name: "Mehmet Kaya" }] });
  serve((path) => {
    if (path === LEAVE) {
      current = removed({ is_participant: false, participant_count: 2, participants: null });
      return ok(current);
    }
    throw new Error(`beklenmeyen POST ${path}`);
  });
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlandan ayrıl" }));

  expect(mockClient.POST).toHaveBeenCalledWith(LEAVE, { params: { path: { listing_id: 1 } } });
  await waitFor(() => expect(screen.queryByRole("button", { name: "İlandan ayrıl" })).toBeNull());
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
  expect(screen.getByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeOnTheScreen();
});

test("kaldırılmış ilanda katılımcı olmayana ve açan kişiye düğme yok", async () => {
  current = removed();
  serve();
  const view = await renderScreen();

  expect(await screen.findByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeOnTheScreen();
  expect(screen.queryByRole("button")).toBeNull();

  current = removed({ can_manage: true, participants: [] });
  await act(async () => {
    await queryClient.invalidateQueries();
  });
  await waitFor(() => expect(mockClient.GET).toHaveBeenCalledTimes(2));
  expect(screen.queryByRole("button", { name: "İlanı iptal et" })).toBeNull();
  expect(screen.queryByRole("button", { name: "İlandan ayrıl" })).toBeNull();
  view.unmount();
});

test("başlamış kaldırılmış ilanda ayrılma düğmesi yok", async () => {
  current = removed({ is_participant: true, starts_at: at(18, 9) });
  serve();
  await renderScreen();

  expect(await screen.findByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlandan ayrıl" })).toBeNull();
});

test("açan kişi katılamaz; onaylarsa ilanı iptal eder", async () => {
  current = listing({ can_manage: true, participants: [] });
  const alert = jest.spyOn(Alert, "alert");
  serve((path) => {
    if (path === CANCEL) {
      current = listing({ can_manage: true, status: "cancelled", participants: [] });
      return ok(current);
    }
    throw new Error(`beklenmeyen POST ${path}`);
  });
  await renderScreen();

  expect(await screen.findByText("Senin ilanın")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
  expect(screen.getByText("Henüz katılımcı yok.")).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole("button", { name: "İlanı iptal et" }));
  expect(alert).toHaveBeenCalledTimes(1);
  // API'de iptali geri alan bir yol yok ve katılımcılara bildirim gider.
  expect(alert.mock.calls[0]?.[1]).toBe(
    "İlan iptal edilince kimse katılamaz ve katılımcılara bildirim gider. Bu işlem geri alınamaz.",
  );
  const buttons = alert.mock.calls[0]?.[2] as AlertButton[];
  const confirm = buttons.find((button) => button.style === "destructive");
  await confirm?.onPress?.();

  expect(mockClient.POST).toHaveBeenCalledWith(CANCEL, { params: { path: { listing_id: 1 } } });
  expect(await screen.findByText("Bu ilan iptal edildi.")).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "İlanı iptal et" })).toBeNull();
});

test("iptal onayından vazgeçilirse istek gönderilmez", async () => {
  current = listing({ can_manage: true, participants: [] });
  const alert = jest.spyOn(Alert, "alert");
  serve();
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: "İlanı iptal et" }));
  const buttons = alert.mock.calls[0]?.[2] as AlertButton[];
  buttons.find((button) => button.style === "cancel")?.onPress?.();

  expect(mockClient.POST).not.toHaveBeenCalled();
});

test("aşağı çekince detay yenilenir", async () => {
  serve();
  await renderScreen();
  await screen.findByText("Halı saha maçı");
  current = listing({ participant_count: 5 });

  await act(async () => {
    await screen.getByTestId("listing-detail").props.refreshControl.props.onRefresh();
  });

  expect(await screen.findByText("5/9 kişi")).toBeOnTheScreen();
  expect(detailCalls()).toBe(2);
});

test("geçersiz id'de istek atmadan bulunamadı der", async () => {
  serve();
  await renderScreen("/listings/abc");

  expect(await screen.findByText("İlan bulunamadı.")).toBeOnTheScreen();
  expect(mockClient.GET).not.toHaveBeenCalled();
});

test("aynı karede iki dokunuş tek katılım isteği gönderir", async () => {
  serve();
  let resolve: (value: Result) => void = () => undefined;
  mockClient.POST.mockReturnValue(new Promise<Result>((done) => (resolve = done)));
  await renderScreen();

  const join = await screen.findByRole("button", { name: "İlana katıl" });
  await act(async () => {
    void fireEvent.press(join);
    void fireEvent.press(join);
  });

  expect(mockClient.POST).toHaveBeenCalledTimes(1);
  await act(async () => resolve(ok(listing({ is_participant: true }))));
});

test("ilan bulunamazsa mesaj gösterir", async () => {
  mockClient.GET.mockResolvedValue(fail(404, "LISTING_NOT_FOUND"));
  await renderScreen();

  expect(await screen.findByText("İlan bulunamadı.")).toBeOnTheScreen();
  // Silinmiş ilan tekrar denemekle gelmez.
  expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull();
});

test("detay yüklenemezse tekrar dene sunar", async () => {
  let broken = true;
  mockClient.GET.mockImplementation(async () =>
    broken ? fail(500, "INTERNAL", "İlan alınamadı.") : ok(current),
  );
  await renderScreen();

  expect(await screen.findByText("İlan alınamadı.")).toBeOnTheScreen();
  broken = false;
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByText("Halı saha maçı")).toBeOnTheScreen();
});
