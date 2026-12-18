import {
  createHandoffCode,
  HANDOFF_ERROR_MESSAGE,
  NETWORK_ERROR_MESSAGE,
  RATE_LIMIT_MESSAGE,
} from "../api";

const mockClient = { POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

beforeEach(() => jest.clearAllMocks());

test("handoff kodunu döner", async () => {
  mockClient.POST.mockResolvedValue({
    data: { handoff_code: "kod-1", expires_in: 60, expires_at: "2026-12-18T10:00:00Z" },
    response: { status: 201 },
  });
  await expect(createHandoffCode()).resolves.toBe("kod-1");
  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/auth/handoff");
});

test("sunucu hatasında sunucunun mesajını kullanır", async () => {
  mockClient.POST.mockResolvedValue({
    error: { error: { code: "RATE_LIMITED", message: "Çok fazla istek." } },
    response: { status: 429 },
  });
  await expect(createHandoffCode()).rejects.toThrow("Çok fazla istek.");
});

test("mesajsız hatada genel mesaj döner", async () => {
  mockClient.POST.mockResolvedValue({ error: {}, response: { status: 500 } });
  await expect(createHandoffCode()).rejects.toThrow(HANDOFF_ERROR_MESSAGE);
});

test("mesajsız 429'da hız sınırı mesajı döner", async () => {
  mockClient.POST.mockResolvedValue({ error: {}, response: { status: 429 } });
  await expect(createHandoffCode()).rejects.toThrow(RATE_LIMIT_MESSAGE);
});

test("ağ hatasında bağlantı mesajı döner", async () => {
  mockClient.POST.mockRejectedValue(new TypeError("Network request failed"));
  await expect(createHandoffCode()).rejects.toThrow(NETWORK_ERROR_MESSAGE);
});
