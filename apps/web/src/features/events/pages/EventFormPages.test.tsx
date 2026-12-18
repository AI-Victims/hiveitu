/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import {
  FOREIGN_CLUB,
  LIBRARY,
  LOCATIONS,
  MANAGED_CLUB,
  OTHER_MANAGED_CLUB,
  STADIUM,
  localIso,
  makeEvent,
  toEventLocation,
} from "../testFixtures";
import type { ClubOut, EventOut } from "../types";
import { EditEventPage } from "./EditEventPage";
import { NewEventPage } from "./NewEventPage";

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

function setupApi({ clubs = [], event }: { clubs?: ClubOut[]; event?: EventOut } = {}) {
  const impl = (path: string) => {
    if (path === "/api/v1/clubs") {
      return Promise.resolve({ data: { items: clubs, next_cursor: null } });
    }
    if (path === "/api/v1/locations") {
      return Promise.resolve({ data: { items: LOCATIONS, next_cursor: null } });
    }
    if (path === "/api/v1/events/{event_id}" && event) {
      return Promise.resolve({ data: event });
    }
    return Promise.reject(new Error(`unexpected path ${path}`));
  };
  vi.mocked(api.GET).mockImplementation(impl as never);
}

function DetailStub() {
  const { eventId } = useParams();
  return <div>Detay sayfası {eventId}</div>;
}

function renderAt(initialPath: string) {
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
          <Route path="/events" element={<div>Etkinlik listesi</div>} />
          <Route path="/events/new" element={<NewEventPage />} />
          <Route path="/events/:eventId" element={<DetailStub />} />
          <Route path="/events/:eventId/edit" element={<EditEventPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function field(label: RegExp): HTMLInputElement {
  return screen.getByLabelText(label) as HTMLInputElement;
}

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("NewEventPage", () => {
  it("caps the date pickers at the end of 2100", async () => {
    setupApi({ clubs: [MANAGED_CLUB] });
    renderAt("/events/new");

    await screen.findByLabelText(/Başlık/);
    expect(field(/Başlangıç/).max).toBe("2100-12-31T23:59");
    expect(field(/Bitiş/).max).toBe("2100-12-31T23:59");
  });

  it("offers only manageable clubs and all campus locations", async () => {
    setupApi({ clubs: [MANAGED_CLUB, FOREIGN_CLUB, OTHER_MANAGED_CLUB] });
    renderAt("/events/new");

    const club = (await screen.findByLabelText(/Kulüp/)) as HTMLSelectElement;
    const clubOptions = Array.from(club.querySelectorAll("option")).map((o) => o.textContent);
    expect(clubOptions).toContain(MANAGED_CLUB.name);
    expect(clubOptions).toContain(OTHER_MANAGED_CLUB.name);
    expect(clubOptions).not.toContain(FOREIGN_CLUB.name);

    const location = (await screen.findByLabelText(/Lokasyon/)) as HTMLSelectElement;
    await waitFor(() => {
      const names = Array.from(location.querySelectorAll("option")).map((o) => o.textContent);
      for (const item of LOCATIONS) {
        expect(names).toContain(item.name);
      }
    });
  });

  it("shows a message instead of the form when no club is manageable", async () => {
    setupApi({ clubs: [FOREIGN_CLUB] });
    renderAt("/events/new");

    expect(await screen.findByText("Etkinlik açabileceğiniz bir kulüp yok.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Etkinliği oluştur" })).toBeNull();
  });

  it("validates fields, then posts trimmed values and opens the new event", async () => {
    setupApi({ clubs: [MANAGED_CLUB, OTHER_MANAGED_CLUB] });
    vi.mocked(api.POST).mockResolvedValueOnce({
      data: makeEvent({ id: 55, title: "Algoritma Atölyesi" }),
    } as never);
    renderAt("/events/new");

    const submit = await screen.findByRole("button", { name: "Etkinliği oluştur" });
    fireEvent.click(submit);

    expect(await screen.findByText("Kulüp seçin.")).toBeTruthy();
    expect(screen.getByText("Lokasyon seçin.")).toBeTruthy();
    expect(screen.getByText("Başlık girin.")).toBeTruthy();
    expect(screen.getByText("Başlangıç tarihi ve saati seçin.")).toBeTruthy();
    expect(screen.getByText("Bitiş tarihi ve saati seçin.")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();

    fireEvent.change(field(/Kulüp/), { target: { value: String(OTHER_MANAGED_CLUB.id) } });
    await waitFor(() => {
      expect(
        Array.from(field(/Lokasyon/).querySelectorAll("option")).some(
          (o) => o.value === String(STADIUM.id),
        ),
      ).toBe(true);
    });
    fireEvent.change(field(/Lokasyon/), { target: { value: String(STADIUM.id) } });
    fireEvent.change(field(/Başlık/), { target: { value: "  Algoritma Atölyesi  " } });
    fireEvent.change(field(/Açıklama/), { target: { value: "  Bilgisayarınızı getirin.  " } });
    fireEvent.change(field(/Başlangıç/), { target: { value: "2026-12-21T12:00" } });
    fireEvent.change(field(/Bitiş/), { target: { value: "2026-12-21T10:00" } });
    fireEvent.click(submit);

    expect(await screen.findByText("Bitiş, başlangıçtan sonra olmalı.")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();

    fireEvent.change(field(/Bitiş/), { target: { value: "2026-12-21T14:30" } });
    fireEvent.click(submit);
    fireEvent.click(submit);

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/v1/events", {
        body: {
          club_id: OTHER_MANAGED_CLUB.id,
          location_id: STADIUM.id,
          title: "Algoritma Atölyesi",
          description: "Bilgisayarınızı getirin.",
          starts_at: new Date(2026, 11, 21, 12, 0).toISOString(),
          ends_at: new Date(2026, 11, 21, 14, 30).toISOString(),
        },
      });
    });
    expect(await screen.findByText("Detay sayfası 55")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledTimes(1);
  });

  it("shows API errors in Turkish and keeps the entered values", async () => {
    setupApi({ clubs: [MANAGED_CLUB] });
    vi.mocked(api.POST).mockResolvedValueOnce({
      error: { error: { code: "LOCATION_NOT_FOUND", message: "Location not found" } },
      response: { status: 422 },
    } as never);
    renderAt("/events/new");

    const club = (await screen.findByLabelText(/Kulüp/)) as HTMLSelectElement;
    expect(club.value).toBe(String(MANAGED_CLUB.id));
    await waitFor(() => {
      expect(field(/Lokasyon/).querySelectorAll("option").length).toBeGreaterThan(1);
    });
    fireEvent.change(field(/Lokasyon/), { target: { value: String(LIBRARY.id) } });
    fireEvent.change(field(/Başlık/), { target: { value: "Kitap Günü" } });
    fireEvent.change(field(/Başlangıç/), { target: { value: "2026-12-22T10:00" } });
    fireEvent.change(field(/Bitiş/), { target: { value: "2026-12-22T11:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Etkinliği oluştur" }));

    expect(await screen.findByText("Seçilen kampüs lokasyonu bulunamadı.")).toBeTruthy();
    expect(field(/Başlık/).value).toBe("Kitap Günü");
  });
});

