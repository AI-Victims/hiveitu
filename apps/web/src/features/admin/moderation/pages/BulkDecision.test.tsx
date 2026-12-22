/* @vitest-environment jsdom */
/** #422: ekrana yüklenmiş açık öğelerde toplu karar. */
import { onlineManager } from "@tanstack/react-query";
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  DISMISS,
  ME,
  QUEUE,
  REMOVE,
  type Options,
  fail,
  ok,
  page,
  queueItem,
  renderModeration,
  routeApi,
  signIn,
  signOut,
  takeUnexpected,
  user,
} from "../testUtils";

vi.mock("../../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn() },
}));

afterEach(() => {
  cleanup();
  onlineManager.setOnline(true);
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

const ALL = "Görünenlerin hepsini seç";
const OPEN = [11, 12, 13].map((id) => queueItem({ id }));

const sent = () =>
  (vi.mocked(api.POST as unknown as () => void).mock.calls as unknown[][]).map(([path, options]) => [
    path,
    (options as Options).params?.path?.moderation_item_id,
  ]);
const listCalls = () =>
  (vi.mocked(api.GET as unknown as () => void).mock.calls as unknown[][]).filter(([path]) => path === QUEUE).length;

async function open(queue: (options: Options) => unknown = () => page(OPEN)) {
  routeApi(api.GET, { [ME]: () => ok(user(["community_moderator"])), [QUEUE]: queue });
  renderModeration();
  await screen.findAllByRole("article");
}

const box = (id: number) => screen.getByRole<HTMLInputElement>("checkbox", { name: `Yorum (kayıt ${id}) seç` });
const all = () => screen.getByRole<HTMLInputElement>("checkbox", { name: ALL });
const bar = () => within(screen.getByRole("group", { name: "Toplu karar" }));
const press = (name: string) => fireEvent.click(bar().getByRole("button", { name }));
const confirm = (name: string) => fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name }));

