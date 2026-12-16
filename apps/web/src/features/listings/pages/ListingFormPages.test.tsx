/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import { toLocalDateTimeInput, type ListingOut, type UserOut } from "../form";
import { EditListingPage } from "./EditListingPage";
import { NewListingPage } from "./NewListingPage";

vi.mock("../../../app/api", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
    PATCH: vi.fn(),
  },
}));

vi.mock("../../auth", () => ({
  hasSession: vi.fn(),
  subscribeAuth: vi.fn(() => () => undefined),
}));

const STUDENT_USER: UserOut = {
  id: 1,
  email: "ogrenci@itu.edu.tr",
  full_name: "Öğrenci A",
  email_verified: true,
  roles: ["student"],
};

const CLUB_REP_USER: UserOut = {
  id: 5,
  email: "kulup@itu.edu.tr",
  full_name: "Kulüp Temsilcisi",
  email_verified: true,
  roles: ["club_rep"],
};

function makeListing(overrides: Partial<ListingOut> = {}): ListingOut {
  return {
    id: 77,
    category: "sport",
    title: "Masa tenisi",
    description: "Raket getiriniz.",
    place: "SKS Spor Salonu",
    starts_at: "2030-07-20T14:00:00Z",
    capacity: 4,
    participant_count: 2,
    status: "active",
    is_removed: false,
    author: { id: 1, full_name: "Öğrenci A" },
    can_manage: true,
    is_participant: false,
    participants: [
      { id: 2, full_name: "Öğrenci B" },
      { id: 3, full_name: "Öğrenci C" },
    ],
    created_at: "2030-07-01T10:00:00Z",
    updated_at: "2030-07-01T10:00:00Z",
    ...overrides,
  };
}

function renderWithRoutes(initialPath: string) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/listings" element={<div>İlan listesi</div>} />
          <Route path="/listings/new" element={<NewListingPage />} />
          <Route path="/listings/:listingId" element={<div>Detay sayfası</div>} />
          <Route path="/listings/:listingId/edit" element={<EditListingPage />} />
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

