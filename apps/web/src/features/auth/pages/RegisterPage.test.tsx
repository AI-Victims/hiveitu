/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { authApi } from "../api";
import { RegisterPage } from "./RegisterPage";

vi.mock("../api", () => ({ authApi: { POST: vi.fn() } }));

afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());

function fillAndSubmit() {
  render(
    <MemoryRouter>
      <RegisterPage />
    </MemoryRouter>,
  );
  fireEvent.change(screen.getByLabelText(/Ad ve soyad/), {
    target: { value: "Ayşe Yılmaz" },
  });
  fireEvent.change(screen.getByLabelText(/ITU e-posta adresi/), {
    target: { value: "ayse@itu.edu.tr" },
  });
  fireEvent.change(screen.getByLabelText(/^Şifre/), {
    target: { value: "correct-horse" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Kayıt ol" }));
}

describe("RegisterPage", () => {
  it("shows the spam folder warning after successful registration", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      data: { verification_email_sent: true },
    } as never);

    fillAndSubmit();

    expect(
      await screen.findByText(
        /Hesabınız oluşturuldu\. Doğrulama linki e-postanıza gönderildi; gelen kutunuzda yoksa Gereksiz \(spam\) klasörüne de bakın\./,
      ),
    ).toBeTruthy();
    expect(screen.queryByText(/gönderilemedi/)).toBeNull();
  });

  it("shows a warning when registration succeeds but the verification email is not sent", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      data: { verification_email_sent: false },
    } as never);

    fillAndSubmit();

    expect(
      await screen.findByText(
        /Hesabınız oluşturuldu ancak doğrulama e-postası şu anda gönderilemedi/,
      ),
    ).toBeTruthy();
    expect(screen.queryByText(/Doğrulama linki e-postanıza gönderildi/)).toBeNull();
    expect(
      screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }),
    ).toBeTruthy();
  });

  it("shows the spam folder warning after resending the verification link", async () => {
    vi.mocked(authApi.POST)
      .mockResolvedValueOnce({
        data: { verification_email_sent: true },
      } as never)
      .mockResolvedValueOnce({
        data: {
          message: "Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi.",
        },
      } as never);

    fillAndSubmit();

    expect(
      await screen.findByText(
        /Hesabınız oluşturuldu\. Doğrulama linki e-postanıza gönderildi; gelen kutunuzda yoksa Gereksiz \(spam\) klasörüne de bakın\./,
      ),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));

    expect(
      await screen.findByText(
        /Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi\. Gelen kutunuzda yoksa Gereksiz \(spam\) klasörüne de bakın\./,
      ),
    ).toBeTruthy();
  });
});
