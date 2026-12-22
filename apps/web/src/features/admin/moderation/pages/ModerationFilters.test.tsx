/* @vitest-environment jsdom */
/** #422: kuyruğun sıralaması, filtreleri ve hatırlanan seçim. */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../../app/api";
import {
  DISMISS,
  ME,
  QUEUE,
  type Options,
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

const STORAGE_KEY = "hiveitu.moderation.filters";
const CARD = "Yorum (kayıt 11)";

afterEach(() => {
  vi.restoreAllMocks();
  cleanup();
  signOut();
  expect(takeUnexpected()).toEqual([]);
});
beforeEach(() => {
  vi.clearAllMocks();
  signIn();
});

type Query = Record<string, unknown>;

function queries(): Query[] {
  return (vi.mocked(api.GET as unknown as () => void).mock.calls as unknown[][])
    .filter(([path]) => path === QUEUE)
    .map(([, options]) => (options as Options).params?.query ?? {});
}

async function open(queue: (options: Options) => unknown = () => page([queueItem()])) {
  routeApi(api.GET, { [ME]: () => ok(user(["community_moderator"])), [QUEUE]: queue });
  renderModeration();
  await waitFor(() => expect(queries().length).toBeGreaterThan(0));
  await waitFor(() => expect(screen.queryByLabelText("Yükleniyor")).toBeNull());
}

const filtersButton = () => screen.getByRole("button", { name: /^Filtreler( \(\d+\))?$/ });
const openFilters = () => fireEvent.click(filtersButton());

function choose(label: string, option: string) {
  const select = screen.getByRole("combobox", { name: label });
  const { value } = within(select).getByRole<HTMLOptionElement>("option", { name: option });
  fireEvent.change(select, { target: { value } });
}

const lastQuery = (expected: Query) => waitFor(() => expect(queries().at(-1)).toEqual(expected));
const stored = () => JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "null") as Query | null;

describe("sorting and filters", () => {
  it("sends only the open state when nothing is chosen", async () => {
    await open();
    expect(queries()).toEqual([{ limit: 20, state: "open" }]);
    expect(filtersButton().getAttribute("aria-expanded")).toBe("false");
    expect(filtersButton().textContent).toBe("Filtreler");
    expect(screen.queryByRole("button", { name: "Filtreleri temizle" })).toBeNull();
  });

  it("sends each choice and counts the active filters", async () => {
    await open();
    choose("Sırala", "En çok yeni bildirim");
    await lastQuery({ limit: 20, state: "open", sort: "reports" });
    expect(filtersButton().textContent).toBe("Filtreler");

    openFilters();
    expect(filtersButton().getAttribute("aria-expanded")).toBe("true");
    choose("Tür", "İlan");
    choose("Kaynak", "AI'ın işaretledikleri");
    choose("En az yeni bildirim", "3+");
    choose("En az AI puanı", "0,75+");
    fireEvent.click(screen.getByRole("checkbox", { name: "Yeniden bildirilenler" }));

    await lastQuery({
      limit: 20,
      state: "open",
      sort: "reports",
      item_type: "listing",
      source: "ai",
      min_reports: 3,
      min_ai_score: 0.75,
      reopened: true,
    });
    expect(filtersButton().textContent).toBe("Filtreler (5)");
  });

  it("starts again from the first page when a choice changes", async () => {
    await open(({ params }) =>
      params?.query?.cursor ? page([queueItem({ id: 12 })]) : page([queueItem()], "c2"),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
    await screen.findByRole("article", { name: "Yorum (kayıt 12)" });

    choose("Sırala", "En yüksek AI puanı");

    await lastQuery({ limit: 20, state: "open", sort: "ai_score" });
    await waitFor(() => expect(screen.queryByRole("article", { name: "Yorum (kayıt 12)" })).toBeNull());
  });

  it("clears every filter from the closed panel but keeps the sort and the state", async () => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ sort: "reports", source: "ai", minReports: 5 }));
    await open();
    fireEvent.click(screen.getByRole("button", { name: "Kaldırılan" }));
    await lastQuery({ limit: 20, state: "removed", sort: "reports", source: "ai", min_reports: 5 });
    expect(filtersButton().getAttribute("aria-expanded")).toBe("false");
    expect(filtersButton().textContent).toBe("Filtreler (2)");

    fireEvent.click(screen.getByRole("button", { name: "Filtreleri temizle" }));

    await lastQuery({ limit: 20, state: "removed", sort: "reports" });
    expect(filtersButton().textContent).toBe("Filtreler");
    expect(screen.queryByRole("button", { name: "Filtreleri temizle" })).toBeNull();
  });

  it("filters by the community on the card and removes that filter", async () => {
    await open();
    fireEvent.click(await screen.findByRole("button", { name: "Topluluk no: 7" }));
    await lastQuery({ limit: 20, state: "open", community_id: 7 });
    expect(filtersButton().textContent).toBe("Filtreler (1)");

    fireEvent.click(await screen.findByRole("button", { name: "Topluluk no: 7 filtresini kaldır" }));
    await lastQuery({ limit: 20, state: "open" });
  });

  it("clears the feedback message when a filter changes", async () => {
    await open();
    routeApi(api.POST, { [DISMISS]: () => ok(queueItem({ state: "dismissed" })) });
    fireEvent.click(within(screen.getByRole("article", { name: CARD })).getByRole("button", { name: "Reddet" }));
    await screen.findByText("Bildirim reddedildi.");
    choose("Sırala", "En yüksek AI puanı");
    await waitFor(() => expect(screen.queryByText("Bildirim reddedildi.")).toBeNull());
  });

  it("explains an empty list differently when a filter is active", async () => {
    await open(() => page([]));
    expect(screen.getByText("Bu filtrede öğe yok.")).toBeTruthy();
    openFilters();
    choose("Kaynak", "Bildirilenler");
    expect(
      await screen.findByText(
        "Seçtiğiniz filtrelere uyan öğe yok. Filtreleri değiştirebilir ya da temizleyebilirsiniz.",
      ),
    ).toBeTruthy();
  });
});

