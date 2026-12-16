/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { authApi } from "../api";
import { LoginPage } from "./LoginPage";

vi.mock("../api", () => ({ authApi: { POST: vi.fn() } }));

afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());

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
});
