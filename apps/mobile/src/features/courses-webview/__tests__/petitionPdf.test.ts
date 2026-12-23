import {
  PDF_ERROR_MESSAGE,
  PDF_NETWORK_ERROR_MESSAGE,
  SHARING_UNAVAILABLE_MESSAGE,
  sharePetitionPdf,
} from "../petitionPdf";

const mockGet = jest.fn();
jest.mock("@/lib/api", () => ({ getApi: () => ({ GET: mockGet }) }));

const mockIsAvailable = jest.fn();
const mockShare = jest.fn();
jest.mock("expo-sharing", () => ({
  isAvailableAsync: () => mockIsAvailable(),
  shareAsync: (...args: unknown[]) => mockShare(...args),
}));

const mockCreate = jest.fn();
const mockWrite = jest.fn();
jest.mock("expo-file-system", () => ({
  Paths: { cache: "file:///cache" },
  File: class {
    uri: string;
    constructor(directory: string, name: string) {
      this.uri = `${directory}/${name}`;
    }
    create = mockCreate;
    write = mockWrite;
  },
}));

const pdf = new Uint8Array([37, 80, 68, 70]);

beforeEach(() => {
  jest.resetAllMocks();
  mockIsAvailable.mockResolvedValue(true);
  mockShare.mockResolvedValue(undefined);
  mockGet.mockResolvedValue({ data: pdf.buffer, response: { ok: true, status: 200 } });
});

test("PDF'i mobil oturumla alır, önbelleğe yazar ve paylaşım penceresini açar (FR-16, #452)", async () => {
  await sharePetitionPdf(5);

  expect(mockGet).toHaveBeenCalledWith("/api/v1/petitions/{petition_id}/pdf", {
    params: { path: { petition_id: 5 } },
    parseAs: "arrayBuffer",
  });
  expect(mockCreate).toHaveBeenCalledWith({ overwrite: true });
  expect(mockWrite).toHaveBeenCalledWith(pdf);
  expect(mockShare).toHaveBeenCalledWith(
    "file:///cache/dilekce-5.pdf",
    expect.objectContaining({ mimeType: "application/pdf", UTI: "com.adobe.pdf" }),
  );
});

test("sunucunun Türkçe hata mesajını gösterir, dosya yazmaz", async () => {
  mockGet.mockResolvedValue({
    error: { error: { code: "PETITION_NOT_CREATOR", message: "Yalnızca dilekçeyi açan indirebilir." } },
    response: { ok: false, status: 403 },
  });

  await expect(sharePetitionPdf(5)).rejects.toThrow("Yalnızca dilekçeyi açan indirebilir.");
  expect(mockWrite).not.toHaveBeenCalled();
  expect(mockShare).not.toHaveBeenCalled();
});

test("mesajsız sunucu hatasında genel mesaj", async () => {
  mockGet.mockResolvedValue({ error: "x", response: { ok: false, status: 502 } });
  // Uyarının başlığı zaten "PDF indirilemedi"; metin onu tekrarlamaz.
  await expect(sharePetitionPdf(5)).rejects.toThrow(/^Bir sorun oluştu\. Lütfen tekrar deneyin\.$/);
});

test("ağ hatasında bağlantı mesajı", async () => {
  mockGet.mockRejectedValue(new TypeError("Network request failed"));
  await expect(sharePetitionPdf(5)).rejects.toThrow(PDF_NETWORK_ERROR_MESSAGE);
});

test("paylaşım desteklenmiyorsa indirmeden söyler", async () => {
  mockIsAvailable.mockResolvedValue(false);
  await expect(sharePetitionPdf(5)).rejects.toThrow(SHARING_UNAVAILABLE_MESSAGE);
  expect(mockGet).not.toHaveBeenCalled();
});

test("dosya yazılamazsa teknik hata yerine genel mesaj", async () => {
  mockWrite.mockRejectedValue(new Error("ENOSPC"));
  await expect(sharePetitionPdf(5)).rejects.toThrow(PDF_ERROR_MESSAGE);
  expect(mockShare).not.toHaveBeenCalled();
});

test("dosya tamamen yazılmadan paylaşım penceresini açmaz", async () => {
  let finishWrite = () => {};
  mockWrite.mockReturnValue(new Promise<void>((resolve) => (finishWrite = resolve)));

  const sharing = sharePetitionPdf(5);
  await new Promise<void>((resolve) => setImmediate(resolve));
  expect(mockWrite).toHaveBeenCalledWith(pdf);
  expect(mockShare).not.toHaveBeenCalled();

  finishWrite();
  await sharing;
  expect(mockShare).toHaveBeenCalledTimes(1);
});
