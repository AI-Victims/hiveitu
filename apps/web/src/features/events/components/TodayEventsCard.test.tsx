/* @vitest-environment jsdom */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { api } from "../../../app/api";
import { localIso, makeEvent } from "../testFixtures";
import { TodayEventsCard } from "./TodayEventsCard";

vi.mock("../../../app/api", () => ({ api: { GET: vi.fn() } }));

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 11, 23, 12, 0));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.clearAllMocks();
});

function renderCard() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <TodayEventsCard />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

it("bugünün aralığını ister ve etkinlikleri saatleriyle bağlantı olarak listeler (#367)", async () => {
  const event = makeEvent({
    id: 9,
    title: "Öğle Söyleşisi",
    starts_at: localIso(2026, 11, 23, 13, 0),
    ends_at: localIso(2026, 11, 23, 14, 0),
  });
  vi.mocked(api.GET).mockResolvedValue({ data: { items: [event], next_cursor: null } } as never);

  renderCard();

  const link = await screen.findByRole("link", { name: /Öğle Söyleşisi/ });
  expect(link.getAttribute("href")).toBe("/events/9");
  expect(link.textContent).toContain("13:00–14:00");
  expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/events", {
    params: {
      query: {
        limit: 100,
        from: new Date(2026, 11, 23).toISOString(),
        to: new Date(2026, 11, 24).toISOString(),
      },
    },
  });
});

it("bugün etkinlik yoksa bunu söyler", async () => {
  vi.mocked(api.GET).mockResolvedValue({ data: { items: [], next_cursor: null } } as never);
  renderCard();
  expect(await screen.findByText("Bugün etkinlik yok.")).toBeTruthy();
});

it("gece yarısı geçince ertesi günün aralığını ister", async () => {
  vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
  vi.setSystemTime(new Date(2026, 11, 23, 23, 59));
  vi.mocked(api.GET).mockResolvedValue({ data: { items: [], next_cursor: null } } as never);

  renderCard();
  await vi.waitFor(() => expect(vi.mocked(api.GET)).toHaveBeenCalledTimes(1));

  await vi.advanceTimersByTimeAsync(60_000);

  await vi.waitFor(() =>
    expect(vi.mocked(api.GET)).toHaveBeenLastCalledWith("/api/v1/events", {
      params: {
        query: expect.objectContaining({
          from: new Date(2026, 11, 24).toISOString(),
          to: new Date(2026, 11, 25).toISOString(),
        }),
      },
    }),
  );
});
