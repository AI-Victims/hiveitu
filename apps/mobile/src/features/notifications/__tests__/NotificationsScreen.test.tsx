import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import type { ReactNode } from "react";

import type { Notification } from "../api";
import NotificationsScreen from "../screens/NotificationsScreen";

type Result = { data?: unknown; error?: unknown; response: { status: number } };

const mockClient = { GET: jest.fn(), POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

function ok(data?: unknown, status = 200): Result {
  return { data, response: { status } };
}

function fail(status: number, code: string, message: string): Result {
  return { error: { error: { code, message, details: {} } }, response: { status } };
}

function notification(id: number, overrides: Partial<Notification> = {}): Notification {
  return {
    id,
    event_type: "listing_joined",
    target_type: "listing",
    target_id: 100 + id,
    target_title: `İlan ${id}`,
    actor: { id: 7, full_name: "Ayşe Yılmaz" },
    is_read: false,
    created_at: "2026-12-17T09:05:00Z",
    ...overrides,
  };
}

/** Sunucu durumu: sayfalar cursor'a göre, okunmamış sayısı listeden hesaplanır. */
function serve(pages: Record<string, { items: Notification[]; next_cursor: string | null }>) {
  const all = () => Object.values(pages).flatMap((p) => p.items);
  mockClient.GET.mockImplementation(async (path: string, init?: { params?: { query?: { cursor?: string } } }) => {
    if (path === "/api/v1/notifications/unread-count") {
      return ok({ count: all().filter((n) => !n.is_read).length });
    }
    if (path === "/api/v1/notifications") {
      const cursor = init?.params?.query?.cursor ?? "first";
      return ok(pages[cursor]);
    }
    throw new Error(`beklenmeyen GET ${path}`);
  });
  mockClient.POST.mockImplementation(async (path: string, init?: { params?: { path?: { notification_id?: number } } }) => {
    if (path === "/api/v1/notifications/read-all") {
      for (const n of all()) n.is_read = true;
      return ok(undefined, 204);
    }
    if (path === "/api/v1/notifications/{notification_id}/read") {
      const n = all().find((x) => x.id === init?.params?.path?.notification_id);
      if (n) n.is_read = true;
      return ok(undefined, 204);
    }
    throw new Error(`beklenmeyen POST ${path}`);
  });
}

async function renderScreen() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: 0 } },
  });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderRouter({ index: NotificationsScreen }, { initialUrl: "/", wrapper });
}

beforeEach(() => {
  jest.clearAllMocks();
});

test("bildirimleri metinleriyle listeler, okunmamışları ve sayısını gösterir", async () => {
  serve({
    first: {
      items: [notification(2), notification(1, { is_read: true, event_type: "listing_left" })],
      next_cursor: null,
    },
  });
  await renderScreen();

  expect(await screen.findByText('Ayşe Yılmaz "İlan 2" ilanınıza katıldı.')).toBeOnTheScreen();
  expect(screen.getByText('Ayşe Yılmaz "İlan 1" ilanınızdan ayrıldı.')).toBeOnTheScreen();
  expect(screen.getByRole("header", { name: "Bildirimler" })).toBeOnTheScreen();
  expect(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 1 okunmamış" }),
  ).toBeOnTheScreen();
  // Okunmamış olan dokunulabilir bir düğme; okunmuş olan değil.
  expect(screen.getByRole("button", { name: /İlan 2.*Okunmadı/ })).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: /İlan 1/ })).toBeNull();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/notifications", {
    params: { query: { limit: 20 } },
  });
});

test("bildirim yoksa boş durum metni görünür ve tümünü okundu düğmesi pasiftir", async () => {
  serve({ first: { items: [], next_cursor: null } });
  await renderScreen();

  expect(await screen.findByText("Henüz bildiriminiz yok.")).toBeOnTheScreen();
  const button = await screen.findByRole("button", { name: "Tümünü okundu işaretle, 0 okunmamış" });
  expect(button).toBeDisabled();
});

test("yükleme hatasında sunucunun mesajı ve tekrar dene düğmesi görünür", async () => {
  serve({ first: { items: [notification(1)], next_cursor: null } });
  mockClient.GET.mockImplementationOnce(async () =>
    fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
  );
  await renderScreen();

  expect(await screen.findByText("Beklenmeyen bir hata oluştu.")).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  expect(await screen.findByText('Ayşe Yılmaz "İlan 1" ilanınıza katıldı.')).toBeOnTheScreen();
});

test("ağ hatasında bağlantı mesajı görünür", async () => {
  serve({ first: { items: [], next_cursor: null } });
  mockClient.GET.mockImplementation(async () => {
    throw new TypeError("Network request failed");
  });
  await renderScreen();

  expect(
    await screen.findByText("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin."),
  ).toBeOnTheScreen();
});

test("okunmamış bildirime dokununca okundu işaretlenir ve sayı güncellenir", async () => {
  serve({ first: { items: [notification(2), notification(1)], next_cursor: null } });
  await renderScreen();

  await fireEvent.press(await screen.findByRole("button", { name: /İlan 2.*Okunmadı/ }));

  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/notifications/{notification_id}/read", {
    params: { path: { notification_id: 2 } },
  });
  await waitFor(() => expect(screen.queryByRole("button", { name: /İlan 2/ })).toBeNull());
  expect(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 1 okunmamış" }),
  ).toBeOnTheScreen();
});

