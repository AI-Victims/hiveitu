/* @vitest-environment jsdom */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  DISMISS,
  ME,
  QUEUE,
  QUEUE_UNCHECKED,
  REMOVE,
  UNCHECKED,
  type Options,
  fail,
  ok,
  page,
  queueItem,
  renderModeration,
  routeApi,
  signIn,
  signOut,
  uncheckedItem,
  user,
  takeUnexpected,
} from "../testUtils";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn() },
}));

afterEach(() => {
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const FORBIDDEN_TEXT = "Bu sayfa yalnızca moderatörler ve yöneticiler içindir.";

function calls(mock: unknown, path: string): Options[] {
  return (vi.mocked(mock as () => void).mock.calls as unknown[][])
    .filter(([p]) => p === path)
    .map(([, options]) => (options ?? {}) as Options);
}

function setup({
  me = ok(user(["student", "community_moderator"])),
  queue = () => page([queueItem()]) as unknown,
  unchecked = () => page([uncheckedItem()]) as unknown,
}: {
  me?: unknown;
  queue?: (options: Options) => unknown;
  unchecked?: (options: Options) => unknown;
} = {}) {
  routeApi(api.GET, { [ME]: () => me, [QUEUE]: queue, [UNCHECKED]: unchecked });
  return renderModeration();
}

const card = (name: string) => screen.findByRole("article", { name });

describe("moderation queue list", () => {
  it("lists open items with type label, report count, reasons and AI reason", async () => {
    setup();
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getByText("Yorum")).toBeTruthy();
    expect(within(item).getByText("Şu anki yorum metni")).toBeTruthy();
    expect(within(item).getByText("2 bildirim")).toBeTruthy();
    expect(within(item).getByText(/Hakaret içeriyor/)).toBeTruthy();
    expect(within(item).getByText(/Kişisel saldırı/)).toBeTruthy();
    expect(within(item).getByText(/Ayşe Yılmaz/)).toBeTruthy();
    expect(within(item).getByText(/0\.91/)).toBeTruthy();
    expect(within(item).getByText(/Taciz/)).toBeTruthy();
    expect(within(item).getByText(/Kişiye yönelik aşağılayıcı ifade\./)).toBeTruthy();
    expect(calls(api.GET, QUEUE)[0]?.params?.query?.state).toBe("open");
  });

  it("shows each type label", async () => {
    setup({
      queue: () =>
        page([
          queueItem({ id: 1, item_type: "thread" }),
          queueItem({ id: 2, item_type: "answer" }),
          queueItem({ id: 3, item_type: "listing", community_id: null }),
        ]),
    });
    expect(await card("Başlık (kayıt 1)")).toBeTruthy();
    expect(screen.getByRole("article", { name: "Asistan cevabı (kayıt 2)" })).toBeTruthy();
    expect(screen.getByRole("article", { name: "İlan (kayıt 3)" })).toBeTruthy();
  });

  it("shows a reported text separately when it differs from the current text", async () => {
    setup({
      queue: () =>
        page([
          queueItem({
            current_text: "Düzenlenmiş masum metin",
            reported_texts: [{ content_version: 1, text: "Asıl kötü metin" }],
          }),
        ]),
    });
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getByText("Düzenlenmiş masum metin")).toBeTruthy();
    expect(within(item).getByText("Asıl kötü metin")).toBeTruthy();
    expect(within(item).getByText(/Bildirilen metin \(sürüm 1\)/)).toBeTruthy();
  });

  it("shows the AI-flagged version even when the latest version is clean", async () => {
    setup({
      queue: () =>
        page([
          queueItem({
            report_count: 0,
            reports: [],
            current_text: "Düzenlenmiş temiz metin",
            reported_texts: [{ content_version: 2, text: "Düzenlenmiş temiz metin" }],
            ai_score: 0.05,
            ai_category: "none",
            ai_reason: "Sorun görünmüyor.",
            ai_flags: [
              {
                content_version: 1,
                text: "İşaretlenen kötü metin",
                score: 0.93,
                category: "harassment",
                reason: "Doğrudan hakaret var.",
                flagged_at: "2026-12-09T09:00:00Z",
              },
            ],
          }),
        ]),
    });
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getByText("İşaretlenen kötü metin")).toBeTruthy();
    expect(within(item).getByText(/AI işaretledi \(sürüm 1\)/)).toBeTruthy();
    expect(within(item).getByText(/0\.93/)).toBeTruthy();
    expect(within(item).getByText(/Taciz/)).toBeTruthy();
    expect(within(item).getByText(/Doğrudan hakaret var\./)).toBeTruthy();
    expect(within(item).getByText("Düzenlenmiş temiz metin")).toBeTruthy();
    expect(within(item).getByText(/0\.05/)).toBeTruthy();
  });

  it("shows a flagged text once when it equals the current text", async () => {
    setup({
      queue: () =>
        page([
          queueItem({
            report_count: 0,
            reports: [],
            ai_flags: [
              {
                content_version: 1,
                text: "Şu anki yorum metni",
                score: 0.88,
                category: "spam",
                reason: "Reklam içeriyor.",
                flagged_at: "2026-12-09T09:00:00Z",
              },
            ],
          }),
        ]),
    });
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getAllByText("Şu anki yorum metni")).toHaveLength(1);
    expect(within(item).getByText(/AI işaretledi \(sürüm 1\)/)).toBeTruthy();
    expect(within(item).getByText(/Reklam içeriyor\./)).toBeTruthy();
  });

  it("explains an item that only the AI flagged", async () => {
    setup({ queue: () => page([queueItem({ report_count: 0, reports: [] })]) });
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getByText(/Bildirim yok/)).toBeTruthy();
  });

  it("filters by state and drops the state for 'Tümü'", async () => {
    setup();
    await card("Yorum (kayıt 11)");
    fireEvent.click(screen.getByRole("button", { name: "Kaldırılan" }));
    await waitFor(() => expect(calls(api.GET, QUEUE).at(-1)?.params?.query?.state).toBe("removed"));
    fireEvent.click(screen.getByRole("button", { name: "Tümü" }));
    await waitFor(() => {
      const query = calls(api.GET, QUEUE).at(-1)?.params?.query ?? {};
      expect(calls(api.GET, QUEUE).length).toBe(3);
      expect("state" in query).toBe(false);
    });
  });

  it("loads the next page with the cursor", async () => {
    setup({
      queue: ({ params }) =>
        params?.query?.cursor === "c2"
          ? page([queueItem({ id: 12, item_type: "thread" })])
          : page([queueItem()], "c2"),
    });
    await card("Yorum (kayıt 11)");
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
    expect(await card("Başlık (kayıt 12)")).toBeTruthy();
    expect(screen.getByRole("article", { name: "Yorum (kayıt 11)" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("shows the removed text, who removed it and no decision buttons on a removed item", async () => {
    setup({
      queue: () =>
        page([
          queueItem({
            state: "removed",
            current_text: null,
            removed_text: "Kaldırılan kötü yorum",
            removed_by: { id: 8, full_name: "Zeynep Moderatör" },
            removed_at: "2026-12-12T09:00:00Z",
          }),
        ]),
    });
    const item = await card("Yorum (kayıt 11)");
    expect(within(item).getByText("Kaldırılan kötü yorum")).toBeTruthy();
    expect(within(item).getByText(/Zeynep Moderatör/)).toBeTruthy();
    expect(within(item).queryByRole("button", { name: "Kaldır" })).toBeNull();
    expect(within(item).queryByRole("button", { name: "Reddet" })).toBeNull();
  });
});

describe("moderation decisions", () => {
  it("removes after confirmation, without a body, then refreshes the list", async () => {
    setup();
    routeApi(api.POST, { [REMOVE]: () => ok(queueItem({ state: "removed" })) });
    const item = await card("Yorum (kayıt 11)");
    const before = calls(api.GET, QUEUE).length;
    fireEvent.click(within(item).getByRole("button", { name: "Kaldır" }));
    const dialog = screen.getByRole("dialog");
    expect(calls(api.POST, REMOVE)).toHaveLength(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaldır" }));
    await waitFor(() => expect(calls(api.POST, REMOVE)).toHaveLength(1));
    const sent = calls(api.POST, REMOVE)[0];
    if (!sent) throw new Error("istek yok");
    expect(sent.params?.path).toEqual({ moderation_item_id: 11 });
    expect(sent.body).toBeUndefined();
    expect(await screen.findByText("İçerik kaldırıldı.")).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, QUEUE).length).toBeGreaterThan(before));
  });

  it("sends nothing when the removal is cancelled", async () => {
    setup();
    const item = await card("Yorum (kayıt 11)");
    fireEvent.click(within(item).getByRole("button", { name: "Kaldır" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("dismisses with the right endpoint and refreshes the list", async () => {
    setup();
    routeApi(api.POST, { [DISMISS]: () => ok(queueItem({ state: "dismissed" })) });
    const item = await card("Yorum (kayıt 11)");
    const before = calls(api.GET, QUEUE).length;
    fireEvent.click(within(item).getByRole("button", { name: "Reddet" }));
    await waitFor(() => expect(calls(api.POST, DISMISS)).toHaveLength(1));
    expect(calls(api.POST, DISMISS)[0]?.params?.path).toEqual({ moderation_item_id: 11 });
    expect(calls(api.POST, DISMISS)[0]?.body).toBeUndefined();
    expect(await screen.findByText("Bildirim reddedildi.")).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, QUEUE).length).toBeGreaterThan(before));
  });

  it("clears the feedback message when the state filter changes", async () => {
    setup();
    routeApi(api.POST, { [DISMISS]: () => ok(queueItem({ state: "dismissed" })) });
    const item = await card("Yorum (kayıt 11)");
    fireEvent.click(within(item).getByRole("button", { name: "Reddet" }));
    expect(await screen.findByText("Bildirim reddedildi.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reddedilen" }));
    await waitFor(() => expect(screen.queryByText("Bildirim reddedildi.")).toBeNull());
  });

  it("locks only the card being decided while the request is pending", async () => {
    setup({ queue: () => page([queueItem({ id: 11 }), queueItem({ id: 12 })]) });
    routeApi(api.POST, { [DISMISS]: () => new Promise(() => {}) });
    const first = await card("Yorum (kayıt 11)");
    const second = await card("Yorum (kayıt 12)");
    fireEvent.click(within(first).getByRole("button", { name: "Reddet" }));
    await waitFor(() => expect(within(first).getByRole("button", { name: "Reddet" })).toHaveProperty("disabled", true));
    expect(within(first).getByRole("button", { name: "Kaldır" })).toHaveProperty("disabled", true);
    expect(within(second).getByRole("button", { name: "Reddet" })).toHaveProperty("disabled", false);
    expect(within(second).getByRole("button", { name: "Kaldır" })).toHaveProperty("disabled", false);
  });

  it("explains that a moderator cannot decide on their own content", async () => {
    setup();
    routeApi(api.POST, { [DISMISS]: () => fail(403, "CANNOT_MODERATE_OWN_ITEM") });
    const item = await card("Yorum (kayıt 11)");
    fireEvent.click(within(item).getByRole("button", { name: "Reddet" }));
    expect(await screen.findByText(/Kendi içeriğiniz hakkında karar veremezsiniz/)).toBeTruthy();
  });

  it("shows a Turkish message for 409 and refreshes the list", async () => {
    setup();
    routeApi(api.POST, { [DISMISS]: () => fail(409, "ITEM_REMOVED") });
    const item = await card("Yorum (kayıt 11)");
    const before = calls(api.GET, QUEUE).length;
    fireEvent.click(within(item).getByRole("button", { name: "Reddet" }));
    expect(await screen.findByText(/Bu içerik zaten kaldırılmış/)).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, QUEUE).length).toBeGreaterThan(before));
  });

  it("shows a Turkish message for 404 and refreshes the list", async () => {
    setup();
    routeApi(api.POST, { [REMOVE]: () => fail(404, "MODERATION_ITEM_NOT_FOUND") });
    const item = await card("Yorum (kayıt 11)");
    const before = calls(api.GET, QUEUE).length;
    fireEvent.click(within(item).getByRole("button", { name: "Kaldır" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Kaldır" }));
    expect(await screen.findByText(/Moderasyon kaydı bulunamadı/)).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, QUEUE).length).toBeGreaterThan(before));
  });
});

