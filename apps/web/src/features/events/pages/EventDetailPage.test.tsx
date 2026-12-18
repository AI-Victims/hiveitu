/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { hasSession } from "../../auth";
import { LIBRARY, localIso, makeEvent, toEventLocation } from "../testFixtures";
import type { EventOut } from "../types";
import { EventDetailPage } from "./EventDetailPage";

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

function mockDetail(event: EventOut) {
  vi.mocked(api.GET).mockResolvedValue({ data: event } as never);
}

function renderDetail(eventId = "501") {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[`/events/${eventId}`]}>
          <Routes>
            <Route path="/events" element={<div>Etkinlik listesi</div>} />
            <Route path="/events/:eventId" element={<EventDetailPage />} />
            <Route path="/events/:eventId/edit" element={<div>Düzenleme sayfası</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  };
}

const BASE = makeEvent({
  id: 501,
  title: "Algoritma Atölyesi",
  description: "Dinamik programlama pratiği.",
  starts_at: localIso(2026, 11, 21, 10, 0),
  ends_at: localIso(2026, 11, 21, 12, 0),
  club: { id: 10, name: "İTÜ ACM" },
  location: toEventLocation(LIBRARY),
});

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(hasSession).mockReturnValue(true);
});

describe("EventDetailPage", () => {
  it("shows the event details without manage actions for regular users", async () => {
    mockDetail(BASE);
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Algoritma Atölyesi" })).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/api/v1/events/{event_id}", {
      params: { path: { event_id: 501 } },
    });
    expect(screen.getByText("İTÜ ACM")).toBeTruthy();
    expect(screen.getByText(LIBRARY.name)).toBeTruthy();
    expect(screen.getByText("Pazartesi, 21 Aralık 2026 · 10:00–12:00")).toBeTruthy();
    expect(screen.getByText("Dinamik programlama pratiği.")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Düzenle" })).toBeNull();
    expect(screen.queryByRole("button", { name: "İptal et" })).toBeNull();
  });

  it("lets a manager cancel after confirming", async () => {
    mockDetail({ ...BASE, can_manage: true });
    vi.mocked(api.POST).mockResolvedValueOnce({
      data: { ...BASE, can_manage: true, status: "cancelled" },
    } as never);
    const { client } = renderDetail();
    const invalidate = vi.spyOn(client, "invalidateQueries");

    const edit = await screen.findByRole("link", { name: "Düzenle" });
    expect(edit.getAttribute("href")).toBe("/events/501/edit");

    fireEvent.click(screen.getByRole("button", { name: "İptal et" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).toContain("iptal etmek istediğinize emin misiniz");

    fireEvent.click(screen.getByRole("button", { name: "Vazgeç" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(api.POST).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "İptal et" }));
    fireEvent.click(await screen.findByRole("button", { name: "Evet, iptal et" }));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/v1/events/{event_id}/cancel", {
        params: { path: { event_id: 501 } },
      });
    });
    expect(await screen.findByText("Bu etkinlik iptal edildi.")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Düzenle" })).toBeNull();
    expect(screen.queryByRole("button", { name: "İptal et" })).toBeNull();
    expect(invalidate).toHaveBeenCalledWith(
      expect.objectContaining({ queryKey: ["events", "list"] }),
    );
  });

  it("shows the API error when cancelling fails", async () => {
    mockDetail({ ...BASE, can_manage: true });
    vi.mocked(api.POST).mockResolvedValueOnce({
      error: { error: { code: "NOT_CLUB_REPRESENTATIVE", message: "Forbidden" } },
      response: { status: 403 },
    } as never);
    renderDetail();

    fireEvent.click(await screen.findByRole("button", { name: "İptal et" }));
    fireEvent.click(await screen.findByRole("button", { name: "Evet, iptal et" }));

    expect(
      await screen.findByText("Bu kulüp adına etkinlik yönetme yetkiniz yok."),
    ).toBeTruthy();
  });

  it("reloads the event when it was already cancelled elsewhere", async () => {
    mockDetail({ ...BASE, can_manage: true });
    vi.mocked(api.POST).mockImplementationOnce((() => {
      mockDetail({ ...BASE, can_manage: true, status: "cancelled" });
      return Promise.resolve({
        error: { error: { code: "EVENT_CANCELLED", message: "Cancelled" } },
        response: { status: 409 },
      });
    }) as never);
    renderDetail();

    fireEvent.click(await screen.findByRole("button", { name: "İptal et" }));
    fireEvent.click(await screen.findByRole("button", { name: "Evet, iptal et" }));

    expect(await screen.findByText("Bu etkinlik iptal edildi.")).toBeTruthy();
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "İptal et" })).toBeNull();
    });
    expect(screen.queryByRole("link", { name: "Düzenle" })).toBeNull();
  });

  it("shows the cancelled state without manage actions", async () => {
    mockDetail({ ...BASE, can_manage: true, status: "cancelled" });
    renderDetail();

    expect(await screen.findByText("Bu etkinlik iptal edildi.")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Düzenle" })).toBeNull();
    expect(screen.queryByRole("button", { name: "İptal et" })).toBeNull();
  });

  it("maps EVENT_NOT_FOUND to a Turkish message", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      error: { error: { code: "EVENT_NOT_FOUND", message: "Not found" } },
      response: { status: 404 },
    } as never);
    renderDetail("999");

    expect(await screen.findByText("Etkinlik bulunamadı.")).toBeTruthy();
  });

  it("rejects an invalid event id without calling the API", () => {
    renderDetail("abc");

    expect(screen.getByText("Geçersiz etkinlik numarası.")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});