describe("filters that cannot match the chosen state", () => {
  const minReports = () => screen.getByRole<HTMLSelectElement>("combobox", { name: "En az yeni bildirim" });
  const reopened = () => screen.getByRole<HTMLInputElement>("checkbox", { name: "Yeniden bildirilenler" });
  const state = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
  const NO_NEW_REPORTS = "Reddedilen öğelerde yeni bildirim olmaz.";
  const ONLY_OPEN = "Yalnızca açık öğelerde kullanılabilir.";

  beforeEach(() => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ source: "ai", minReports: 3, reopened: true }));
  });

  it("turns both off for dismissed items and applies them again afterwards", async () => {
    await open();
    openFilters();
    await lastQuery({ limit: 20, state: "open", source: "ai", min_reports: 3, reopened: true });
    expect([minReports().disabled, reopened().disabled]).toEqual([false, false]);
    expect(screen.queryByText(NO_NEW_REPORTS)).toBeNull();
    expect(screen.queryByText(ONLY_OPEN)).toBeNull();

    state("Reddedilen");
    await lastQuery({ limit: 20, state: "dismissed", source: "ai" });
    expect([minReports().disabled, reopened().disabled]).toEqual([true, true]);
    expect(filtersButton().textContent).toBe("Filtreler (1)");
    expect(screen.getByText(NO_NEW_REPORTS)).toBeTruthy();
    expect(screen.getByText(ONLY_OPEN)).toBeTruthy();

    state("Açık");
    await waitFor(() => expect(filtersButton().textContent).toBe("Filtreler (3)"));
    expect([minReports().value, reopened().checked]).toEqual(["3", true]);
    state("Tümü");
    await lastQuery({ limit: 20, source: "ai", min_reports: 3, reopened: true });
  });

  it("turns only the reopened filter off for removed items", async () => {
    await open();
    openFilters();
    state("Kaldırılan");
    await lastQuery({ limit: 20, state: "removed", source: "ai", min_reports: 3 });
    expect([minReports().disabled, reopened().disabled]).toEqual([false, true]);
    expect(filtersButton().textContent).toBe("Filtreler (2)");
    expect(screen.queryByText(NO_NEW_REPORTS)).toBeNull();
    expect(screen.getByText(ONLY_OPEN)).toBeTruthy();
  });

  it("keeps the unused choice when another filter changes meanwhile", async () => {
    await open();
    openFilters();
    state("Reddedilen");
    choose("Kaynak", "Bildirilenler");
    await lastQuery({ limit: 20, state: "dismissed", source: "reported" });
    expect(stored()).toMatchObject({ source: "reported", minReports: 3, reopened: true });
    state("Açık");
    await lastQuery({ limit: 20, state: "open", source: "reported", min_reports: 3, reopened: true });
  });

  it("does not blame an unused filter for an empty list", async () => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ minReports: 3, reopened: true }));
    await open(() => page([]));
    state("Reddedilen");
    expect(await screen.findByText("Bu filtrede öğe yok.")).toBeTruthy();
    expect(filtersButton().textContent).toBe("Filtreler");
    expect(screen.queryByRole("button", { name: "Filtreleri temizle" })).toBeNull();
  });
});

