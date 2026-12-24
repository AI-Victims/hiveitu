import { Linking } from "react-native";

import { PDF_ERROR_MESSAGE, PDF_NETWORK_ERROR_MESSAGE, openPetitionPdf } from "../petitionPdf";

const mockPost = jest.fn();
const mockBaseUrl = jest.fn();
jest.mock("@/lib/api", () => ({
  getApi: () => ({ POST: mockPost }),
  getApiBaseUrl: () => mockBaseUrl(),
}));

let openURL: jest.SpyInstance;

beforeEach(() => {
  jest.resetAllMocks();
  openURL = jest.spyOn(Linking, "openURL").mockResolvedValue(undefined);
  mockBaseUrl.mockReturnValue("https://api.example");
  mockPost.mockResolvedValue({
    data: { path: "/api/v1/petitions/pdf/anahtar", expires_at: "2026-12-24T20:00:00Z" },
    response: { ok: true, status: 201 },
  });
});

test.each(["https://api.example", "https://api.example/"])(
  "bağlantıyı mobil oturumla alır ve tarayıcıda açar (%s; FR-16, #499)",
  async (baseUrl) => {
    mockBaseUrl.mockReturnValue(baseUrl);

    await openPetitionPdf(5);

    expect(mockPost).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}/pdf-link", {
      params: { path: { petition_id: 5 } },
    });
    expect(openURL).toHaveBeenCalledTimes(1);
    expect(openURL).toHaveBeenCalledWith("https://api.example/api/v1/petitions/pdf/anahtar");
  },
);

test("sunucunun Türkçe hata mesajını gösterir, tarayıcıyı açmaz", async () => {
  mockPost.mockResolvedValue({
    error: { error: { code: "PETITION_NOT_SIGNED", message: "Önce dilekçeyi imzalayın." } },
    response: { ok: false, status: 403 },
  });

  await expect(openPetitionPdf(5)).rejects.toThrow("Önce dilekçeyi imzalayın.");
  expect(openURL).not.toHaveBeenCalled();
});

test("mesajsız sunucu hatasında genel mesaj", async () => {
  mockPost.mockResolvedValue({ error: "x", response: { ok: false, status: 502 } });
  // Uyarının başlığı zaten "PDF açılamadı"; metin onu tekrarlamaz.
  await expect(openPetitionPdf(5)).rejects.toThrow(/^Bir sorun oluştu\. Lütfen tekrar deneyin\.$/);
});

test("ağ hatasında bağlantı mesajı", async () => {
  mockPost.mockRejectedValue(new TypeError("Network request failed"));
  await expect(openPetitionPdf(5)).rejects.toThrow(PDF_NETWORK_ERROR_MESSAGE);
});

test("tarayıcı açılamazsa teknik hata yerine genel mesaj", async () => {
  openURL.mockRejectedValue(new Error("No Activity found"));
  await expect(openPetitionPdf(5)).rejects.toThrow(PDF_ERROR_MESSAGE);
});
