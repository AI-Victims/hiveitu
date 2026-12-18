/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "./AppShell";

function TestBadge() {
  return <span data-testid="nav-badge">3 okunmamış</span>;
}

vi.mock("./featureRoutes", () => ({
  featureRoutes: [
    { path: "listings", element: <div />, navLabel: "İlanlar" },
    { path: "notifications", element: <div />, navLabel: "Bildirimler", navBadge: TestBadge },
    { path: "listings/new", element: <div /> },
  ],
}));

function renderShell() {
  return render(
    <MemoryRouter>
      <AppShell />
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
});

describe("AppShell nav badge", () => {
  it("üst menüde rozeti yalnızca navBadge verilen öğede, etiketin yanında çizer", () => {
    renderShell();

    const notifications = screen.getByRole("link", { name: /Bildirimler/ });
    expect(within(notifications).getByTestId("nav-badge")).toBeTruthy();
    expect(notifications.textContent).toBe("Bildirimler3 okunmamış");

    const listings = screen.getByRole("link", { name: "İlanlar" });
    expect(within(listings).queryByTestId("nav-badge")).toBeNull();
    expect(screen.getAllByTestId("nav-badge")).toHaveLength(1);
  });

  it("yan menüde (Drawer) de rozeti etiketle birlikte çizer", () => {
    renderShell();

    // jsdom, düğmeyi masaüstü kuralı (`md: none`) yüzünden gizli sayıyor; bu yüzden
    // etiketiyle bulunuyor. Drawer açıkken üst menü aria-hidden olduğu için de
    // bağlantılar `hidden: true` ile aranıyor.
    fireEvent.click(screen.getByLabelText("Menüyü aç"));

    const links = screen.getAllByRole("link", { name: /Bildirimler/, hidden: true });
    expect(links).toHaveLength(2);
    for (const link of links) {
      expect(within(link).getByTestId("nav-badge")).toBeTruthy();
      expect(link.textContent).toContain("Bildirimler");
    }
    const listingLinks = screen.getAllByRole("link", { name: "İlanlar", hidden: true });
    expect(listingLinks).toHaveLength(2);
    for (const link of listingLinks) {
      expect(within(link).queryByTestId("nav-badge")).toBeNull();
    }
  });

  it("navLabel olmayan route'ları menüye koymaz", () => {
    renderShell();
    expect(screen.queryByRole("link", { name: /listings\/new/ })).toBeNull();
    expect(screen.getAllByRole("link")).toHaveLength(2);
  });
});