test("tümünü okundu işaretle hepsini okundu yapar ve düğme pasifleşir", async () => {
  serve({ first: { items: [notification(2), notification(1)], next_cursor: null } });
  await renderScreen();

  await fireEvent.press(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 2 okunmamış" }),
  );

  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/notifications/read-all");
  const button = await screen.findByRole("button", { name: "Tümünü okundu işaretle, 0 okunmamış" });
  expect(button).toBeDisabled();
  expect(screen.queryByRole("button", { name: /Okunmadı/ })).toBeNull();
});

test("okundu işaretleme başarısız olursa hata mesajı görünür", async () => {
  serve({ first: { items: [notification(1)], next_cursor: null } });
  await renderScreen();
  mockClient.POST.mockImplementationOnce(async () =>
    fail(404, "NOTIFICATION_NOT_FOUND", "Bildirim bulunamadı."),
  );

  await fireEvent.press(await screen.findByRole("button", { name: /İlan 1.*Okunmadı/ }));

  expect(await screen.findByText("Bildirim bulunamadı.")).toBeOnTheScreen();
});

test("listenin sonuna gelince sonraki sayfa cursor ile yüklenir", async () => {
  serve({
    first: { items: [notification(3)], next_cursor: "c-2" },
    "c-2": { items: [notification(2, { is_read: true })], next_cursor: null },
  });
  await renderScreen();
  await screen.findByText('Ayşe Yılmaz "İlan 3" ilanınıza katıldı.');

  await act(async () => {
    screen.getByTestId("notifications-list").props.onEndReached();
  });

  expect(await screen.findByText('Ayşe Yılmaz "İlan 2" ilanınıza katıldı.')).toBeOnTheScreen();
  expect(mockClient.GET).toHaveBeenCalledWith("/api/v1/notifications", {
    params: { query: { limit: 20, cursor: "c-2" } },
  });
});

test("son sayfadayken listenin sonu yeni istek atmaz", async () => {
  serve({ first: { items: [notification(1)], next_cursor: null } });
  await renderScreen();
  await screen.findByText('Ayşe Yılmaz "İlan 1" ilanınıza katıldı.');
  const before = mockClient.GET.mock.calls.filter(([p]) => p === "/api/v1/notifications").length;

  await act(async () => {
    screen.getByTestId("notifications-list").props.onEndReached();
  });

  const after = mockClient.GET.mock.calls.filter(([p]) => p === "/api/v1/notifications").length;
  expect(after).toBe(before);
});

test("aşağı çekince liste ve okunmamış sayısı yeniden yüklenir", async () => {
  const pages = { first: { items: [notification(1)], next_cursor: null } };
  serve(pages);
  await renderScreen();
  await screen.findByText('Ayşe Yılmaz "İlan 1" ilanınıza katıldı.');

  pages.first.items.unshift(notification(5));
  await act(async () => {
    await screen.getByTestId("notifications-list").props.onRefresh();
  });

  expect(await screen.findByText('Ayşe Yılmaz "İlan 5" ilanınıza katıldı.')).toBeOnTheScreen();
  expect(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 2 okunmamış" }),
  ).toBeOnTheScreen();
});

test("okundu işaretleme hatası, ardından tümünü okundu başarılı olunca kalkar (#293 inceleme 2)", async () => {
  serve({ first: { items: [notification(2), notification(1)], next_cursor: null } });
  await renderScreen();
  mockClient.POST.mockImplementationOnce(async () =>
    fail(404, "NOTIFICATION_NOT_FOUND", "Bildirim bulunamadı."),
  );
  await fireEvent.press(await screen.findByRole("button", { name: /İlan 2.*Okunmadı/ }));
  expect(await screen.findByText("Bildirim bulunamadı.")).toBeOnTheScreen();

  await fireEvent.press(
    screen.getByRole("button", { name: "Tümünü okundu işaretle, 2 okunmamış" }),
  );

  expect(
    await screen.findByRole("button", { name: "Tümünü okundu işaretle, 0 okunmamış" }),
  ).toBeOnTheScreen();
  expect(screen.queryByText("Bildirim bulunamadı.")).toBeNull();
});

test("liste görünürken yenileme başarısız olursa mesaj çıkar, liste kalır (#293 inceleme 3)", async () => {
  serve({ first: { items: [notification(1)], next_cursor: null } });
  await renderScreen();
  await screen.findByText('Ayşe Yılmaz "İlan 1" ilanınıza katıldı.');

  mockClient.GET.mockImplementation(async (path: string) =>
    path === "/api/v1/notifications/unread-count"
      ? ok({ count: 1 })
      : fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu."),
  );
  await act(async () => {
    await screen.getByTestId("notifications-list").props.onRefresh();
  });

  expect(await screen.findByRole("alert")).toHaveTextContent(/Beklenmeyen bir hata oluştu\./);
  expect(screen.getByText('Ayşe Yılmaz "İlan 1" ilanınıza katıldı.')).toBeOnTheScreen();
});

test("okunmamış sayısı alınamazsa listedeki okunmamışlarla tümünü okundu çalışır (#293 inceleme 5)", async () => {
  serve({ first: { items: [notification(2, { is_read: true }), notification(1)], next_cursor: null } });
  const base = mockClient.GET.getMockImplementation()!;
  mockClient.GET.mockImplementation(async (path: string, init?: unknown) =>
    path === "/api/v1/notifications/unread-count"
      ? fail(500, "INTERNAL_ERROR", "Beklenmeyen bir hata oluştu.")
      : base(path, init),
  );
  await renderScreen();

  const button = await screen.findByRole("button", { name: "Tümünü okundu işaretle, 1 okunmamış" });
  expect(button).toBeEnabled();
  await fireEvent.press(button);

  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/notifications/read-all");
});
