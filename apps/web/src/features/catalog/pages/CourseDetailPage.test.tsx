/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { CourseDetail } from "../api";
import { CourseDetailContent, CourseDetailPage } from "./CourseDetailPage";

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

const DETAIL_NOT_IN_LIST: CourseDetail = {
  id: 1,
  code: "BLG 411E",
  name: "Yazılım Mühendisliği",
  term: { code: "2026-2027-bahar", name: "2026–2027 Bahar" },
  sections: [
    { crn: "21345", instructor: "Ayşe Yılmaz" },
    { crn: "21346", instructor: "Mehmet Demir" },
  ],
  demand_count: 14,
  instructor_preferences: [
    { instructor: "Ayşe Yılmaz", count: 9 },
    { instructor: "Mehmet Demir", count: 3 },
  ],
  my_demand: null,
};

const DETAIL_IN_LIST: CourseDetail = {
  ...DETAIL_NOT_IN_LIST,
  demand_count: 15,
  instructor_preferences: [
    { instructor: "Ayşe Yılmaz", count: 10 },
    { instructor: "Mehmet Demir", count: 3 },
  ],
  my_demand: { crn: "21345", instructor: "Ayşe Yılmaz" },
};

function renderDetail(initialEntry = "/courses/1") {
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
          <Route path="/courses/:courseId" element={<CourseDetailPage />} />
          <Route path="/embed/courses/:courseId" element={<CourseDetailPage />} />
          <Route path="/auth/login" element={<div>Giriş ekranı</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("CourseDetailPage", () => {
  it("redirects unauthenticated users on /courses/1 and shows info on /embed/courses/1", async () => {
    vi.mocked(hasSession).mockReturnValue(false);
    renderDetail("/courses/1");
    expect(await screen.findByText("Giriş ekranı")).toBeTruthy();

    cleanup();
    renderDetail("/embed/courses/1");
    expect(
      await screen.findByText(/görüntülemek için giriş yapmanız gerekiyor/i),
    ).toBeTruthy();
    expect(screen.queryByText("Giriş ekranı")).toBeNull();
  });

  it("renders course summary, sections, and rating-free instructor preferences", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);

    renderDetail("/courses/1");

    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    expect(screen.getByText("Yazılım Mühendisliği")).toBeTruthy();
    expect(screen.getByText("2026–2027 Bahar")).toBeTruthy();
    expect(screen.getByText("14 öğrenci almak istiyor")).toBeTruthy();
    expect(screen.getByLabelText("Ayşe Yılmaz (CRN: 21345)")).toBeTruthy();
    expect(screen.getByRole("button", { name: "21345 CRN'sini kopyala" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Çalışma Grupları" }).getAttribute("href")).toBe(
      "/study-groups?courseId=1",
    );
    expect(screen.getByRole("link", { name: "Slayt Asistanı" }).getAttribute("href")).toBe(
      "/slides/courses/1",
    );
    expect(screen.getByText("9 öğrenci")).toBeTruthy();
    expect(
      screen.getByText(/Eğitmen tercihi yalnızca sayaçtır; puanlama veya yorum içermez/),
    ).toBeTruthy();
  });

  it("announces CRN copy failure when browser clipboard and fallback are unavailable", async () => {
    const originalClipboard = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    const originalExecCommand = Object.getOwnPropertyDescriptor(document, "execCommand");
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockRejectedValue(new Error("Permission denied")) },
    });
    Object.defineProperty(document, "execCommand", {
      configurable: true,
      value: vi.fn(() => false),
    });
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);

    try {
      renderDetail("/courses/1");
      fireEvent.click(await screen.findByRole("button", { name: "21345 CRN'sini kopyala" }));
      expect((await screen.findByRole("status")).textContent).toBe("Kopyalanamadı");
    } finally {
      if (originalClipboard) {
        Object.defineProperty(navigator, "clipboard", originalClipboard);
      } else {
        Reflect.deleteProperty(navigator, "clipboard");
      }
      if (originalExecCommand) {
        Object.defineProperty(document, "execCommand", originalExecCommand);
      } else {
        Reflect.deleteProperty(document, "execCommand");
      }
    }
  });

  it("copies CRN from the detail panel with inline feedback without selecting the section", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);

    renderDetail("/courses/1");

    const copyButton = await screen.findByRole("button", {
      name: "21345 CRN'sini kopyala",
    });
    fireEvent.click(copyButton);

    await waitFor(() => expect(writeText).toHaveBeenCalledWith("21345"));
    const status = await screen.findByRole("status");
    expect(status.textContent).toBe("Kopyalandı");
    // Yalnızca ekran okuyucu için: 1 px'lik kutu, sayfayı taşırmaz (#410).
    expect(getComputedStyle(status).width).toBe("1px");
    expect(getComputedStyle(status).height).toBe("1px");
    expect(getComputedStyle(status).margin).toBe("-1px");
    expect(
      (screen.getByLabelText("Ayşe Yılmaz (CRN: 21345)") as HTMLInputElement).checked,
    ).toBe(false);
  });

  it.each([
    ["/courses/1", "/courses/1/community"],
    ["/embed/courses/1", "/embed/courses/1/community"],
  ])("links %s to the course community at %s (FR-09)", async (entry, expectedHref) => {
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);

    renderDetail(entry);

    const link = await screen.findByRole("link", { name: /ders topluluğu/i });
    expect(link.getAttribute("href")).toBe(expectedHref);
  });

  it("adds course with selected section CRN (MT-US03-02)", async () => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce({
        data: DETAIL_NOT_IN_LIST,
        response: { status: 200, ok: true },
      } as never)
      .mockResolvedValueOnce({
        data: DETAIL_IN_LIST,
        response: { status: 200, ok: true },
      } as never);

    vi.mocked(api.PUT).mockResolvedValueOnce({
      data: {
        course_id: 1,
        code: "BLG 411E",
        name: "Yazılım Mühendisliği",
        is_active: true,
        crn: "21345",
        instructor: "Ayşe Yılmaz",
        demand_count: 15,
      },
      response: { status: 200, ok: true },
    } as never);

    renderDetail("/courses/1");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByLabelText("Ayşe Yılmaz (CRN: 21345)"));
    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));

    await waitFor(() => {
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
        params: { path: { course_id: 1 } },
        body: { crn: "21345" },
      });
    });

    expect(
      await screen.findByText("Ders listenize eklendi."),
    ).toBeTruthy();
  });

  it("adds course without instructor preference sending crn: null (MT-US03-07)", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);
    vi.mocked(api.PUT).mockResolvedValueOnce({
      data: {
        course_id: 1,
        code: "BLG 411E",
        name: "Yazılım Mühendisliği",
        is_active: true,
        crn: null,
        instructor: null,
        demand_count: 15,
      },
      response: { status: 200, ok: true },
    } as never);

    renderDetail("/courses/1");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));

    await waitFor(() => {
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
        params: { path: { course_id: 1 } },
        body: { crn: null },
      });
    });
  });

  it("updates instructor preference and removes course from list (MT-US03-03)", async () => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce({
        data: DETAIL_IN_LIST,
        response: { status: 200, ok: true },
      } as never)
      .mockResolvedValueOnce({
        data: {
          ...DETAIL_IN_LIST,
          my_demand: { crn: "21346", instructor: "Mehmet Demir" },
        },
        response: { status: 200, ok: true },
      } as never)
      .mockResolvedValueOnce({
        data: DETAIL_NOT_IN_LIST,
        response: { status: 200, ok: true },
      } as never);

    vi.mocked(api.PUT).mockResolvedValueOnce({
      data: {
        course_id: 1,
        code: "BLG 411E",
        name: "Yazılım Mühendisliği",
        is_active: true,
        crn: "21346",
        instructor: "Mehmet Demir",
        demand_count: 15,
      },
      response: { status: 200, ok: true },
    } as never);
    vi.mocked(api.DELETE).mockResolvedValueOnce({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    renderDetail("/courses/1");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByLabelText("Mehmet Demir (CRN: 21346)"));
    fireEvent.click(screen.getByRole("button", { name: "Tercihi güncelle" }));

    await waitFor(() => {
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/courses/{course_id}/demand", {
        params: { path: { course_id: 1 } },
        body: { crn: "21346" },
      });
    });
    expect(await screen.findByText("Eğitmen tercihiniz güncellendi.")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Listemden çıkar" }));
    await waitFor(() => {
      expect(api.DELETE).toHaveBeenCalledWith(
        "/api/v1/courses/{course_id}/demand",
        { params: { path: { course_id: 1 } } },
      );
    });
    expect(await screen.findByText("Ders listenizden çıkarıldı.")).toBeTruthy();
  });

  it("clears removal feedback when the selected course changes in master-detail", async () => {
    const secondCourse: CourseDetail = {
      ...DETAIL_NOT_IN_LIST,
      id: 2,
      code: "MAT 103",
      name: "Matematik I",
    };
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });
    vi.mocked(api.GET).mockImplementation((async (
      _path: string,
      init?: { params?: { path?: { course_id?: number } } },
    ) => {
      const id = init?.params?.path?.course_id;
      return {
        data: id === 2 ? secondCourse : DETAIL_IN_LIST,
        response: { status: 200, ok: true },
      };
    }) as never);
    vi.mocked(api.DELETE).mockResolvedValue({
      data: undefined,
      error: undefined,
      response: { status: 204, ok: true },
    } as never);

    function renderSelected(courseId: number) {
      return (
        <QueryClientProvider client={queryClient}>
          <MemoryRouter>
            <CourseDetailContent courseIdOverride={courseId} />
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    const view = render(renderSelected(1));
    expect(await screen.findByText("BLG 411E")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Listemden çıkar" }));
    expect(await screen.findByText("Ders listenizden çıkarıldı.")).toBeTruthy();

    view.rerender(renderSelected(2));
    expect(await screen.findByText("MAT 103")).toBeTruthy();
    expect(screen.queryByText("Ders listenizden çıkarıldı.")).toBeNull();
  });

  it("displays 422 SECTION_INVALID and 403 FORBIDDEN errors", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_NOT_IN_LIST,
      response: { status: 200, ok: true },
    } as never);
    vi.mocked(api.PUT)
      .mockResolvedValueOnce({
        error: {
          error: {
            code: "SECTION_INVALID",
            message: "99999 CRN'li şube bu dersin aktif şubeleri arasında yok.",
          },
        },
        response: { status: 422, ok: false },
      } as never)
      .mockResolvedValueOnce({
        error: { error: { code: "FORBIDDEN", message: "Forbidden" } },
        response: { status: 403, ok: false },
      } as never);

    renderDetail("/courses/1");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));
    expect(
      await screen.findByText(
        "99999 CRN'li şube bu dersin aktif şubeleri arasında yok.",
      ),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Almak istiyorum" }));
    expect(
      await screen.findByText(
        "Bu işlem yalnızca öğrenci hesapları için kullanılabilir.",
      ),
    ).toBeTruthy();
  });

  it("disables action buttons while mutation is pending (MT-US03-08)", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      data: DETAIL_IN_LIST,
      response: { status: 200, ok: true },
    } as never);

    let resolvePut: ((val: unknown) => void) | undefined;
    vi.mocked(api.PUT).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePut = resolve;
        }) as never,
    );

    renderDetail("/courses/1");
    expect(await screen.findByText("BLG 411E")).toBeTruthy();

    const saveBtn = screen.getByRole("button", {
      name: "Tercihi güncelle",
    }) as HTMLButtonElement;
    const removeBtn = screen.getByRole("button", {
      name: "Listemden çıkar",
    }) as HTMLButtonElement;

    fireEvent.click(saveBtn);
    await waitFor(() => {
      expect(saveBtn.disabled).toBe(true);
      expect(removeBtn.disabled).toBe(true);
    });

    resolvePut?.({
      data: {
        course_id: 1,
        code: "BLG 411E",
        name: "Yazılım Mühendisliği",
        is_active: true,
        crn: "21345",
        instructor: "Ayşe Yılmaz",
        demand_count: 15,
      },
      response: { status: 200, ok: true },
    });

    await waitFor(() => {
      expect(saveBtn.disabled).toBe(false);
    });
  });

  it("handles 404 COURSE_NOT_FOUND and preserves /embed back link", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({
      error: {
        error: { code: "COURSE_NOT_FOUND", message: "Ders bulunamadı." },
      },
      response: { status: 404, ok: false },
    } as never);

    renderDetail("/embed/courses/999");

    expect(await screen.findByText("Ders bulunamadı.")).toBeTruthy();
    const backLink = screen.getByRole("link", { name: "Ders kataloğuna dön" });
    expect(backLink.getAttribute("href")).toBe("/embed/courses");
  });
});
