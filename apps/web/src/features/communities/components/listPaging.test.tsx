/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { CommunityPage } from "../pages/CommunityPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const COMMUNITY = "/api/v1/communities/{community_id}";
type Kind = "announcements" | "threads";
const KINDS: Kind[] = ["announcements", "threads"];
const SECTION: Record<Kind, string> = { announcements: "Duyurular", threads: "Tartışma Başlıkları" };
const MORE = /^Daha fazla yükle/;

type Item = { id: number; title: string; is_pinned: boolean };
type ListOptions = { params: { query: { cursor?: string; limit?: number } } };

const ok = (data: unknown) => ({ data, response: { status: 200, ok: true } as Response });

const makeItem = (id: number, is_pinned = false): Item & Record<string, unknown> => ({
  id,
  community_id: 7,
  title: `Öğe ${id}`,
  body: "Metin",
  author: { id: 2, full_name: "Mert Yazar" },
  created_at: "2026-12-10T10:00:00Z",
  last_activity_at: "2026-12-10T10:00:00Z",
  comment_count: 0,
  is_removed: false,
  is_pinned,
});

/** Sunucudaki sıra. İmleç, sayfadaki son öğenin `id`'sidir. */
let items: Item[];
let failNext: boolean;
let requests: (string | undefined)[];

function setup(kind: Kind) {
  requests = [];
  failNext = false;
  vi.mocked(api.GET).mockImplementation((async (path: string, options: ListOptions) => {
    if (path === COMMUNITY) {
      return ok({
        id: 7, course_id: 42, code: "BLG 101E", name: "Giriş", member_count: 2, is_member: false, can_moderate: true,
      });
    }
    if (path !== `${COMMUNITY}/${kind}`) return ok({ items: [], next_cursor: null });
    const { cursor, limit = 20 } = options.params.query;
    requests.push(cursor);
    if (failNext) {
      failNext = false;
      return { error: { error: { code: "X", message: "Hata", details: {} } }, response: { status: 400, ok: false } };
    }
    const start = cursor === undefined ? 0 : items.findIndex((item) => String(item.id) === cursor) + 1;
    const page = items.slice(start, start + limit);
    return ok({ items: page, next_cursor: start + limit < items.length ? String(page.at(-1)!.id) : null });
  }) as never);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <MemoryRouter initialEntries={["/communities/7"]}>
        <Routes>
          <Route path="/communities/:communityId" element={<CommunityPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const down = (from: number, to: number) => Array.from({ length: from - to + 1 }, (_, i) => from - i);
const section = (kind: Kind) => screen.getByRole("region", { name: SECTION[kind] });
const shown = (kind: Kind) =>
  within(section(kind))
    .queryAllByText(/^Öğe \d+/)
    .map((node) => Number(/\d+/.exec(node.textContent ?? "")![0]));
const more = (kind: Kind) => within(section(kind)).queryByRole("button", { name: MORE }) as HTMLButtonElement | null;
async function loadMore(kind: Kind) {
  await waitFor(() => expect(more(kind)?.disabled).toBe(false));
  fireEvent.click(more(kind)!);
}

beforeEach(() => {
  vi.resetAllMocks();
  items = [makeItem(200, true), ...down(119, 1).map((id) => makeItem(id))];
});

afterEach(() => {
  cleanup();
});

describe.each(KINDS)("sayfalama: %s", (kind) => {
  it("loads everything past 50, keeps the pinned item first, then hides the button", async () => {
    setup(kind);
    await screen.findByText(/^Öğe 119/);
    expect(shown(kind)).toEqual([200, ...down(119, 71)]);
    await loadMore(kind);
    await waitFor(() => expect(shown(kind)).toEqual([200, ...down(119, 21)]));
    await loadMore(kind);
    await waitFor(() => expect(shown(kind)).toEqual([200, ...down(119, 1)]));
    expect(more(kind)).toBeNull();
    expect(requests).toEqual([undefined, "71", "21"]);
  });

  it("shows an item once, at its newer place, when it moved to a later page", async () => {
    setup(kind);
    await screen.findByText(/^Öğe 119/);
    // Başka bir moderatör sabitlemeyi kaldırdı: öğe 60'ın altına indi.
    items = [...down(119, 60).map((id) => makeItem(id)), makeItem(200), ...down(59, 1).map((id) => makeItem(id))];
    await loadMore(kind);
    await waitFor(() => expect(shown(kind)).toContain(59));
    expect(shown(kind).filter((id) => id === 200)).toHaveLength(1);
    expect(shown(kind).slice(0, 1)).toEqual([119]);
    expect(within(section(kind)).queryByText("Sabitlendi")).toBeNull();
  });

  it("reloads every loaded page after pinning", async () => {
    setup(kind);
    await screen.findByText(/^Öğe 119/);
    await loadMore(kind);
    await screen.findByText(/^Öğe 30/);
    vi.mocked(api.PUT).mockImplementation((async () => {
      items = [makeItem(30, true), ...items.filter((item) => item.id !== 30)];
      return { response: { status: 204, ok: true } };
    }) as never);

    fireEvent.click(screen.getByRole("button", { name: "Sabitle: Öğe 30" }));
    await waitFor(() => expect(shown(kind).slice(0, 3)).toEqual([30, 200, 119]));
    expect(shown(kind)).toHaveLength(100);
    expect(new Set(shown(kind)).size).toBe(100);
  });

  it("keeps the list when the next page fails, and tries that page again", async () => {
    setup(kind);
    await screen.findByText(/^Öğe 119/);
    failNext = true;
    await loadMore(kind);
    const retry = await within(section(kind)).findByRole("button", { name: "Tekrar dene" });
    expect(shown(kind)).toHaveLength(50);
    fireEvent.click(retry);
    await waitFor(() => expect(shown(kind)).toHaveLength(100));
    expect(requests).toEqual([undefined, "71", "71"]);
    expect(within(section(kind)).queryByRole("button", { name: "Tekrar dene" })).toBeNull();
  });
});

describe("yeni öğe", () => {
  it("shows a new announcement below the pinned one and keeps the loaded pages", async () => {
    setup("announcements");
    await screen.findByText(/^Öğe 119/);
    await loadMore("announcements");
    await waitFor(() => expect(shown("announcements")).toHaveLength(100));
    vi.mocked(api.POST).mockImplementation((async () => {
      const created = makeItem(300);
      items = [items[0]!, created, ...items.slice(1)];
      return ok(created);
    }) as never);

    fireEvent.click(screen.getByRole("button", { name: "Duyuru yayımla" }));
    fireEvent.change(screen.getByLabelText(/Duyuru başlığı/), { target: { value: "Öğe 300" } });
    fireEvent.change(screen.getByLabelText(/Duyuru metni/), { target: { value: "Metin" } });
    fireEvent.click(screen.getByRole("button", { name: "Yayımla" }));

    await waitFor(() => expect(shown("announcements").slice(0, 3)).toEqual([200, 300, 119]));
    expect(shown("announcements")).toHaveLength(100);
  });
});
