/* @vitest-environment jsdom */
/** #444 (FR-13, FR-14): "Açılmayan ders" türünde de "zaten dilekçe var" uyarısı. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import type { Petition } from "../api";
import { makePetition } from "../testData";
import { NewPetitionPage } from "./NewPetitionPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const proposal = (overrides: Partial<Petition> = {}) =>
  makePetition({
    id: 7,
    type: "unoffered_course",
    course_id: null,
    course_code: "PYZO 253",
    course_name: "Piyano",
    signature_count: 4,
    ...overrides,
  });

/** Sunucunun `q` için döndürdüğü dilekçeler (alt dizge eşleşmesi: fazlası gelebilir). */
let found: Petition[];
let failList: boolean;
let searches: { q?: string; type?: string }[];

function open(path = "/petitions/new") {
  const form = <NewPetitionPage />;
  const router = createMemoryRouter(
    [
      { path: "/petitions/new", element: form },
      { path: "/embed/petitions/new", element: form },
      { path: "*", element: <p>başka sayfa</p> },
    ],
    { initialEntries: [`${path}?type=unoffered_course`] },
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

const typeCode = (code: string) =>
  fireEvent.change(screen.getByLabelText(/^Ders kodu/), { target: { value: code } });
const notice = () => screen.queryByRole("status", { name: "Mevcut dilekçe" });

/** İstek yanıtlandı ve ekrana işlendi. */
async function settled(count: number) {
  await waitFor(() => expect(searches).toHaveLength(count));
  await new Promise((resolve) => setTimeout(resolve, 20));
}

beforeEach(() => {
  vi.clearAllMocks();
  found = [proposal()];
  failList = false;
  searches = [];
  vi.mocked(api.GET).mockImplementation(((
    path: string,
    init?: { params: { query: { q?: string; type?: string } } },
  ) => {
    if (path === "/api/v1/petitions") searches.push(init?.params.query ?? {});
    return Promise.resolve(
      path !== "/api/v1/petitions" || failList
        ? { error: { error: { code: "X", message: "x" } }, response: new Response(null, { status: 503 }) }
        : { data: { items: found, next_cursor: null }, response: new Response(null, { status: 200 }) },
    );
  }) as never);
});

afterEach(cleanup);

describe("açılmayan ders için mevcut dilekçe uyarısı", () => {
  it.each([
    ["/petitions/new", "/petitions/7"],
    ["/embed/petitions/new", "/embed/petitions/7"],
  ])("kod yazılınca imza sayısını ve bağlantıyı gösterir (%s)", async (path, href) => {
    open(path);
    expect(notice()).toBeNull();

    typeCode("pyzo253");

    await waitFor(() => expect(notice()).not.toBeNull());
    expect(notice()?.textContent).toContain("PYZO 253");
    expect(notice()?.textContent).toContain("4 imza");
    expect(notice()?.textContent).toContain("ikincisi açılamaz");
    expect(notice()?.textContent).toContain("imzalayabilirsiniz");
    expect(notice()?.querySelector("a")?.getAttribute("href")).toBe(href);
    expect(searches).toEqual([expect.objectContaining({ type: "unoffered_course", q: "PYZO253" })]);
  });

  it("kullanıcı imzaladıysa imzalamasını önermez", async () => {
    found = [proposal({ my_signature: true })];
    open();
    typeCode("PYZO 253");

    await waitFor(() => expect(notice()?.textContent).toContain("zaten imzaladınız"));
    expect(notice()?.textContent).not.toContain("imzalayabilirsiniz");
  });

  it("yalnızca birebir aynı kodda görünür", async () => {
    found = [proposal({ course_code: "PYZO 253E" }), proposal({ id: 8, course_name: "PYZO 253 devamı", course_code: "PYZO 254" })];
    open();
    typeCode("PYZO 253");
    await settled(1);

    expect(notice()).toBeNull();
  });

  it.each(["FIZ 453", "FİZ 453"])("kayıtlı kodun İ/I yazımı fark etmez (%s)", async (stored) => {
    found = [proposal({ course_code: stored })];
    open();
    typeCode("fiz 453");

    await waitFor(() => expect(notice()?.textContent).toContain(stored));
  });

  it("geçersiz kodda istek gitmez, kod değişince kutu güncellenir", async () => {
    open();
    typeCode("PYZO 25");
    await settled(0);

    typeCode("PYZO 253");
    await waitFor(() => expect(notice()).not.toBeNull());

    found = [];
    typeCode("PYZO 299");
    await settled(2);
    expect(notice()).toBeNull();
  });

  it("katalog türüne geçince kaybolur", async () => {
    open();
    typeCode("PYZO 253");
    await waitFor(() => expect(notice()).not.toBeNull());

    fireEvent.click(screen.getByLabelText("Kontenjan artırma"));

    expect(notice()).toBeNull();
  });

  it("istek hata verirse form sessizce çalışmaya devam eder", async () => {
    failList = true;
    open();
    typeCode("PYZO 253");
    await settled(2);

    expect(notice()).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText<HTMLButtonElement>("Yayımla").disabled).toBe(false);
  });

  it("kullanıcının kendi yeni dilekçesi için uyarı sorgulanmaz", async () => {
    found = [];
    vi.mocked(api.POST).mockResolvedValue({
      data: proposal({ id: 9 }),
      response: new Response(null, { status: 201 }),
    } as never);
    const router = open();
    typeCode("PYZO 253");
    await settled(1);

    fireEvent.change(screen.getByLabelText(/^Ders adı/), { target: { value: "Piyano" } });
    fireEvent.change(screen.getByLabelText(/^Başlık/), { target: { value: "Başlık" } });
    fireEvent.change(screen.getByLabelText(/^Dilekçe metni/), { target: { value: "Metin" } });
    fireEvent.click(screen.getByText("Yayımla"));

    await waitFor(() => expect(router.state.location.pathname).toBe("/petitions/9"));
    expect(searches).toHaveLength(1);
  });
});
