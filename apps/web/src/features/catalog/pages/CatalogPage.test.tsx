/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { CourseDetail, CoursePage, MyDemandPage, Term } from "../api";
import { CatalogPage } from "./CatalogPage";

vi.mock("../../../app/api", () => ({
  api: {
    GET: vi.fn(),
    PUT: vi.fn(),
    DELETE: vi.fn(),
  },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(() => true),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const TERM: Term = { code: "2026-2027-bahar", name: "2026–2027 Bahar" };

const FIRST_PAGE: CoursePage = {
  items: [
    {
      id: 1,
      code: "BLG 411E",
      name: "Yazılım Mühendisliği",
      instructors: ["Ayşe Yılmaz", "Mehmet Demir"],
      demand_count: 14,
    },
    {
      id: 2,
      code: "MAT 103",
      name: "Matematik I",
      instructors: ["Zeynep Kaya"],
      demand_count: 0,
    },
  ],
  next_cursor: "cursor-2",
};

const SECOND_PAGE: CoursePage = {
  items: [
    {
      id: 3,
      code: "FIZ 101E",
      name: "Fizik I",
      instructors: ["Ali Veli"],
      demand_count: 5,
    },
  ],
  next_cursor: null,
};

const MY_DEMANDS_PAGE: MyDemandPage = {
  items: [
    {
      course_id: 1,
      code: "BLG 411E",
      name: "Yazılım Mühendisliği",
      is_active: true,
      crn: "21345",
      instructor: "Ayşe Yılmaz",
      demand_count: 14,
    },
  ],
  next_cursor: null,
};

function renderCatalog(initialEntry = "/courses") {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="/courses" element={<CatalogPage searchDebounceMs={0} />} />
          <Route
            path="/embed/courses"
            element={<CatalogPage searchDebounceMs={0} />}
          />
          <Route path="/auth/login" element={<div>Giriş ekranı</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const COURSE_DETAIL: CourseDetail = {
  id: 1,
  code: "BLG 411E",
  name: "Yazılım Mühendisliği",
  term: TERM,
  sections: [{ crn: "21345", instructor: "Ayşe Yılmaz" }],
  demand_count: 14,
  instructor_preferences: [{ instructor: "Ayşe Yılmaz", count: 14 }],
  my_demand: null,
};

function mockDefaultGet(overrides?: {
  courses?: (query?: Record<string, unknown>) => unknown;
  demands?: () => unknown;
  term?: () => unknown;
  detail?: () => unknown;
}) {
  vi.mocked(api.GET).mockImplementation((async (
    path: string,
    init?: { params?: { query?: Record<string, unknown> } },
  ) => {
    if (path === "/api/v1/courses/terms/current") {
      return (
        overrides?.term?.() ?? {
          data: TERM,
          response: { status: 200, ok: true },
        }
      );
    }
    if (path === "/api/v1/courses") {
      return (
        overrides?.courses?.(init?.params?.query) ?? {
          data: FIRST_PAGE,
          response: { status: 200, ok: true },
        }
      );
    }
    if (path === "/api/v1/courses/demands/me") {
      return (
        overrides?.demands?.() ?? {
          data: MY_DEMANDS_PAGE,
          response: { status: 200, ok: true },
        }
      );
    }
    if (path === "/api/v1/courses/{course_id}") {
      return (
        overrides?.detail?.() ?? {
          data: COURSE_DETAIL,
          response: { status: 200, ok: true },
        }
      );
    }
    throw new Error(`Unexpected GET ${path}`);
  }) as never);
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("CatalogPage", () => {
  it("redirects unauthenticated users on /courses to /auth/login", async () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderCatalog("/courses");

    expect(await screen.findByText("Giriş ekranı")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("shows sign-in message without redirecting on /embed/courses when unauthenticated", async () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderCatalog("/embed/courses");

    expect(
      await screen.findByText(/görüntülemek için giriş yapmanız gerekiyor/i),
    ).toBeTruthy();
    expect(screen.queryByText("Giriş ekranı")).toBeNull();
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("renders term, courses, instructors, demand counts, and Listemde badge", async () => {
    mockDefaultGet();
    renderCatalog("/courses");

    expect(await screen.findByText("2026–2027 Bahar")).toBeTruthy();
    expect(screen.getByText("BLG 411E")).toBeTruthy();
    expect(screen.getByText("Yazılım Mühendisliği")).toBeTruthy();
    expect(screen.getByText(/Ayşe Yılmaz, Mehmet Demir/)).toBeTruthy();
    expect(screen.getByText(/14 talep/)).toBeTruthy();
    expect(screen.getByText(/Listemde/)).toBeTruthy();
  });

  // MUI sx'te 1 = %100: başlık sayfa genişliğinde bir kutu olup 360 px'te yatay taşma yapıyordu.
  it("keeps the visually hidden heading 1px wide so the page does not overflow (#410)", async () => {
    mockDefaultGet();
    renderCatalog();

    const heading = getComputedStyle(await screen.findByRole("heading", { level: 1, name: "Dersler" }));

    expect(heading.position).toBe("absolute");
    expect(heading.width).toBe("1px");
    expect(heading.height).toBe("1px");
  });

  it("opens course detail in a bottom sheet on compact viewports", async () => {
    mockDefaultGet();
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("max-width"),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    try {
      renderCatalog("/courses");
      await screen.findByText("BLG 411E");

      fireEvent.click(
        screen.getByRole("link", {
          name: "BLG 411E Yazılım Mühendisliği, 14 talep, listemde",
        }),
      );

      expect(await screen.findByRole("button", { name: "Kapat" })).toBeTruthy();
      expect(await screen.findByRole("heading", { name: "Yazılım Mühendisliği" })).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "Kapat" }));
      await waitFor(() => expect(screen.queryByRole("button", { name: "Kapat" })).toBeNull());
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });

  it("collapses the desktop detail panel with the icon-only back control and reopens on card click", async () => {
    mockDefaultGet();
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("min-width"),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    try {
      renderCatalog("/courses");
      expect(await screen.findByText("BLG 411E")).toBeTruthy();

      const aside = await screen.findByRole("complementary", { name: "Ders detayı" });
      const collapse = within(aside).getByRole("button", { name: "Ders detayını kapat" });
      expect(within(aside).queryByRole("link", { name: "Ders kataloğuna dön" })).toBeNull();

      fireEvent.click(collapse);
      await waitFor(() =>
        expect(screen.queryByRole("complementary", { name: "Ders detayı" })).toBeNull(),
      );

      fireEvent.click(
        screen.getByRole("link", {
          name: "BLG 411E Yazılım Mühendisliği, 14 talep, listemde",
        }),
      );
      expect(
        await screen.findByRole("complementary", { name: "Ders detayı" }),
      ).toBeTruthy();
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });

  it("searches courses by code or name via q parameter", async () => {
    mockDefaultGet({
      courses: (query) => {
        if (query?.q === "BLG411E") {
          return {
            data: { items: [FIRST_PAGE.items[0]], next_cursor: null },
            response: { status: 200, ok: true },
          };
        }
        return { data: FIRST_PAGE, response: { status: 200, ok: true } };
      },
    });

    renderCatalog("/courses");
    expect(await screen.findByText("MAT 103")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Ders kodu veya adı ara"), {
      target: { value: "BLG411E" },
    });

    await waitFor(() => {
      expect(api.GET).toHaveBeenCalledWith("/api/v1/courses", {
        params: { query: { q: "BLG411E", limit: 20 } },
      });
    });
    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    expect(screen.queryByText("MAT 103")).toBeNull();
  });

  it("applies department and demand quick filters and resets with Filtreleri temizle", async () => {
    mockDefaultGet();
    renderCatalog("/courses");

    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    expect(screen.getByText("MAT 103")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "MAT" }));
    expect(screen.queryByText("BLG 411E")).toBeNull();
    expect(screen.getByText("MAT 103")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Yalnızca talebi olanlar" }));
    expect(
      screen.getByText("Seçilen hızlı filtrelere uyan ders bulunamadı."),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Filtreleri temizle" }));
    expect(screen.getByText("BLG 411E")).toBeTruthy();
    expect(screen.getByText("MAT 103")).toBeTruthy();
  });

  it("loads next cursor page when Daha fazla yükle is clicked", async () => {
    mockDefaultGet({
      courses: (query) => ({
        data: query?.cursor === "cursor-2" ? SECOND_PAGE : FIRST_PAGE,
        response: { status: 200, ok: true },
      }),
    });

    renderCatalog("/courses");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Daha fazla yükle" }));

    await waitFor(() => {
      expect(api.GET).toHaveBeenCalledWith("/api/v1/courses", {
        params: { query: { cursor: "cursor-2", limit: 20 } },
      });
    });
    expect(await screen.findByText("FIZ 101E")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Daha fazla yükle" })).toBeNull();
  });

  it("supports quick add (crn: null) and quick remove while locking the clicked card button", async () => {
    mockDefaultGet();

    let resolvePut: ((val: unknown) => void) | undefined;
    vi.mocked(api.PUT).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePut = resolve;
        }) as never,
    );
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    renderCatalog("/courses");
    expect(await screen.findByText("MAT 103")).toBeTruthy();

    const addButton = screen.getByRole("button", {
      name: "Almak istiyorum",
    }) as HTMLButtonElement;
    fireEvent.click(addButton);

    await waitFor(() => {
      expect(addButton.disabled).toBe(true);
    });
    expect(api.PUT).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
      params: { path: { course_id: 2 } },
      body: { crn: null },
    });

    resolvePut?.({
      data: {
        course_id: 2,
        code: "MAT 103",
        name: "Matematik I",
        is_active: true,
        crn: null,
        instructor: null,
        demand_count: 1,
      },
      response: { status: 200, ok: true },
    });

    await waitFor(() => {
      expect(addButton.disabled).toBe(false);
    });

    const removeButton = screen.getByRole("button", { name: "Listemden çıkar" });
    fireEvent.click(removeButton);

    await waitFor(() => {
      expect(api.DELETE).toHaveBeenCalledWith(
        "/api/v1/courses/{course_id}/demand",
        {
          params: { path: { course_id: 1 } },
        },
      );
    });
  });

  it("shows clean empty state when COURSE_LIST_NOT_AVAILABLE (MT-US03-04)", async () => {
    const notAvailable = {
      error: {
        error: {
          code: "COURSE_LIST_NOT_AVAILABLE",
          message: "Bu dönemin ders listesi henüz yüklenmedi.",
        },
      },
      response: { status: 404, ok: false },
    };
    mockDefaultGet({
      term: () => notAvailable,
      courses: () => notAvailable,
      demands: () => notAvailable,
    });

    renderCatalog("/courses");

    expect(
      await screen.findByText("Bu dönemin ders listesi henüz yüklenmedi."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull();
  });

  it("passes Turkish search queries to the API, keeps filters clearable, and remembers recent queries", async () => {
    mockDefaultGet({
      courses: (query) => ({
        data: {
          items: query?.q === "yazilim" ? [FIRST_PAGE.items[0]!] : FIRST_PAGE.items,
          next_cursor: null,
        },
        response: { status: 200, ok: true },
      }),
    });
    renderCatalog("/courses");
    expect(await screen.findByText("MAT 103")).toBeTruthy();

    const searchInput = screen.getByLabelText("Ders kodu veya adı ara") as HTMLInputElement;
    fireEvent.change(searchInput, { target: { value: "yazilim" } });
    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    expect(screen.queryByText("MAT 103")).toBeNull();
    await waitFor(() => {
      expect(api.GET).toHaveBeenCalledWith("/api/v1/courses", {
        params: { query: { q: "yazilim", limit: 20 } },
      });
    });

    fireEvent.click(screen.getByRole("button", { name: "Aramayı temizle" }));
    fireEvent.click(screen.getByRole("button", { name: "MAT" }));
    expect(screen.getByText("Aktif: MAT")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Temizle" }));
    expect(screen.queryByText("Aktif: MAT")).toBeNull();
    expect(screen.getByText("MAT 103")).toBeTruthy();

    fireEvent.focus(searchInput);
    fireEvent.change(searchInput, { target: { value: "blg101" } });
    fireEvent.keyDown(searchInput, { key: "Enter" });
    fireEvent.click(screen.getByRole("button", { name: "Aramayı temizle" }));
    fireEvent.focus(searchInput);
    const recent = screen.getByRole("button", { name: "blg101" });
    fireEvent.click(recent);
    expect(searchInput.value).toBe("blg101");

    searchInput.blur();
    fireEvent.keyDown(window, { key: "/" });
    expect(document.activeElement).toBe(searchInput);
  });

  it("undoes a quick add by removing only the newly added course", async () => {
    mockDefaultGet({
      detail: () => ({
        data: { ...COURSE_DETAIL, my_demand: { crn: null, instructor: null } },
        response: { status: 200, ok: true },
      }),
    });
    vi.mocked(api.PUT).mockResolvedValueOnce({
      data: {
        course_id: 2,
        code: "MAT 103",
        name: "Matematik I",
        is_active: true,
        crn: null,
        instructor: null,
        demand_count: 1,
      },
      response: { status: 200, ok: true },
    } as never);
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    renderCatalog("/courses");
    await screen.findByText("MAT 103");
    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));
    expect(await screen.findByText("Ders listenize eklendi.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Geri al" }));

    await waitFor(() => {
      expect(api.DELETE).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
        params: { path: { course_id: 2 } },
      });
    });
    expect(await screen.findByText("Geri alındı.")).toBeTruthy();
  });

  it("undoes a removal with the original selected CRN", async () => {
    mockDefaultGet();
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);
    vi.mocked(api.PUT).mockResolvedValueOnce({
      data: MY_DEMANDS_PAGE.items[0],
      response: { status: 200, ok: true },
    } as never);

    renderCatalog("/courses");
    fireEvent.click(screen.getByRole("tab", { name: /^Listem/ }));
    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Listemden çıkar" }));
    expect(await screen.findByText("Ders listenizden çıkarıldı.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Geri al" }));

    await waitFor(() => {
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
        params: { path: { course_id: 1 } },
        body: { crn: "21345" },
      });
    });
    expect(await screen.findByText("Geri alındı.")).toBeTruthy();
  });

  it("does not undo a quick add if the course acquired a CRN afterwards", async () => {
    let changedSinceAdd = false;
    const laterDemand = {
      course_id: 2,
      code: "MAT 103",
      name: "Matematik I",
      is_active: true,
      crn: "30002",
      instructor: "Mehmet Demir",
      demand_count: 1,
    };
    mockDefaultGet({
      demands: () => ({
        data: {
          items: changedSinceAdd ? [...MY_DEMANDS_PAGE.items, laterDemand] : MY_DEMANDS_PAGE.items,
          next_cursor: null,
        },
        response: { status: 200, ok: true },
      }),
      detail: () => ({
        data: { ...COURSE_DETAIL, my_demand: { crn: "30002", instructor: "Mehmet Demir" } },
        response: { status: 200, ok: true },
      }),
    });
    vi.mocked(api.PUT).mockImplementation((async () => {
      changedSinceAdd = true;
      return {
        data: { ...laterDemand, crn: null, instructor: null },
        response: { status: 200, ok: true },
      };
    }) as never);

    renderCatalog("/courses");
    await screen.findByText("MAT 103");
    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));
    expect(await screen.findByText("Ders listenize eklendi.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Geri al" }));

    expect(await screen.findByText("Ders tercihi değiştiği için ekleme geri alınmadı.")).toBeTruthy();
    expect(api.DELETE).not.toHaveBeenCalled();
  });

  it("shows an error when the undo request fails", async () => {
    mockDefaultGet();
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);
    vi.mocked(api.PUT).mockResolvedValueOnce({
      error: {
        error: {
          code: "INTERNAL_ERROR",
          message: "Geri yükleme başarısız.",
          details: {},
        },
      },
      response: { status: 500, ok: false },
    } as never);

    renderCatalog("/courses");
    fireEvent.click(screen.getByRole("tab", { name: /^Listem/ }));
    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Listemden çıkar" }));
    expect(await screen.findByText("Ders listenizden çıkarıldı.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Geri al" }));

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toMatch(/Geri yükleme başarısız|Geri alma işlemi başarısız/);
  });

  it("shows active and inactive courses on Listem tab and removes inactive demand", async () => {
    mockDefaultGet({
      demands: () => ({
        data: {
          items: [
            MY_DEMANDS_PAGE.items[0],
            {
              course_id: 99,
              code: "END 201",
              name: "Pasif Ders",
              is_active: false,
              crn: null,
              instructor: null,
              demand_count: 2,
            },
          ],
          next_cursor: null,
        },
        response: { status: 200, ok: true },
      }),
    });
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    renderCatalog("/courses");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: /^Listem/ }));

    expect(await screen.findByText("END 201")).toBeTruthy();
    expect(screen.getByText("Pasif ders")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Detay ve eğitmenler" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Detay ve eğitmenler" })).toBeNull();
    const activeCard = screen.getByRole("link", { name: "BLG 411E Yazılım Mühendisliği" });
    expect(activeCard.getAttribute("href")).toBe("/courses/1");
    expect(screen.getByText("Ayşe Yılmaz")).toBeTruthy();
    expect(screen.getByRole("button", { name: "21345 CRN'sini kopyala" })).toBeTruthy();

    const removeButtons = screen.getAllByRole("button", {
      name: "Listemden çıkar",
    });
    expect(removeButtons).toHaveLength(2);
    fireEvent.click(removeButtons[1]!);

    await waitFor(() => {
      expect(api.DELETE).toHaveBeenCalledWith(
        "/api/v1/courses/{course_id}/demand",
        { params: { path: { course_id: 99 } } },
      );
    });
  });

  it("handles 403 FORBIDDEN for non-student accounts gracefully", async () => {
    mockDefaultGet({
      demands: () => ({
        error: {
          error: { code: "FORBIDDEN", message: "Öğrenci rolü gerekir." },
        },
        response: { status: 403, ok: false },
      }),
    });

    renderCatalog("/courses");

    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Almak istiyorum" })).toBeNull();
    expect(
      screen.queryByRole("button", { name: "Yalnızca listemdekiler" }),
    ).toBeNull();

    fireEvent.click(screen.getByRole("tab", { name: /^Listem/ }));
    expect(
      await screen.findByText(
        "Bu işlem yalnızca öğrenci hesapları için kullanılabilir.",
      ),
    ).toBeTruthy();
  });

  it("preserves /embed prefix in course detail links under /embed/courses", async () => {
    mockDefaultGet();
    renderCatalog("/embed/courses");

    // Embed modunda (mobil WebView) kartlar yerine ince satırlar var (#372).
    const detailLinks = await screen.findAllByRole("link", { name: /talep/ });
    expect(detailLinks[0]?.getAttribute("href")).toBe("/embed/courses/1");
    expect(detailLinks[1]?.getAttribute("href")).toBe("/embed/courses/2");
  });

  it("shows courses as compact rows in embed mode (#372)", async () => {
    mockDefaultGet();
    renderCatalog("/embed/courses");

    const list = await screen.findByRole("list", { name: "Dersler" });
    expect(
      within(list).getByRole("link", {
        name: "BLG 411E Yazılım Mühendisliği, 14 talep, listemde",
      }),
    ).toBeTruthy();
    expect(
      within(list).getByRole("link", { name: "MAT 103 Matematik I, 0 talep" }),
    ).toBeTruthy();
    expect(within(list).queryByText(/Eğitmenler:/)).toBeNull();
    expect(
      within(list).queryByRole("link", { name: "Detay ve eğitmenler" }),
    ).toBeNull();
    // Listeye ekle / çıkar ikon düğmeleri aynı adlarla.
    expect(
      within(list).getAllByRole("button", { name: "Listemden çıkar" }),
    ).toHaveLength(1);
    expect(
      within(list).getAllByRole("button", { name: "Almak istiyorum" }).length,
    ).toBeGreaterThan(0);
  });
});
