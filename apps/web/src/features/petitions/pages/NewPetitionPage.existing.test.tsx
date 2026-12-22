/* @vitest-environment jsdom */
/** #440 (FR-13, FR-14): formda "bu ders için zaten dilekçe var" uyarısı. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import type { CourseSummary, Petition } from "../api";
import { makePetition } from "../testData";
import { NewPetitionPage } from "./NewPetitionPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const COURSES = [
  { id: 20, code: "MAT 103E", name: "Matematik I" },
  { id: 21, code: "FIZ 101E", name: "Fizik I" },
] as CourseSummary[];

/** Sunucudaki dilekçeler; yayımlama bunu değiştirir. */
let stored: Petition[];
let failList: boolean;

function reply(data: unknown, status = 200) {
  return { data, response: new Response(null, { status }) } as never;
}

const listCalls = () => vi.mocked(api.GET).mock.calls.filter((call) => (call as unknown[])[0] === "/api/v1/petitions");

function open(path = "/petitions/new") {
  const form = <NewPetitionPage />;
  const other = <p>başka sayfa</p>;
  const router = createMemoryRouter(
    [
      { path: "/petitions/new", element: form },
      { path: "/embed/petitions/new", element: form },
      { path: "*", element: other },
    ],
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

async function pick(code: string) {
  fireEvent.change(screen.getByLabelText("Ders ara"), { target: { value: code } });
  fireEvent.click(await screen.findByText(code, { selector: "[aria-label='Ders sonuçları'] *" }));
}

const notice = () => screen.queryByRole("status", { name: "Mevcut dilekçe" });

/** Liste isteği yanıtlandı ve ekrana işlendi. */
async function settled(count: number) {
  await waitFor(() => expect(listCalls()).toHaveLength(count));
  await new Promise((resolve) => setTimeout(resolve, 20));
}

beforeEach(() => {
  vi.clearAllMocks();
  failList = false;
  stored = [makePetition({ id: 5, course_id: 20, course_code: "MAT 103E", signature_count: 12 })];
  vi.mocked(api.GET).mockImplementation(((
    path: string,
    init?: { params: { query: { q?: string; type?: string; course_id?: number; limit: number } } },
  ) => {
    const query = init?.params.query;
    if (path === "/api/v1/courses") {
      return Promise.resolve(reply({ items: COURSES.filter((c) => c.code === query?.q), next_cursor: null }));
    }
    if (path !== "/api/v1/petitions" || failList) {
      return Promise.resolve({ error: { error: { code: "X", message: "x" } }, response: new Response(null, { status: 503 }) });
    }
    const items = stored.filter((p) => p.course_id === query?.course_id && p.type === query?.type);
    return Promise.resolve(reply({ items: items.slice(0, query?.limit), next_cursor: null }));
  }) as never);
  vi.mocked(api.POST).mockImplementation((() => {
    const created = makePetition({ id: 9, course_id: 21, course_code: "FIZ 101E" });
    stored = [created, ...stored];
    return Promise.resolve(reply(created, 201));
  }) as never);
});

afterEach(cleanup);

describe("aynı ders için mevcut dilekçe uyarısı", () => {
  it.each([
    ["/petitions/new", "/petitions/5"],
    ["/embed/petitions/new", "/embed/petitions/5"],
  ])("tek dilekçede imza sayısını ve bağlantısını gösterir (%s)", async (path, href) => {
    open(path);
    expect(notice()).toBeNull();

    await pick("MAT 103E");

    await waitFor(() => expect(notice()).not.toBeNull());
    expect(notice()?.textContent).toContain("MAT 103E");
    expect(notice()?.textContent).toContain("12 imza");
    expect(notice()?.textContent).toContain("onu imzalayabilirsiniz");
    expect(notice()?.querySelector("a")?.getAttribute("href")).toBe(href);
  });

  it("kullanıcı o dilekçeyi imzaladıysa imzalamasını önermez", async () => {
    stored = [makePetition({ id: 5, course_id: 20, course_code: "MAT 103E", my_signature: true })];
    open();
    await pick("MAT 103E");

    await waitFor(() => expect(notice()?.textContent).toContain("zaten imzaladınız"));
    expect(notice()?.textContent).not.toContain("imzalayabilirsiniz");
    expect(notice()?.querySelector("a")?.getAttribute("href")).toBe("/petitions/5");
  });

  it.each([
    ["/petitions/new", "/petitions?course_id=20"],
    ["/embed/petitions/new", "/embed/petitions?course_id=20"],
  ])("birden çok dilekçede dersin listesine bağlar (%s)", async (path, href) => {
    stored = [...stored, makePetition({ id: 4, course_id: 20, course_code: "MAT 103E" })];
    open(path);
    await pick("MAT 103E");

    await waitFor(() => expect(notice()?.textContent).toContain("birden çok"));
    expect(notice()?.querySelector("a")?.getAttribute("href")).toBe(href);
  });

  it("dilekçesi olmayan derste ve başka türde görünmez", async () => {
    open();
    await pick("MAT 103E");
    await waitFor(() => expect(notice()).not.toBeNull());

    fireEvent.click(screen.getByLabelText("Yeni şube açılması"));
    await settled(2);
    expect(notice()).toBeNull();

    fireEvent.click(screen.getByLabelText("Kontenjan artırma"));
    await waitFor(() => expect(notice()).not.toBeNull());

    fireEvent.click(screen.getByText("Dersi değiştir"));
    expect(notice()).toBeNull();
    const before = listCalls().length;
    await pick("FIZ 101E");
    await settled(before + 1);
    expect(notice()).toBeNull();
  });

  it("açılmayan ders türünde sorulmaz ve görünmez", async () => {
    open();
    await pick("MAT 103E");
    await waitFor(() => expect(notice()).not.toBeNull());
    const before = listCalls().length;

    fireEvent.click(screen.getByLabelText("Açılmayan ders"));

    expect(notice()).toBeNull();
    await settled(before);
  });

  it("istek hata verirse form sessizce çalışmaya devam eder", async () => {
    failList = true;
    open();
    await pick("MAT 103E");
    await settled(2);

    expect(notice()).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText<HTMLButtonElement>("Yayımla").disabled).toBe(false);
  });
});

describe("yayımlama", () => {
  function fillAndPublish() {
    fireEvent.change(screen.getByLabelText(/^Başlık/), { target: { value: "Başlık" } });
    fireEvent.change(screen.getByLabelText(/^Dilekçe metni/), { target: { value: "Metin" } });
    fireEvent.click(screen.getByText("Yayımla"));
  }

  it("uyarı görünürken de yayımlanır", async () => {
    const router = open();
    await pick("MAT 103E");
    await waitFor(() => expect(notice()).not.toBeNull());

    fillAndPublish();

    await waitFor(() => expect(router.state.location.pathname).toBe("/petitions/9"));
  });

  it("kullanıcının kendi yeni dilekçesi için uyarı sorgulanmaz", async () => {
    const router = open();
    await pick("FIZ 101E");
    await settled(1);

    fillAndPublish();

    await waitFor(() => expect(router.state.location.pathname).toBe("/petitions/9"));
    expect(listCalls()).toHaveLength(1);
  });
});