describe("EditEventPage", () => {
  const original = makeEvent({
    id: 77,
    title: "Algoritma Atölyesi",
    description: "Dinamik programlama pratiği.",
    starts_at: localIso(2026, 11, 21, 10, 0),
    ends_at: localIso(2026, 11, 21, 12, 0),
    club: { id: MANAGED_CLUB.id, name: MANAGED_CLUB.name },
    location: toEventLocation(LIBRARY),
    can_manage: true,
  });

  it("prefills the form, keeps the club read-only and patches only changed fields", async () => {
    setupApi({ clubs: [MANAGED_CLUB], event: original });
    vi.mocked(api.PATCH).mockResolvedValueOnce({
      data: { ...original, title: "İleri Algoritmalar" },
    } as never);
    renderAt("/events/77/edit");

    const title = (await screen.findByLabelText(/Başlık/)) as HTMLInputElement;
    expect(title.value).toBe("Algoritma Atölyesi");
    expect(field(/Açıklama/).value).toBe("Dinamik programlama pratiği.");
    expect(field(/Başlangıç/).value).toBe("2026-12-21T10:00");
    expect(field(/Bitiş/).value).toBe("2026-12-21T12:00");
    await waitFor(() => {
      expect(field(/Lokasyon/).value).toBe(String(LIBRARY.id));
    });

    const club = field(/Kulüp/);
    expect(club.value).toBe(MANAGED_CLUB.name);
    expect(club.readOnly || club.disabled).toBe(true);

    fireEvent.change(title, { target: { value: "  İleri Algoritmalar " } });
    fireEvent.change(field(/Bitiş/), { target: { value: "2026-12-21T13:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));

    await waitFor(() => {
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/events/{event_id}", {
        params: { path: { event_id: 77 } },
        body: {
          title: "İleri Algoritmalar",
          ends_at: new Date(2026, 11, 21, 13, 0).toISOString(),
        },
      });
    });
    expect(await screen.findByText("Detay sayfası 77")).toBeTruthy();
  });

  it("reloads the event when saving fails because it was cancelled meanwhile", async () => {
    setupApi({ clubs: [MANAGED_CLUB], event: original });
    vi.mocked(api.PATCH).mockImplementationOnce((() => {
      setupApi({ clubs: [MANAGED_CLUB], event: { ...original, status: "cancelled" } });
      return Promise.resolve({
        error: { error: { code: "EVENT_CANCELLED", message: "Cancelled" } },
        response: { status: 409 },
      });
    }) as never);
    renderAt("/events/77/edit");

    fireEvent.change(await screen.findByLabelText(/Başlık/), {
      target: { value: "Yeni başlık" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));

    expect(await screen.findByText("İptal edilmiş etkinlikler düzenlenemez.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Değişiklikleri kaydet" })).toBeNull();
  });

  it("shows an error when the new end is not after the start", async () => {
    setupApi({ clubs: [MANAGED_CLUB], event: original });
    renderAt("/events/77/edit");

    await screen.findByLabelText(/Başlık/);
    fireEvent.change(field(/Bitiş/), { target: { value: "2026-12-21T09:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));

    expect(await screen.findByText("Bitiş, başlangıçtan sonra olmalı.")).toBeTruthy();
    expect(api.PATCH).not.toHaveBeenCalled();
  });

  it("does not show the form to users who cannot manage the event", async () => {
    setupApi({ event: { ...original, can_manage: false } });
    renderAt("/events/77/edit");

    expect(await screen.findByText("Bu etkinliği düzenleme yetkiniz yok.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Değişiklikleri kaydet" })).toBeNull();
  });

  it("does not show the form for cancelled events", async () => {
    setupApi({ event: { ...original, status: "cancelled" } });
    renderAt("/events/77/edit");

    expect(await screen.findByText("İptal edilmiş etkinlikler düzenlenemez.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Değişiklikleri kaydet" })).toBeNull();
  });
});
