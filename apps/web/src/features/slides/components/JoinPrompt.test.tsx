/* @vitest-environment jsdom */
/** #460: internet yokken "Topluluğa katıl" beklemeye alınmaz; uygulamanın gerçek `AppProviders`'ı ile. */
import { onlineManager } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { RouterProvider, createMemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { community, fail, ok, signIn, signOut } from "../testUtils";

const { GET, PUT } = vi.hoisted(() => ({ GET: vi.fn(), PUT: vi.fn() }));
vi.mock("../../../app/api", () => ({ api: { GET, PUT, POST: vi.fn() } }));

const DOCS = "/api/v1/slides/courses/{course_id}/documents";
const OFFLINE_ERROR = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

let connected = true;

function goOffline() {
  connected = false;
  act(() => onlineManager.setOnline(false));
}

function goOnline() {
  connected = true;
  act(() => onlineManager.setOnline(true));
}

async function openDocuments() {
  // Her test kendi QueryClient'ıyla başlasın; `AppProviders` onu modül düzeyinde kurar.
  vi.resetModules();
  const { AppProviders } = await import("../../../app/providers");
  const { default: routes } = await import("../routes");
  const router = createMemoryRouter(
    routes.map((route) => ({ path: `/${route.path}`, element: route.element })),
    { initialEntries: ["/slides/courses/42"] },
  );
  render(
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>,
  );
  await screen.findByRole("button", { name: "Topluluğa katıl" });
}

const button = () => screen.getByRole<HTMLButtonElement>("button", { name: "Topluluğa katıl" });

describe("JoinPrompt: çevrimdışı", () => {
  beforeEach(() => {
    connected = true;
    signIn();
    GET.mockImplementation(async (path: string) => {
      if (!connected) throw new TypeError("Failed to fetch");
      return path === DOCS ? fail(403, "NOT_COMMUNITY_MEMBER") : ok({ ...community, is_member: false });
    });
    PUT.mockImplementation(async () => {
      if (!connected) throw new TypeError("Failed to fetch");
      return ok({ ...community, is_member: true });
    });
  });

  afterEach(() => {
    cleanup();
    signOut();
    onlineManager.setOnline(true);
    vi.resetAllMocks();
  });

  it("ağ hatasını gösterir, düğme açılır ve sayfadaki içerik kalır", async () => {
    await openDocuments();
    await screen.findByRole("heading", { name: /BLG 101E/ });
    goOffline();
    fireEvent.click(button());

    expect(await screen.findByText(OFFLINE_ERROR)).toBeTruthy();
    await waitFor(() => expect(button().disabled).toBe(false));
    expect(screen.getByRole("heading", { name: /BLG 101E/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull();
  });

  it("bağlantı gelince kendiliğinden katılmaz; yeniden basınca katılır", async () => {
    await openDocuments();
    await screen.findByRole("heading", { name: /BLG 101E/ });
    goOffline();
    fireEvent.click(button());
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));

    goOnline();
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(PUT).not.toHaveBeenCalled();

    fireEvent.click(button());
    await waitFor(() => expect(PUT).toHaveBeenCalledTimes(1));
  });

  it("sayfanın topluluk okuması beklemedeyken de hatayı gösterir", async () => {
    // Topluluk okuması yarıda kopar ve yeniden denemesi bağlantı gelene kadar bekler.
    let drop = () => {};
    const online = GET.getMockImplementation()!;
    GET.mockImplementation((path: string) =>
      path === DOCS || !connected
        ? online(path)
        : new Promise((_, reject) => {
            drop = () => reject(new TypeError("Failed to fetch"));
          }),
    );
    await openDocuments();
    goOffline();
    await act(async () => drop());
    fireEvent.click(button());

    expect(await screen.findByText(OFFLINE_ERROR)).toBeTruthy();
    expect(button().disabled).toBe(false);
  });
});
