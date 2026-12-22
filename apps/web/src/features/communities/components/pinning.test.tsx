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
const LIST = {
  announcements: `${COMMUNITY}/announcements`,
  threads: `${COMMUNITY}/threads`,
} as const;
const PIN = {
  announcements: { path: `${COMMUNITY}/announcements/{announcement_id}/pin`, param: "announcement_id" },
  threads: { path: `${COMMUNITY}/threads/{thread_id}/pin`, param: "thread_id" },
} as const;
type Kind = keyof typeof LIST;
const KINDS: Kind[] = ["announcements", "threads"];

const ok = (data: unknown) => ({ data, response: { status: 200, ok: true } as Response });
const noContent = () => ({ response: { status: 204, ok: true } as Response });
const fail = (status: number, code: string, message = "Sunucu mesajı") => ({
  error: { error: { code, message, details: {} } },
  response: { status, ok: false } as Response,
});

function item(kind: Kind, id: number, title: string, overrides: Record<string, unknown> = {}) {
  const common = {
    id,
    community_id: 7,
    title,
    body: "Metin",
    author: { id: 2, full_name: "Mert Yazar" },
    created_at: "2026-12-10T10:00:00Z",
    is_pinned: false,
  };
  return kind === "announcements"
    ? { ...common, ...overrides }
    : {
        ...common,
        last_activity_at: "2026-12-10T10:00:00Z",
        comment_count: 0,
        is_removed: false,
        ...overrides,
      };
}

const MODERATOR = { is_member: false, can_moderate: true };
const MEMBER = { is_member: true, can_moderate: false };

/** `items` her GET'te yeniden okunur: testler işlemden sonra listeyi değiştirebilir. */
function setup(
  community: () => { is_member: boolean; can_moderate: boolean },
  items: Partial<Record<Kind, () => unknown[]>>,
) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === COMMUNITY) {
      return ok({
        id: 7,
        course_id: 42,
        code: "BLG 101E",
        name: "Giriş",
        member_count: 2,
        ...community(),
      });
    }
    for (const kind of KINDS) {
      if (path === LIST[kind]) return ok({ items: items[kind]?.() ?? [], next_cursor: null });
    }
    throw new Error(`Beklenmeyen GET ${path}`);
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

const reads = (path: string) =>
  (vi.mocked(api.GET).mock.calls as unknown[][]).filter(([called]) => called === path).length;

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  cleanup();
});

