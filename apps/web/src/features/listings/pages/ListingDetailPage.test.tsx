/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import type { ListingOut, UserOut } from "../form";
import { ListingDetailPage } from "./ListingDetailPage";

vi.mock("../../../app/api", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
  },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const STUDENT_USER: UserOut = {
  id: 2,
  email: "ogrenci-b@itu.edu.tr",
  full_name: "Öğrenci B",
  email_verified: true,
  roles: ["student"],
};

const ADMIN_USER: UserOut = {
  id: 99,
  email: "admin@itu.edu.tr",
  full_name: "Admin",
  email_verified: true,
  roles: ["admin"],
};

function makeDetail(overrides: Partial<ListingOut> = {}): ListingOut {
  return {
    id: 15,
    category: "game",
    title: "Catan akşamı",
    description: "4 kişilik masa oyunu",
    place: "MedC Kantin",
    starts_at: "2030-09-10T18:00:00Z",
    capacity: 3,
    participant_count: 1,
    status: "active",
    is_removed: false,
    author: { id: 1, full_name: "Öğrenci A" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: "2030-09-01T10:00:00Z",
    updated_at: "2030-09-01T10:00:00Z",
    ...overrides,
  };
}

function renderDetail(id = "15") {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/listings/${id}`]}>
        <Routes>
          <Route path="/listings" element={<div>İlan listesi</div>} />
          <Route path="/listings/:listingId" element={<ListingDetailPage />} />
          <Route path="/listings/:listingId/edit" element={<div>Düzenleme formu</div>} />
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

describe("ListingDetailPage", () => {
  it("hides participant names for non-participants and shows them after joining", async () => {
    const beforeJoin = makeDetail({ participants: null, is_participant: false });
    const afterJoin = makeDetail({
      is_participant: true,
      participant_count: 2,
      participants: [
        { id: 8, full_name: "Ali Demir" },
        { id: 2, full_name: "Öğrenci B" },
      ],
    });

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: beforeJoin } as never);
    });
    vi.mocked(api.POST).mockResolvedValueOnce({ data: afterJoin } as never);

    renderDetail("15");

    expect(await screen.findByText("Catan akşamı")).toBeTruthy();
    expect(
      screen.getByText("Katılımcı isimlerini yalnızca ilanı açan kişi ve katılımcılar görebilir."),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "İlana katıl" }));

    expect(await screen.findByText("Ali Demir")).toBeTruthy();
    expect(screen.getByText("Öğrenci B")).toBeTruthy();
    expect(screen.getByRole("button", { name: "İlandan ayrıl" })).toBeTruthy();
  });

  it("allows owner to navigate to edit and cancel listing with confirmation (MT-US11-04)", async () => {
    const owned = makeDetail({
      can_manage: true,
      participants: [{ id: 2, full_name: "Öğrenci B" }],
    });
    const cancelled = makeDetail({
      ...owned,
      status: "cancelled",
    });

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: owned } as never);
    });
    vi.mocked(api.POST).mockResolvedValueOnce({ data: cancelled } as never);

    renderDetail("15");

    expect(await screen.findByRole("link", { name: "Düzenle" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Bildir" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "İlanı iptal et" }));
    expect(
      await screen.findByText(/Bu ilanı iptal etmek istediğinize emin misiniz/),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Evet, iptal et" }));

    expect(await screen.findByText("İlan iptal edildi.")).toBeTruthy();
    expect(screen.getByText("İptal edildi")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Düzenle" })).toBeNull();
  });

  it("validates and submits listing report to POST /api/v1/reports and handles ALREADY_REPORTED", async () => {
    const detail = makeDetail();

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: detail } as never);
    });
    vi.mocked(api.POST)
      .mockResolvedValueOnce({
        error: { error: { code: "ALREADY_REPORTED", message: "Already reported" } },
      } as never)
      .mockResolvedValueOnce({
        data: {
          id: 90,
          item_type: "listing",
          item_id: 15,
          answer_version: null,
          reason: "Spam ilan",
          created_at: "2030-09-01T12:00:00Z",
        },
      } as never);

    renderDetail("15");

    fireEvent.click(await screen.findByRole("button", { name: "Bildir" }));
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));
    expect(screen.getByText("Bildirim gerekçesini yazın.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText(/Bildirim gerekçesi/), {
      target: { value: "Spam ilan" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));

    expect(await screen.findByText("Bu ilanı zaten bildirdiniz.")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Bildirimi gönder" }));
    await waitFor(() => {
      expect(api.POST).toHaveBeenLastCalledWith("/api/v1/reports", {
        body: {
          item_type: "listing",
          item_id: 15,
          reason: "Spam ilan",
        },
      });
    });

    expect(await screen.findByText("Bildiriminiz yöneticilere iletildi.")).toBeTruthy();
    const reportedBtn = (await screen.findByRole("button", {
      name: "Bildirildi",
    })) as HTMLButtonElement;
    expect(reportedBtn.disabled).toBe(true);
  });

  it("shows removed state while still allowing existing student participant to leave", async () => {
    const removed = makeDetail({
      is_removed: true,
      title: "",
      place: "",
      description: "",
      is_participant: true,
      participants: null,
    });

    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: removed } as never);
    });

    renderDetail("15");

    expect(await screen.findByText("Bu ilan bir moderatör tarafından kaldırıldı.")).toBeTruthy();
    expect(screen.getByText("Kaldırılan ilan")).toBeTruthy();
    expect(screen.getByRole("button", { name: "İlandan ayrıl" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Bildir" })).toBeNull();
  });

  it.each([
    ["shows the category image as decoration", false, 1],
    ["shows no image for a removed listing", true, 0],
  ])("%s", async (_name, isRemoved, count) => {
    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: makeDetail({ is_removed: isRemoved }) } as never);
    });

    renderDetail("15");

    await screen.findByText(isRemoved ? "Kaldırılan ilan" : "Catan akşamı");
    expect(screen.queryAllByTestId("listing-image-game")).toHaveLength(count);
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("hides join button for non-student user while keeping report available", async () => {
    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: ADMIN_USER } as never);
      }
      return Promise.resolve({ data: makeDetail() } as never);
    });

    renderDetail("15");

    expect(await screen.findByText("Catan akşamı")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "İlana katıl" })).toBeNull();
    expect(screen.getByRole("button", { name: "Bildir" })).toBeTruthy();
  });
});
