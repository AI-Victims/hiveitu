/* @vitest-environment jsdom */
/** #437 (FR-13, FR-14): dilekçe listesinde "Daha fazla yükle" ve derse göre bulma. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import type { CourseSummary, Petition } from "../api";
import { makePetition } from "../testData";
import { PetitionsPage } from "./PetitionsPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const COURSE = { id: 20, code: "MAT 103E", name: "Matematik I" } as CourseSummary;

interface ListQuery {
  type?: string;
  limit: number;
  cursor?: string;
  course_id?: number;
}

/** Sunucudaki dilekçeler, en yeni üstte; imza bunu değiştirir. */
let stored: Petition[];
/** `true` dönen liste isteği 503 alır. */
let failWhen: (query: ListQuery) => boolean;
/** Doluysa liste yanıtları bu söz çözülene kadar bekler. */
let gate: Promise<void> | null;

function reply(data: unknown, status = 200) {
  return { data, response: new Response(null, { status }) } as never;
}

async function listReply(query: ListQuery) {
  if (gate) await gate;
  if (failWhen(query)) {
    return { error: { error: { code: "X", message: "x" } }, response: new Response(null, { status: 503 }) };
  }
  const after = query.cursor ? Number(query.cursor) : Infinity;
  const rest = stored.filter(
    (p) =>
      p.id < after &&
      (query.course_id === undefined || p.course_id === query.course_id) &&
      (query.type === undefined || p.type === query.type),
  );
  const items = rest.slice(0, query.limit);
  return reply({ items, next_cursor: rest.length > items.length ? String(items.at(-1)?.id) : null });
}

function open(path = "/petitions") {
  const element = <PetitionsPage />;
  const router = createMemoryRouter(
    [
      { path: "/petitions", element },
      { path: "/embed/petitions", element },
    ],
    { initialEntries: [path] },
  );
  const view = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  const titles = () => [...view.container.querySelectorAll("article h2, article h3")].map((h) => h.textContent);
  return { ...view, router, titles, cards: () => view.container.querySelectorAll("article") };
}

const moreButton = () => screen.queryByText<HTMLButtonElement>("Daha fazla yükle");

function card(id: number) {
  const link = document.querySelector(`article a[href$="/petitions/${id}"]`);
  return link?.closest("article") as HTMLElement;
}

beforeEach(() => {
  failWhen = () => false;
  gate = null;
  stored = Array.from({ length: 120 }, (_, index) =>
    makePetition({ id: 120 - index, title: `Dilekçe ${120 - index}` }),
  );
  vi.mocked(api.GET).mockImplementation(((path: string, init: { params: { query: ListQuery } }) =>
    path === "/api/v1/courses"
      ? Promise.resolve(reply({ items: [COURSE], next_cursor: null }))
      : listReply(init.params.query)) as never);
  vi.mocked(api.PUT).mockImplementation(((
    _path: string,
    { params }: { params: { path: { petition_id: number } } },
  ) => {
    stored = stored.map((p) =>
      p.id === params.path.petition_id
        ? { ...p, my_signature: true, signature_count: p.signature_count + 1 }
        : p,
    );
    return Promise.resolve(reply(stored.find((p) => p.id === params.path.petition_id)));
  }) as never);
});

afterEach(cleanup);

describe("daha fazla yükle", () => {
  it("bütün dilekçeleri sırayla, atlamadan ve tekrarsız getirir; sonra düğme kaybolur", async () => {
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));

    fireEvent.click(moreButton()!);
    await waitFor(() => expect(page.cards()).toHaveLength(100));
    fireEvent.click(moreButton()!);
    await waitFor(() => expect(page.cards()).toHaveLength(120));

    expect(page.titles()).toEqual(stored.map((p) => p.title));
    expect(moreButton()).toBeNull();
  });

  it("tek sayfaya sığan listede düğme yoktur", async () => {
    stored = stored.slice(0, 50);
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));

    expect(moreButton()).toBeNull();
  });

  it("sonraki sayfa hata verirse liste kalır ve yeniden denenebilir", async () => {
    failWhen = (query) => query.cursor !== undefined;
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));

    fireEvent.click(moreButton()!);
    const retry = await screen.findByText("Tekrar dene");
    expect(page.cards()).toHaveLength(50);

    failWhen = () => false;
    fireEvent.click(retry);
    await waitFor(() => expect(page.cards()).toHaveLength(100));
    expect(screen.queryByText("Tekrar dene")).toBeNull();
  });

  it("sonradan yüklenen dilekçe imzalanır ve yüklenen sayfalar kaybolmaz", async () => {
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));
    fireEvent.click(moreButton()!);
    await waitFor(() => expect(page.cards()).toHaveLength(100));

    fireEvent.click([...card(30).querySelectorAll("button")].at(-1)!);

    await waitFor(() => expect(card(30).textContent).toContain("4 imza"));
    expect(card(30).textContent).toContain("İmzayı geri çek");
    expect(page.cards()).toHaveLength(100);
  });

  it("imzadan sonraki yenileme hata verse de liste kalır", async () => {
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));

    failWhen = () => true;
    fireEvent.click([...card(120).querySelectorAll("button")].at(-1)!);

    await screen.findByText("Tekrar dene");
    expect(page.cards()).toHaveLength(50);
  });

  it("liste yenilenirken yükleme başlatılamaz (yenileme iptal olup eski sayı kalmasın)", async () => {
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(50));

    let release = () => {};
    gate = new Promise((resolve) => {
      release = resolve;
    });
    fireEvent.click([...card(120).querySelectorAll("button")].at(-1)!);
    await waitFor(() => expect(moreButton()?.disabled).toBe(true));

    gate = null;
    release();
    await waitFor(() => expect(moreButton()?.disabled).toBe(false));
    expect(card(120).textContent).toContain("4 imza");
  });
});