describe.each(KINDS)("sabitleme: %s", (kind) => {
  it("pins without a confirmation and reloads the list", async () => {
    let pinned = false;
    setup(() => MODERATOR, { [kind]: () => [item(kind, 5, "Ana Tartışma", { is_pinned: pinned })] });
    vi.mocked(api.PUT).mockImplementation((async () => {
      pinned = true;
      return noContent();
    }) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Ana Tartışma" }));

    expect(await screen.findByRole("button", { name: "Sabitlemeyi kaldır: Ana Tartışma" })).toBeTruthy();
    expect(screen.getByText("Sabitlendi")).toBeTruthy();
    expect(vi.mocked(api.PUT)).toHaveBeenCalledWith(PIN[kind].path, {
      params: { path: { community_id: 7, [PIN[kind].param]: 5 } },
    });
  });

  it("unpins and reloads the list", async () => {
    let pinned = true;
    setup(() => MODERATOR, { [kind]: () => [item(kind, 5, "Ana Tartışma", { is_pinned: pinned })] });
    vi.mocked(api.DELETE).mockImplementation((async () => {
      pinned = false;
      return noContent();
    }) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitlemeyi kaldır: Ana Tartışma" }));

    expect(await screen.findByRole("button", { name: "Sabitle: Ana Tartışma" })).toBeTruthy();
    expect(screen.queryByText("Sabitlendi")).toBeNull();
    expect(vi.mocked(api.DELETE)).toHaveBeenCalledWith(PIN[kind].path, {
      params: { path: { community_id: 7, [PIN[kind].param]: 5 } },
    });
  });

  it("shows members the label but no buttons", async () => {
    setup(() => MEMBER, {
      [kind]: () => [item(kind, 5, "Ana Tartışma", { is_pinned: true }), item(kind, 6, "Diğer")],
    });
    expect(await screen.findByText("Diğer")).toBeTruthy();
    expect(screen.getAllByText("Sabitlendi")).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /sabitle/i })).toBeNull();
  });

  it("shows the server's limit message and reloads the list", async () => {
    setup(() => MODERATOR, { [kind]: () => [item(kind, 5, "Dördüncü")] });
    const message = "En fazla 3 öğe sabitlenebilir. Önce birinin sabitlemesini kaldırın.";
    vi.mocked(api.PUT).mockResolvedValue(fail(409, "PIN_LIMIT_REACHED", message) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Dördüncü" }));

    expect(await screen.findByText(message)).toBeTruthy();
    await waitFor(() => expect(reads(LIST[kind])).toBe(2));
  });

  it("reloads the list when the item no longer exists", async () => {
    let items = [item(kind, 5, "Silinen")];
    setup(() => MODERATOR, { [kind]: () => items });
    vi.mocked(api.PUT).mockImplementation((async () => {
      items = [];
      return fail(404, kind === "threads" ? "THREAD_NOT_FOUND" : "ANNOUNCEMENT_NOT_FOUND");
    }) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Silinen" }));

    expect(
      await screen.findByText(kind === "threads" ? "Tartışma başlığı bulunamadı." : "Duyuru bulunamadı."),
    ).toBeTruthy();
    await waitFor(() => expect(screen.queryByText("Silinen")).toBeNull());
  });

  it("hides the buttons when the permission was lost meanwhile", async () => {
    let community = { is_member: true, can_moderate: true };
    setup(() => community, { [kind]: () => [item(kind, 5, "Ana Tartışma")] });
    vi.mocked(api.PUT).mockImplementation((async () => {
      community = MEMBER;
      return fail(403, "FORBIDDEN");
    }) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Ana Tartışma" }));

    expect(await screen.findByText("Bu işlem için yetkiniz yok.")).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("button", { name: /^Sabitle/ })).toBeNull());
  });

  it("disables the pin buttons while a request is running", async () => {
    setup(() => MODERATOR, { [kind]: () => [item(kind, 5, "Bir"), item(kind, 6, "İki")] });
    vi.mocked(api.PUT).mockReturnValue(new Promise(() => {}) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Bir" }));

    await waitFor(() => {
      for (const name of ["Sabitle: Bir", "Sabitle: İki"]) {
        expect((screen.getByRole("button", { name }) as HTMLButtonElement).disabled).toBe(true);
      }
    });
  });
});

describe("tartışma listesi", () => {
  it("explains that a removed thread cannot be pinned, and reloads the list", async () => {
    let removed = false;
    setup(() => MODERATOR, {
      threads: () => [
        item("threads", 5, "Kaldırılan", removed ? { title: null, body: null, is_removed: true } : {}),
      ],
    });
    vi.mocked(api.PUT).mockImplementation((async () => {
      removed = true;
      return fail(409, "THREAD_REMOVED");
    }) as never);

    fireEvent.click(await screen.findByRole("button", { name: "Sabitle: Kaldırılan" }));

    expect(await screen.findByText("Bu başlık kaldırıldı; sabitlenemez.")).toBeTruthy();
    expect(await screen.findByText("Bu başlık bir moderatör tarafından kaldırıldı.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^Sabitle/ })).toBeNull();
  });

  it("keeps the pin button outside the thread link", async () => {
    setup(() => MODERATOR, { threads: () => [item("threads", 5, "Ana Tartışma")] });
    const link = await screen.findByRole("link", { name: /Ana Tartışma/ });
    expect(link.getAttribute("href")).toBe("/communities/7/threads/5");
    expect(within(link).queryByRole("button")).toBeNull();
    expect(screen.getByRole("button", { name: "Sabitle: Ana Tartışma" })).toBeTruthy();
  });

  it("is open to a moderator who is not a member; the member areas stay closed", async () => {
    setup(() => MODERATOR, { threads: () => [item("threads", 5, "Ana Tartışma")] });
    expect(await screen.findByText("Ana Tartışma")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Yeni başlık" })).toBeTruthy();
    expect(screen.queryByText("Ders Dokümanları")).toBeNull();
    expect(screen.getByText(/Katıldığınızda ders dokümanları ve çalışma grupları açılır/)).toBeTruthy();
  });

  it("stays closed to people who are neither members nor moderators", async () => {
    setup(() => ({ is_member: false, can_moderate: false }), {});
    expect(await screen.findByText("Bu toplulukta henüz duyuru yok.")).toBeTruthy();
    expect(screen.queryByText("Tartışma Başlıkları")).toBeNull();
    expect(screen.getByText(/Katıldığınızda tartışma başlıkları/)).toBeTruthy();
    expect(reads(LIST.threads)).toBe(0);
  });

  it("addresses the reader formally when it is empty", async () => {
    setup(() => MEMBER, {});
    expect(
      await screen.findByText("Henüz tartışma başlığı yok. İlk başlığı siz açabilirsiniz."),
    ).toBeTruthy();
  });
});
