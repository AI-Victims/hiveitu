/* @vitest-environment jsdom */
/** #422: ekrana yüklenmiş açık öğelerde toplu karar. */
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

  it("does not select failed items in a view opened meanwhile", async () => {
    await open();
    let answer: (value: unknown) => void = () => {};
    routeApi(api.POST, { [REMOVE]: () => new Promise((resolve) => (answer = resolve)) });
    fireEvent.click(box(11));
    press("Kaldır");
    confirm("Kaldır");
    await waitFor(() => expect(box(12).disabled).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: "Tümü" }));
    await screen.findAllByRole("article");
    answer(fail(500, "INTERNAL"));
    expect(await screen.findByText(/^1 öğede işlem yapılamadı\./)).toBeTruthy();
    expect(box(11).checked).toBe(false);
  });
});
