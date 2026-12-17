/* @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { authApi } from "../api";
import { ResendVerification } from "./ResendVerification";

vi.mock("../api", () => ({ authApi: { POST: vi.fn() } }));

afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());

describe("ResendVerification", () => {
  it("appends the spam folder warning to the API success message", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      data: {
        message: "Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi.",
      },
    } as never);

    render(<ResendVerification email="ayse@itu.edu.tr" />);
    fireEvent.click(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));

    expect(
      await screen.findByText(
        /Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi\. Gelen kutunuzda yoksa Gereksiz \(spam\) klasörüne de bakın\./,
      ),
    ).toBeTruthy();
  });

  it("shows the fallback message with the spam folder warning when the API omits message", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      data: {},
    } as never);

    render(<ResendVerification email="ayse@itu.edu.tr" />);
    fireEvent.click(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));

    expect(
      await screen.findByText(
        /Doğrulama linki gönderildi\. Gelen kutunuzda yoksa Gereksiz \(spam\) klasörüne de bakın\./,
      ),
    ).toBeTruthy();
  });

  it("does not append the spam folder warning when resending fails", async () => {
    vi.mocked(authApi.POST).mockResolvedValueOnce({
      error: { error: { code: "RATE_LIMITED", message: "Too many requests" } },
    } as never);

    render(<ResendVerification email="ayse@itu.edu.tr" />);
    fireEvent.click(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByText(/Gereksiz \(spam\)/)).toBeNull();
  });
});