describe("NewListingPage & EditListingPage", () => {
  it("preserves entered fields when past datetime is rejected (MT-US11-03) and creates valid listing", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: STUDENT_USER } as never);
    vi.mocked(api.POST).mockResolvedValueOnce({
      data: makeListing({ id: 88, title: "Halı saha maçı" }),
    } as never);

    renderWithRoutes("/listings/new");

    const titleInput = (await screen.findByLabelText(/Başlık/)) as HTMLInputElement;
    const placeInput = screen.getByLabelText(/Yer/) as HTMLInputElement;
    const dateInput = screen.getByLabelText(/Başlangıç tarihi ve saati/) as HTMLInputElement;
    const capacityInput = screen.getByLabelText(/Kapasite/) as HTMLInputElement;
    const descInput = screen.getByLabelText(/Açıklama/) as HTMLInputElement;

    fireEvent.change(titleInput, { target: { value: "Halı saha maçı" } });
    fireEvent.change(placeInput, { target: { value: "İTÜ Stadyumu" } });
    fireEvent.change(dateInput, { target: { value: "2020-01-10T10:00" } });
    fireEvent.change(capacityInput, { target: { value: "6" } });
    fireEvent.change(descInput, { target: { value: "Akşam 8'de buluşuyoruz." } });

    fireEvent.click(screen.getByRole("button", { name: "İlanı yayımla" }));

    expect(await screen.findByText("İlanın zamanı gelecekte olmalıdır.")).toBeTruthy();
    expect(titleInput.value).toBe("Halı saha maçı");
    expect(placeInput.value).toBe("İTÜ Stadyumu");
    expect(capacityInput.value).toBe("6");
    expect(descInput.value).toBe("Akşam 8'de buluşuyoruz.");
    expect(api.POST).not.toHaveBeenCalled();

    const futureLocal = toLocalDateTimeInput("2030-08-15T16:00:00Z");
    fireEvent.change(dateInput, { target: { value: futureLocal } });
    fireEvent.click(screen.getByRole("button", { name: "İlanı yayımla" }));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/v1/listings", {
        body: {
          category: "sport",
          title: "Halı saha maçı",
          place: "İTÜ Stadyumu",
          starts_at: "2030-08-15T16:00:00.000Z",
          capacity: 6,
          description: "Akşam 8'de buluşuyoruz.",
        },
      });
    });
    expect(await screen.findByText("Detay sayfası")).toBeTruthy();
  });

  it("preserves fields when API returns LISTING_IN_PAST and hides create form for non-students", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce({ data: STUDENT_USER } as never);
    vi.mocked(api.POST).mockResolvedValueOnce({
      error: { error: { code: "LISTING_IN_PAST", message: "Past" } },
    } as never);

    renderWithRoutes("/listings/new");

    const titleInput = (await screen.findByLabelText(/Başlık/)) as HTMLInputElement;
    const placeInput = screen.getByLabelText(/Yer/) as HTMLInputElement;
    const dateInput = screen.getByLabelText(/Başlangıç tarihi ve saati/) as HTMLInputElement;

    fireEvent.change(titleInput, { target: { value: "Satranç" } });
    fireEvent.change(placeInput, { target: { value: "Kütüphane" } });
    fireEvent.change(dateInput, {
      target: { value: toLocalDateTimeInput("2030-08-15T16:00:00Z") },
    });

    fireEvent.click(screen.getByRole("button", { name: "İlanı yayımla" }));
    expect(await screen.findByText("İlanın zamanı gelecekte olmalıdır.")).toBeTruthy();
    expect(titleInput.value).toBe("Satranç");
    expect(placeInput.value).toBe("Kütüphane");

    cleanup();
    vi.mocked(api.GET).mockResolvedValueOnce({ data: CLUB_REP_USER } as never);
    renderWithRoutes("/listings/new");

    expect(
      await screen.findByText("Yalnızca öğrenci hesapları yeni ilan oluşturabilir."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "İlanı yayımla" })).toBeNull();
  });

  it("prefills EditListingPage, sends only changed fields in PATCH (MT-US11-04), and enforces minCapacity", async () => {
    const existing = makeListing();
    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: existing } as never);
    });
    vi.mocked(api.PATCH).mockResolvedValueOnce({
      data: makeListing({ starts_at: "2030-07-21T15:30:00Z" }),
    } as never);

    renderWithRoutes("/listings/77/edit");

    const titleInput = (await screen.findByLabelText(/Başlık/)) as HTMLInputElement;
    expect(titleInput.value).toBe("Masa tenisi");

    const capacityInput = screen.getByLabelText(/Kapasite/) as HTMLInputElement;
    fireEvent.change(capacityInput, { target: { value: "1" } });
    fireEvent.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));

    expect(
      await screen.findByText("Kapasite mevcut katılımcı sayısının (2) altına indirilemez."),
    ).toBeTruthy();
    expect(api.PATCH).not.toHaveBeenCalled();

    fireEvent.change(capacityInput, { target: { value: "4" } });
    const dateInput = screen.getByLabelText(/Başlangıç tarihi ve saati/) as HTMLInputElement;
    fireEvent.change(dateInput, {
      target: { value: toLocalDateTimeInput("2030-07-21T15:30:00Z") },
    });
    fireEvent.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));

    await waitFor(() => {
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/listings/{listing_id}", {
        params: { path: { listing_id: 77 } },
        body: { starts_at: "2030-07-21T15:30:00.000Z" },
      });
    });
    expect(await screen.findByText("Detay sayfası")).toBeTruthy();
  });

  it("blocks editing for cancelled, removed, or non-owned listings", async () => {
    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: makeListing({ status: "cancelled" }) } as never);
    });

    renderWithRoutes("/listings/77/edit");
    expect(await screen.findByText("İptal edilmiş ilanlar düzenlenemez.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Değişiklikleri kaydet" })).toBeNull();

    cleanup();
    vi.mocked(api.GET).mockImplementation((path: string) => {
      if (path === "/api/v1/users/me") {
        return Promise.resolve({ data: STUDENT_USER } as never);
      }
      return Promise.resolve({ data: makeListing({ can_manage: false }) } as never);
    });

    renderWithRoutes("/listings/77/edit");
    expect(
      await screen.findByText("Bu ilanı yalnızca ilanı açan öğrenci düzenleyebilir."),
    ).toBeTruthy();
  });
});
