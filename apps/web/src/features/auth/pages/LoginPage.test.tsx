/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Navigate, RouterProvider, createMemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { authApi } from "../api";
import { getAccessToken, setTokens } from "../storage";
import { AccountPage } from "./AccountPage";
import { LoginPage } from "./LoginPage";

vi.mock("../api", () => ({ authApi: { POST: vi.fn(), GET: vi.fn(), logout: vi.fn() } }));

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
});

function signIn() {
  setTokens({ accessToken: "test-access-token", refreshToken: "test-refresh-token" });
}

function renderRoutes(initialUrl: string, account = <div>Hesabım ekranı</div>) {
  const router = createMemoryRouter(
    [
      { path: "/", element: <Navigate to="/auth/login" replace /> },
      { path: "/onceki", element: <div>Önceki sayfa</div> },
      { path: "/auth/login", element: <LoginPage /> },
      { path: "/auth/account", element: account },
    ],
    { initialEntries: [initialUrl] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

describe("LoginPage", () => {
  it("shows the resend button when the API returns EMAIL_NOT_VERIFIED", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      error: { error: { code: "EMAIL_NOT_VERIFIED", message: "Email not verified" } },
    } as never);

    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByLabelText(/ITU e-posta adresi/), {
      target: { value: "ayse@itu.edu.tr" },
    });
    fireEvent.change(screen.getByLabelText(/^Şifre/), {
      target: { value: "correct-horse" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Giriş yap" }));

    expect(
      await screen.findByRole("button", { name: "Doğrulama linkini yeniden gönder" }),
    ).toBeTruthy();
  });

  it("unlocks the form when the server is unreachable", async () => {
    vi.mocked(authApi.POST).mockRejectedValueOnce(new TypeError("Failed to fetch"));

    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByLabelText(/ITU e-posta adresi/), {
      target: { value: "ayse@itu.edu.tr" },
    });
    fireEvent.change(screen.getByLabelText(/^Şifre/), {
      target: { value: "correct-horse" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Giriş yap" }));

    expect(await screen.findByText(/Sunucuya ulaşılamadı/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Giriş yap" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("oturum açıkken /auth/login Hesabım ekranına yönlendirir ve formu göstermez", async () => {
    signIn();
    const router = renderRoutes("/auth/login");

    expect(await screen.findByText("Hesabım ekranı")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/auth/account");
    expect(screen.queryByRole("button", { name: "Giriş yap" })).toBeNull();
  });

  it("oturum açıkken / Hesabım ekranına yönlendirir", async () => {
    signIn();
    const router = renderRoutes("/");

    expect(await screen.findByText("Hesabım ekranı")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/auth/account");
    expect(screen.queryByLabelText(/ITU e-posta adresi/)).toBeNull();
  });

  it("oturum yokken giriş formu görünür", () => {
    const router = renderRoutes("/auth/login");

    expect(screen.getByRole("button", { name: "Giriş yap" })).toBeTruthy();
    expect(router.state.location.pathname).toBe("/auth/login");
  });

  it("süresi dolmuş oturumda forma döner ve yönlendirme döngüsüne girmez", async () => {
    signIn();
    vi.mocked(authApi.GET).mockResolvedValueOnce({
      error: { error: { code: "UNAUTHORIZED", message: "Oturum süresi doldu." } },
      response: { status: 401 },
    } as never);

    const router = renderRoutes("/auth/login", <AccountPage />);

    expect(await screen.findByRole("button", { name: "Giriş yap" })).toBeTruthy();
    expect(router.state.location.pathname).toBe("/auth/login");
    expect(getAccessToken()).toBeNull();
    expect(authApi.GET).toHaveBeenCalledTimes(1);
  });

  it("geri tuşu kullanıcıyı yeniden giriş sayfasına düşürmez", async () => {
    signIn();
    const router = createMemoryRouter(
      [
        { path: "/onceki", element: <div>Önceki sayfa</div> },
        { path: "/auth/login", element: <LoginPage /> },
        { path: "/auth/account", element: <div>Hesabım ekranı</div> },
      ],
      { initialEntries: ["/onceki", "/auth/login"], initialIndex: 1 },
    );
    render(<RouterProvider router={router} />);

    expect(await screen.findByText("Hesabım ekranı")).toBeTruthy();
    expect(router.state.historyAction).toBe("REPLACE");

    await router.navigate(-1);

    expect(await screen.findByText("Önceki sayfa")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/onceki");
    expect(screen.queryByRole("button", { name: "Giriş yap" })).toBeNull();
  });
});
