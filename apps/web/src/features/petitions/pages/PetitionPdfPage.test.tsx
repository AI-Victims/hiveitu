/* @vitest-environment jsdom */
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PetitionApiError } from "../errors";
import { PetitionPdfPage } from "./PetitionPdfPage";

const mocks = vi.hoisted(() => ({ useLinkedPdf: vi.fn(), renderPdf: vi.fn() }));
vi.mock("../api", () => ({ useLinkedPdf: mocks.useLinkedPdf }));
vi.mock("../pdfRender", () => ({ renderPdf: mocks.renderPdf }));

const content = new Blob(["%PDF-1.4"], { type: "application/pdf" });

function renderPage(hash = "#anahtar") {
  return render(
    <MemoryRouter initialEntries={[`/embed/petitions/pdf${hash}`]}>
      <PetitionPdfPage />
    </MemoryRouter>,
  );
}

describe("PetitionPdfPage (#499)", () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn().mockReturnValue("blob:pdf-1");
    URL.revokeObjectURL = vi.fn();
    mocks.useLinkedPdf.mockReturnValue({ data: content, isError: false });
    mocks.renderPdf.mockImplementation(() => {
      const canvas = document.createElement("canvas");
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", "sayfa 1");
      return Promise.resolve([canvas]);
    });
  });
  afterEach(cleanup);

  it("adresteki anahtarın PDF'ini çizer ve indirme bağlantısı verir", async () => {
    renderPage();

    expect(mocks.useLinkedPdf).toHaveBeenCalledWith("anahtar");
    expect(await screen.findByLabelText("sayfa 1")).toBeTruthy();
    const link = screen.getByRole("link", { name: "İndir" });
    expect(link.getAttribute("href")).toBe("blob:pdf-1");
    expect(link.getAttribute("download")).toBe("dilekce.pdf");
    await waitFor(() => expect(screen.queryByLabelText("PDF yükleniyor")).toBeNull());
  });

  it("süresi dolmuş bağlantıda ne yapılacağını söyler", () => {
    mocks.useLinkedPdf.mockReturnValue({
      data: undefined,
      isError: true,
      error: new PetitionApiError("x", 404, "PDF_LINK_INVALID"),
    });

    renderPage();

    expect(screen.getByRole("alert").textContent).toContain("süresi dolmuş");
    expect(screen.queryByRole("link", { name: "İndir" })).toBeNull();
  });

  it("anahtar yoksa beklemeden söyler", () => {
    mocks.useLinkedPdf.mockReturnValue({ data: undefined, isError: false });

    renderPage("");

    expect(screen.getByRole("alert").textContent).toContain("bağlantısı eksik");
  });

  it("çizilemezse indirme düğmesi kalır", async () => {
    mocks.renderPdf.mockRejectedValue(new Error("bozuk"));

    renderPage();

    expect((await screen.findByRole("alert")).textContent).toContain("İndirip açabilirsiniz");
    expect(screen.getByRole("link", { name: "İndir" })).toBeTruthy();
  });
});