describe("moderation access", () => {
  it("tells a user without a moderator role that the page is not for them", async () => {
    setup({ me: ok(user(["student"])) });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
    expect(calls(api.GET, QUEUE)).toHaveLength(0);
  });

  it("shows the same message when the server answers 403", async () => {
    setup({ queue: () => fail(403, "FORBIDDEN") });
    expect(await screen.findByText(FORBIDDEN_TEXT)).toBeTruthy();
  });

  it("lets an admin in", async () => {
    setup({ me: ok(user(["admin"])) });
    expect(await card("Yorum (kayıt 11)")).toBeTruthy();
  });

  it("asks a signed-out visitor to sign in without calling the API", async () => {
    signOut();
    setup();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});

describe("unchecked items", () => {
  async function openTab() {
    setup();
    await card("Yorum (kayıt 11)");
    fireEvent.click(screen.getByRole("tab", { name: "Kontrol edilemeyenler" }));
    return card("Başlık (kontrol 77)");
  }

  it("lists unchecked items", async () => {
    const item = await openTab();
    expect(within(item).getByText("Kontrol edilemeyen başlık")).toBeTruthy();
    expect(within(item).getByText(/2 geçersiz AI yanıtı/)).toBeTruthy();
  });

  it("queues an item with the right endpoint and refreshes the lists", async () => {
    routeApi(api.POST, { [QUEUE_UNCHECKED]: () => ok(queueItem({ report_count: 0, reports: [] })) });
    const item = await openTab();
    const before = calls(api.GET, UNCHECKED).length;
    fireEvent.click(within(item).getByRole("button", { name: "Kuyruğa al" }));
    await waitFor(() => expect(calls(api.POST, QUEUE_UNCHECKED)).toHaveLength(1));
    expect(calls(api.POST, QUEUE_UNCHECKED)[0]?.params?.path).toEqual({ check_id: 77 });
    expect(await screen.findByText("İçerik kuyruğa alındı.")).toBeTruthy();
    await waitFor(() => expect(calls(api.GET, UNCHECKED).length).toBeGreaterThan(before));
  });

  it("shows a Turkish message when the check finished meanwhile", async () => {
    routeApi(api.POST, { [QUEUE_UNCHECKED]: () => fail(409, "CHECK_NOT_UNCHECKED") });
    const item = await openTab();
    fireEvent.click(within(item).getByRole("button", { name: "Kuyruğa al" }));
    expect(await screen.findByText(/artık kontrol edilmiş/)).toBeTruthy();
  });
});
