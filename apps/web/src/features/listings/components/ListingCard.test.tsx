/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ListingOut } from "../form";
import { ListingCard } from "./ListingCard";

afterEach(cleanup);

function makeListing(overrides: Partial<ListingOut> = {}): ListingOut {
  return {
    id: 12,
    category: "sport",
    title: "Basketbol maçı",
    description: "3v3 maç",
    place: "Ayazağa Spor Salonu",
    starts_at: "2030-08-20T15:00:00Z",
    capacity: 10,
    participant_count: 8,
    status: "active",
    is_removed: false,
    author: { id: 3, full_name: "Can Kaya" },
    can_manage: false,
    is_participant: false,
    participants: null,
    created_at: "2030-08-01T10:00:00Z",
    updated_at: "2030-08-01T10:00:00Z",
    ...overrides,
  };
}

describe("ListingCard", () => {
  it("renders occupancy and allows 1-step join for eligible students", () => {
    const onJoin = vi.fn();
    render(
      <MemoryRouter>
        <ListingCard listing={makeListing()} canParticipate onJoin={onJoin} />
      </MemoryRouter>,
    );

    expect(screen.getByText("Doluluk: 8/10")).toBeTruthy();
    expect(screen.getByText("2 boş yer")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Katıl" }));
    expect(onJoin).toHaveBeenCalledWith(12);
  });

  it("shows leave button when already a participant and disables join when full", () => {
    const onLeave = vi.fn();
    const { rerender } = render(
      <MemoryRouter>
        <ListingCard
          listing={makeListing({ is_participant: true })}
          canParticipate
          onLeave={onLeave}
        />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Ayrıl" }));
    expect(onLeave).toHaveBeenCalledWith(12);

    rerender(
      <MemoryRouter>
        <ListingCard
          listing={makeListing({ participant_count: 10, capacity: 10 })}
          canParticipate
        />
      </MemoryRouter>,
    );

    expect(screen.getByText("Doluluk: 10/10")).toBeTruthy();
    const fullBtn = screen.getByRole("button", { name: "Dolu" }) as HTMLButtonElement;
    expect(fullBtn.disabled).toBe(true);
  });

  it("hides join button on cancelled listings and for non-student users", () => {
    const { rerender } = render(
      <MemoryRouter>
        <ListingCard listing={makeListing({ status: "cancelled" })} canParticipate />
      </MemoryRouter>,
    );

    expect(screen.getByText("İptal edildi")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Katıl" })).toBeNull();

    rerender(
      <MemoryRouter>
        <ListingCard listing={makeListing()} canParticipate={false} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("button", { name: "Katıl" })).toBeNull();
    expect(screen.getByRole("link", { name: "Detay" })).toBeTruthy();
  });
});