describe("remembered choice", () => {
  it("is restored on the next visit, without the community and the state", async () => {
    await open();
    choose("Sırala", "En çok yeni bildirim");
    openFilters();
    choose("En az AI puanı", "0,90+");
    fireEvent.click(await screen.findByRole("button", { name: "Topluluk no: 7" }));
    fireEvent.click(screen.getByRole("button", { name: "Tümü" }));
    await lastQuery({ limit: 20, sort: "reports", min_ai_score: 0.9, community_id: 7 });
    expect(Object.keys(stored() ?? {})).not.toContain("communityId");
    cleanup();

    await open();
    await lastQuery({ limit: 20, state: "open", sort: "reports", min_ai_score: 0.9 });
  });

  it.each([
    ["broken JSON", "{bozuk"],
    ["null", "null"],
    ["a list", "[1]"],
    ["text", '"reports"'],
    [
      "unknown values",
      JSON.stringify({ sort: "oldest", itemType: "user", source: 1, minReports: 4, minAiScore: "0.5", reopened: "evet" }),
    ],
    ["a community", JSON.stringify({ communityId: 9 })],
  ])("ignores %s", async (_, value) => {
    window.localStorage.setItem(STORAGE_KEY, value);
    await open();
    expect(queries()).toEqual([{ limit: 20, state: "open" }]);
  });

  it("keeps the valid fields of a partly invalid value", async () => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ sort: "oldest", itemType: "thread", minReports: 4 }));
    await open();
    expect(queries()).toEqual([{ limit: 20, state: "open", item_type: "thread" }]);
  });

  it("works when the browser storage is blocked", async () => {
    const { getItem, setItem } = Storage.prototype;
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(function (this: Storage, key) {
      if (key === STORAGE_KEY) throw new DOMException("kapalı", "SecurityError");
      return getItem.call(this, key);
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
      if (key === STORAGE_KEY) throw new DOMException("dolu", "QuotaExceededError");
      setItem.call(this, key, value);
    });
    await open();
    choose("Sırala", "En yüksek AI puanı");
    await lastQuery({ limit: 20, state: "open", sort: "ai_score" });
  });
});

describe("new reports on the card", () => {
  const text = async (overrides: Parameters<typeof queueItem>[0]) => {
    await open(() => page([queueItem(overrides)]));
    return within(await screen.findByRole("article", { name: CARD }));
  };
  const DISMISSED_AT = "2026-12-12T11:30:00Z";

  it("shows how many reports came after the dismissal and when that was", async () => {
    const card = await text({ report_count: 6, new_report_count: 1, dismissed_at: DISMISSED_AT });
    expect(card.getByText("6 bildirim · 1 yeni")).toBeTruthy();
    expect(card.getByText(/^Son reddetme: 12 Ara 2026/)).toBeTruthy();
  });

  it("says that nothing is new when the AI reopened the item", async () => {
    const card = await text({ report_count: 5, new_report_count: 0, dismissed_at: DISMISSED_AT });
    expect(card.getByText("5 bildirim · yeni bildirim yok")).toBeTruthy();
  });

  it("counts the first report after a dismissal without reports as new", async () => {
    const card = await text({ report_count: 1, new_report_count: 1, dismissed_at: DISMISSED_AT });
    expect(card.getByText("1 bildirim · 1 yeni")).toBeTruthy();
  });

  it("shows only the total for an item that was never dismissed", async () => {
    const card = await text({ report_count: 2, new_report_count: 2 });
    expect(card.getByText("2 bildirim")).toBeTruthy();
    expect(card.queryByText(/Son reddetme/)).toBeNull();
  });

  it("shows the time on a dismissed item, without a new count", async () => {
    const card = await text({ state: "dismissed", report_count: 5, new_report_count: 0, dismissed_at: DISMISSED_AT });
    expect(card.getByText("5 bildirim")).toBeTruthy();
    expect(card.getByText(/^Son reddetme: 12 Ara 2026/)).toBeTruthy();
  });

  it("shows the count without a time when the time is unknown", async () => {
    const card = await text({ report_count: 6, new_report_count: 1, dismissed_at: null });
    expect(card.getByText("6 bildirim · 1 yeni")).toBeTruthy();
    expect(card.queryByText(/Son reddetme/)).toBeNull();
  });
});
