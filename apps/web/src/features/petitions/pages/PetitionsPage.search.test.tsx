/* @vitest-environment jsdom */
/** #444 (FR-13, FR-14): liste araması katalogda olmayan derslerin dilekçelerini de bulur. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import type { CourseSummary } from "../api";
import { makePetition } from "../testData";
import { NewPetitionPage } from "./NewPetitionPage";
import { PetitionsPage } from "./PetitionsPage";

vi.mock("../../../app/api", () => ({
  api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn() },
}));

const COURSE = { id: 20, code: "FIZ 101E", name: "Fizik I" } as CourseSummary;
const PROPOSAL = makePetition({
  id: 7,
  type: "unoffered_course",
  course_id: null,
  course_code: "PYZO 253",
  course_name: "Piyano",
  title: "PYZO 253 açılsın",
  signature_count: 4,
});
const NOT_FOUND = "Ders bulunamadı.";

type Reply = () => Promise<unknown>;
const page = (items: unknown[]) => ({
  data: { items, next_cursor: null },
  response: new Response(null, { status: 200 }),
});
const ok =
  (...items: unknown[]): Reply =>
  () =>
    Promise.resolve(page(items));
const fail: Reply = () =>
  Promise.resolve({
    error: { error: { code: "X", message: "x" } },
    response: new Response(null, { status: 503 }),
  });
const never: Reply = () => new Promise(() => {});

let courses: Reply;
let proposals: Reply;
/** Arama isteklerindeki `q` değerleri. */
let petitionSearches: string[];

function open(path = "/petitions") {
  const router = createMemoryRouter(
    ["/petitions", "/embed/petitions"].flatMap((base) => [
      { path: base, element: <PetitionsPage /> },
      { path: `${base}/new`, element: <NewPetitionPage /> },
      { path: `${base}/:petitionId`, element: <p>Detay sayfası</p> },
    ]),
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

const search = (text: string) =>
  fireEvent.change(screen.getByLabelText("Ders ara"), { target: { value: text } });
const proposalList = () => screen.findByRole("list", { name: "Açılmayan ders dilekçeleri" });

beforeEach(() => {
  courses = ok();
  proposals = ok();
  petitionSearches = [];
  vi.mocked(api.GET).mockImplementation(((path: string, init?: { params: { query: { q?: string } } }) => {
    if (path === "/api/v1/courses") return courses();
    if (path !== "/api/v1/petitions") return fail();
    const q = init?.params.query.q;
    if (q === undefined) return ok()();
    petitionSearches.push(q);
    return proposals();
  }) as never);
});

afterEach(cleanup);

describe("dilekçe listesinde arama", () => {
  it.each(["/petitions", "/embed/petitions"])(
    "katalogda olmayan dersin dilekçesini bulur ve detayını açar (%s)",
    async (path) => {
      proposals = ok(PROPOSAL);
      const router = open(path);

      search("pyzo");
      const link = within(await proposalList()).getByRole("link");

      expect(link.textContent).toContain("PYZO 253");
      expect(link.textContent).toContain("Piyano");
      expect(link.textContent).toContain("4 imza");
      expect(screen.queryByText(NOT_FOUND)).toBeNull();

      fireEvent.click(link);
      await screen.findByText("Detay sayfası");
      expect(router.state.location.pathname).toBe(`${path}/7`);
    },
  );

  it("katalog dersini ve açılmayan ders dilekçesini birlikte gösterir", async () => {
    courses = ok(COURSE);
    proposals = ok(PROPOSAL);
    open();

    search("fi");

    await proposalList();
    expect(within(await screen.findByLabelText("Ders sonuçları")).getByText("FIZ 101E")).toBeTruthy();
  });

  it("ikisinde de sonuç yoksa ders bulunamadı der", async () => {
    open();
    search("yok");

    expect(await screen.findByText(NOT_FOUND)).toBeTruthy();
    expect(screen.queryByText("Açılmayan ders dilekçeleri")).toBeNull();
  });

  it("dilekçe araması sürerken ders bulunamadı demez", async () => {
    proposals = never;
    open();
    search("pyzo");

    await waitFor(() => expect(petitionSearches).toContain("pyzo"));
    await waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/v1/courses", expect.anything()));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByText(NOT_FOUND)).toBeNull();
  });

  it("dilekçe araması hata verirse söyler, katalog sonuçları kalır", async () => {
    courses = ok(COURSE);
    proposals = fail;
    open();
    search("fiz");

    expect(await screen.findByText("Açılmayan ders dilekçeleri aranamadı.")).toBeTruthy();
    expect(screen.getByText("FIZ 101E")).toBeTruthy();
    expect(screen.queryByText(NOT_FOUND)).toBeNull();
  });

  it("katalog araması hata verse de dilekçe sonuçları görünür", async () => {
    courses = fail;
    proposals = ok(PROPOSAL);
    open();
    search("pyzo");

    await proposalList();
    expect(await screen.findByText("Dersler yüklenemedi.")).toBeTruthy();
    expect(screen.queryByText(NOT_FOUND)).toBeNull();
  });

  it("2 karakterden kısa aramada istek gitmez", async () => {
    open();
    search(" p");
    await new Promise((resolve) => setTimeout(resolve, 20));

    expect(petitionSearches).toEqual([]);
  });

  it("yeni dilekçe formu yalnızca katalogda arar", async () => {
    proposals = ok(PROPOSAL);
    open("/petitions/new");
    search("pyzo");

    expect(await screen.findByText(NOT_FOUND)).toBeTruthy();
    expect(petitionSearches).toEqual([]);
  });
});