describe("bulk decision", () => {
  it("removes the chosen items one after another and refreshes the list once", async () => {
    await open();
    let running = 0;
    let most = 0;
    const slow = async () => {
      most = Math.max(most, ++running);
      await new Promise((resolve) => setTimeout(resolve, 5));
      running -= 1;
      return ok(queueItem({ state: "removed" }));
    };
    routeApi(api.POST, { [REMOVE]: slow });
    expect(bar().queryByRole("button", { name: "Kaldır" })).toBeNull();
    fireEvent.click(box(13));
    fireEvent.click(box(11));
    expect(bar().getByText("2 öğe seçildi")).toBeTruthy();
    const before = listCalls();

    press("Kaldır");
    expect(within(screen.getByRole("dialog")).getByText("2 içerik kaldırılsın mı?")).toBeTruthy();
    expect(sent()).toEqual([]);
    confirm("Kaldır");

    expect(await screen.findByText("2 içerik kaldırıldı.")).toBeTruthy();
    expect(sent()).toEqual([
      [REMOVE, 11],
      [REMOVE, 13],
    ]);
    expect(most).toBe(1);
    await waitFor(() => expect(listCalls()).toBe(before + 1));
    expect([box(11).checked, box(13).checked]).toEqual([false, false]);
  });

  it("dismisses every loaded item, but not the ones that are not loaded", async () => {
    await open(() => page(OPEN, "c2"));
    routeApi(api.POST, { [DISMISS]: () => ok(queueItem({ state: "dismissed" })) });
    fireEvent.click(all());
    press("Reddet");
    expect(within(screen.getByRole("dialog")).getByText("3 öğenin bildirimleri reddedilsin mi?")).toBeTruthy();
    confirm("Reddet");
    expect(await screen.findByText("3 öğe reddedildi.")).toBeTruthy();
    expect(sent()).toEqual([11, 12, 13].map((id) => [DISMISS, id]));
  });

  it("goes on after a failure and keeps only the failed items selected", async () => {
    await open();
    routeApi(api.POST, {
      [DISMISS]: ({ params }) =>
        params?.path?.moderation_item_id === 11
          ? fail(403, "CANNOT_MODERATE_OWN_ITEM")
          : ok(queueItem({ state: "dismissed" })),
    });
    fireEvent.click(all());
    press("Reddet");
    confirm("Reddet");

    expect(await screen.findByText(/^2 öğe reddedildi, 1 öğede işlem yapılamadı\./)).toBeTruthy();
    expect(screen.getByText(/Kendi içeriğiniz hakkında karar veremezsiniz/)).toBeTruthy();
    expect(sent()).toHaveLength(3);
    expect([box(11).checked, box(12).checked, box(13).checked]).toEqual([true, false, false]);
    expect(bar().getByText("1 öğe seçildi")).toBeTruthy();
  });

  it("sends nothing when it is cancelled and keeps the selection", async () => {
    await open();
    fireEvent.click(box(12));
    press("Kaldır");
    confirm("Vazgeç");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(sent()).toEqual([]);
    expect(box(12).checked).toBe(true);
  });

  it("offers only open items", async () => {
    await open(() => page([queueItem({ id: 11 }), queueItem({ id: 12, state: "dismissed" }), queueItem({ id: 13, state: "removed" })]));
    fireEvent.click(all());
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    expect(bar().getByText("1 öğe seçildi")).toBeTruthy();
    fireEvent.click(all());
    expect(box(11).checked).toBe(false);
  });

  it("is hidden when no open item is loaded", async () => {
    await open(() => page([queueItem({ state: "dismissed" })]));
    expect(screen.queryByRole("group", { name: "Toplu karar" })).toBeNull();
  });

  it("forgets the selection when the state or a filter changes, even after coming back", async () => {
    await open();
    fireEvent.click(box(11));
    fireEvent.click(screen.getByRole("button", { name: "Tümü" }));
    await waitFor(() => expect(box(11).checked).toBe(false));
    fireEvent.click(screen.getByRole("button", { name: "Açık" }));
    await waitFor(() => expect(box(11).checked).toBe(false));

    fireEvent.click(box(11));
    fireEvent.change(screen.getByRole("combobox", { name: "Sırala" }), { target: { value: "reports" } });
    await screen.findAllByRole("article");
    expect(box(11).checked).toBe(false);
  });

  it("locks every choice and shows the progress while it runs", async () => {
    window.localStorage.setItem("hiveitu.moderation.filters", JSON.stringify({ source: "ai" }));
    await open(() => page(OPEN, "c2"));
    fireEvent.click(screen.getByRole("button", { name: "Filtreler (1)" }));
    fireEvent.click(screen.getAllByRole("button", { name: "Topluluk no: 7" })[0] as HTMLElement);
    await screen.findAllByRole("article");
    const answers: ((value: unknown) => void)[] = [];
    routeApi(api.POST, { [REMOVE]: () => new Promise((resolve) => answers.push(resolve)) });
    fireEvent.click(box(11));
    fireEvent.click(box(12));
    press("Kaldır");
    confirm("Kaldır");
    await waitFor(() => expect(answers).toHaveLength(1));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    expect(bar().getByText("İşleniyor: 0 / 2")).toBeTruthy();
    const locked = [
      ...screen.getAllByRole("tab"),
      ...screen.getAllByRole("checkbox"),
      ...screen.getAllByRole("combobox"),
      ...screen.getAllByRole("article").flatMap((card) => within(card).getAllByRole("button")),
      ...["Açık", "Kaldırılan", "Reddedilen", "Tümü", "Filtreler (2)", "Filtreleri temizle"].map((name) =>
        screen.getByRole("button", { name }),
      ),
      screen.getByRole("button", { name: "Topluluk no: 7 filtresini kaldır" }),
    ];
    const enabled = () => locked.filter((element) => !(element as HTMLButtonElement).disabled);
    expect(enabled().map((element) => element.textContent)).toEqual([]);

    answers[0]?.(ok(queueItem({ state: "removed" })));
    expect(await bar().findByText("İşleniyor: 1 / 2")).toBeTruthy();
    await waitFor(() => expect(answers).toHaveLength(2));
    answers[1]?.(ok(queueItem({ state: "removed" })));
    expect(await screen.findByText("2 içerik kaldırıldı.")).toBeTruthy();
    expect(screen.queryByText(/İşleniyor/)).toBeNull();
    await waitFor(() => expect(screen.getByRole("tab", { name: "Kuyruk" })).toHaveProperty("disabled", false));
    expect(box(11).disabled).toBe(false);
  });

  it("clears the selection with one button", async () => {
    await open();
    expect(bar().queryByRole("button", { name: "Seçimi temizle" })).toBeNull();
    fireEvent.click(all());
    press("Seçimi temizle");
    expect([11, 12, 13].map((id) => box(id).checked)).toEqual([false, false, false]);
    expect(bar().queryByText(/seçildi/)).toBeNull();
  });

  it("does not select the items loaded afterwards", async () => {
    await open(({ params }) => (params?.query?.cursor ? page([queueItem({ id: 14 })]) : page(OPEN, "c2")));
    fireEvent.click(all());
    expect(all().checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));
    await screen.findByRole("article", { name: "Yorum (kayıt 14)" });
    expect(box(14).checked).toBe(false);
    expect([all().checked, all().dataset.indeterminate]).toEqual([false, "true"]);
    expect(bar().getByText("3 öğe seçildi")).toBeTruthy();
  });

  it("warns that a removal is final and that the authors are told", async () => {
    await open();
    fireEvent.click(all());
    press("Kaldır");
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByText(/yazarlarına bildirim gidecek/)).toBeTruthy();
    expect(dialog.getByText(/Bu işlem geri alınamaz/)).toBeTruthy();
  });

  it.each([
    ["the network fails", () => Promise.reject(new TypeError("Failed to fetch")), /Sunucuya ulaşılamadı/],
    ["the session ends", () => fail(401, "SESSION_EXPIRED", "Oturumunuz sona erdi."), /Oturumunuz sona erdi/],
  ])("stops when %s and keeps the rest selected", async (_, failure, reason) => {
    await open();
    routeApi(api.POST, {
      [DISMISS]: ({ params }) =>
        params?.path?.moderation_item_id === 11 ? ok(queueItem({ state: "dismissed" })) : failure(),
    });
    fireEvent.click(all());
    press("Reddet");
    confirm("Reddet");

    expect(await screen.findByText(/^1 öğe reddedildi, 1 öğede işlem yapılamadı, 1 öğe denenmedi\./)).toBeTruthy();
    expect(screen.getByText(reason)).toBeTruthy();
    expect(sent().map(([, id]) => id)).toEqual([11, 12]);
    expect([box(11).checked, box(12).checked, box(13).checked]).toEqual([false, true, true]);
  });

  it("does not hang when the browser is offline", async () => {
    await open();
    routeApi(api.POST, { [DISMISS]: () => Promise.reject(new TypeError("Failed to fetch")) });
    fireEvent.click(all());
    onlineManager.setOnline(false);
    press("Reddet");
    confirm("Reddet");
    expect(await screen.findByText(/^1 öğede işlem yapılamadı, 2 öğe denenmedi\./)).toBeTruthy();
    await waitFor(() => expect(box(13).disabled).toBe(false));
    expect(bar().getByText("3 öğe seçildi")).toBeTruthy();
  });

  it("drops an item from the selection when a refresh drops it from the list", async () => {
    let items = OPEN;
    await open(() => page(items));
    routeApi(api.POST, { [DISMISS]: () => ok(queueItem({ state: "dismissed" })) });
    const dismissCard = (id: number) =>
      fireEvent.click(
        within(screen.getByRole("article", { name: `Yorum (kayıt ${id})` })).getByRole("button", { name: "Reddet" }),
      );
    fireEvent.click(box(11));
    fireEvent.click(box(12));
    items = OPEN.filter((item) => item.id !== 11);
    dismissCard(11);
    expect(await bar().findByText("1 öğe seçildi")).toBeTruthy();

    // Yeni bir bildirimle geri gelirse yeniden seçili olmaz.
    items = OPEN;
    await waitFor(() => expect(box(13).disabled).toBe(false));
    dismissCard(13);
    await screen.findByRole("article", { name: "Yorum (kayıt 11)" });
    expect(box(11).checked).toBe(false);
    expect(bar().getByText("1 öğe seçildi")).toBeTruthy();
  });
});