describe("derse göre bulma", () => {
  beforeEach(() => {
    stored = [
      makePetition({ id: 3, title: "Diğer ders" }),
      makePetition({ id: 2, title: "MAT şubesi", type: "new_section", course_id: 20, course_code: COURSE.code, course_name: COURSE.name }),
      makePetition({ id: 1, title: "MAT kontenjanı", course_id: 20, course_code: COURSE.code, course_name: COURSE.name }),
    ];
  });

  async function pickCourse() {
    fireEvent.change(screen.getByLabelText("Ders ara"), { target: { value: "mat" } });
    fireEvent.click(await screen.findByText("MAT 103E", { selector: "[aria-label='Ders sonuçları'] *" }));
  }

  it.each(["/petitions", "/embed/petitions"])("ders seçilir, temizlenir ve geri tuşu çalışır (%s)", async (path) => {
    const page = open(path);
    await waitFor(() => expect(page.cards()).toHaveLength(3));

    await pickCourse();
    await waitFor(() => expect(page.cards()).toHaveLength(2));
    expect(page.router.state.location).toMatchObject({ pathname: path, search: "?course_id=20" });
    expect(screen.getByRole("alert").textContent).toContain("MAT 103E");
    expect(screen.queryByLabelText("Ders ara")).toBeNull();

    fireEvent.click(screen.getByText("Tümünü göster"));
    await waitFor(() => expect(page.cards()).toHaveLength(3));
    expect(page.router.state.location).toMatchObject({ pathname: path, search: "" });
    expect(screen.getByLabelText("Ders ara")).toBeTruthy();

    await act(() => page.router.navigate(-1));
    await waitFor(() => expect(page.cards()).toHaveLength(2));
  });

  it("sayfa yenilenince ders adı listeden okunur", async () => {
    const page = open("/petitions?course_id=20");
    await waitFor(() => expect(page.cards()).toHaveLength(2));

    expect(screen.getByRole("alert").textContent).toContain("MAT 103E");
  });

  it("dilekçesi olmayan ders seçilince de ders adı görünür", async () => {
    stored = stored.slice(0, 1);
    const page = open();
    await waitFor(() => expect(page.cards()).toHaveLength(1));

    await pickCourse();

    await screen.findByText("Bu ders için henüz dilekçe açılmamış");
    expect(screen.getByRole("alert").textContent).toContain("MAT 103E");
  });

  it("tür filtresiyle birlikte çalışır", async () => {
    const page = open("/petitions?course_id=20");
    await waitFor(() => expect(page.cards()).toHaveLength(2));

    fireEvent.click(screen.getByText("Yeni şube açılması", { selector: "[role='group'] *" }));

    await waitFor(() => expect(page.titles()).toEqual(["MAT şubesi"]));
    expect(page.router.state.location.search).toBe("?course_id=20");
  });
});

describe("boş türler (#464)", () => {
  it("daha önce açılmış boş türler arasında geçince boş durum yeniden duyurulur", async () => {
    stored = [];
    vi.mocked(api.GET).mockImplementation(((path: string) =>
      Promise.resolve(
        reply(path === "/api/v1/users/me" ? { roles: ["student"] } : { items: [], next_cursor: null }),
      )) as never);
    open();
    const choose = (label: string) =>
      fireEvent.click(screen.getByText(label, { selector: "[role='group'] *" }));
    const title = "Bu türde henüz dilekçe yok";
    choose("Kontenjan artırma");
    await screen.findByText(title);
    choose("Yeni şube açılması");
    await screen.findByText(title);
    const status = screen.getByRole("status");

    choose("Kontenjan artırma");

    // Metin aynı kaldığı için ancak alan baştan kurulursa yeniden okunur.
    expect(screen.getByText(title)).toBeTruthy();
    expect(screen.getByRole("status")).not.toBe(status);
    expect(screen.getByRole("status").textContent).toBe("");
  });
});

describe("boş listede rol sonradan gelince (#464)", () => {
  /** `/users/me` yanıtını elle verilene kadar bekletir. */
  function holdRole() {
    let answer!: (value: never) => void;
    const role = new Promise<never>((resolve) => (answer = resolve));
    stored = [];
    vi.mocked(api.GET).mockImplementation(((path: string) =>
      path === "/api/v1/users/me"
        ? role
        : Promise.resolve(reply({ items: [], next_cursor: null }))) as never);
    return (value: unknown) => act(async () => answer(value as never));
  }

  it("boş durum tek seferde, düğmesiyle gelir; metin iki kez duyurulmaz", async () => {
    const answer = holdRole();
    open();
    await waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/v1/users/me"));

    expect(screen.getByLabelText("Dilekçeler yükleniyor")).toBeTruthy();
    expect(screen.queryByText("Henüz dilekçe yok")).toBeNull();

    await answer(reply({ roles: ["student"] }));

    expect(await screen.findByText("Henüz dilekçe yok")).toBeTruthy();
    expect(screen.getByText("Dilekçe yaz")).toBeTruthy();
    expect(screen.queryByLabelText("Dilekçeler yükleniyor")).toBeNull();
  });

  it("rol alınamazsa boş durum düğmesiz görünür, yükleniyor'da takılmaz", async () => {
    const answer = holdRole();
    open();
    await waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/v1/users/me"));

    await answer({ error: { error: { code: "X", message: "x" } }, response: new Response(null, { status: 503 }) });

    expect(await screen.findByText("Henüz dilekçe yok")).toBeTruthy();
    expect(screen.queryByText("Dilekçe yaz")).toBeNull();
  });
});
