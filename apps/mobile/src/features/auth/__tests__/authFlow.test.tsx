/**
 * Oturum açma/kapama akışı (#9): gerçek route'lar ve oturum kapısıyla, sahte SecureStore ve API.
 */
import type { UnauthorizedReason } from "@hiveitu/shared";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import { Pressable, Text } from "react-native";

import { tokenStore } from "@/lib/secureStore";

import { useSignOut } from "../hooks/useSignOut";

// Sahte SecureStore: native modül yerine bellekte bir Map. Uygulama yalnızca buraya yazar.
const mockItems = new Map<string, string>();
jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async (key: string) => mockItems.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => {
    mockItems.set(key, value);
  }),
  deleteItemAsync: jest.fn(async (key: string) => {
    mockItems.delete(key);
  }),
}));

const mockSessionEndedListeners = new Set<(reason: UnauthorizedReason) => void>();
const mockClient = { GET: jest.fn(), POST: jest.fn(), logout: jest.fn() };
jest.mock("@/lib/api", () => ({
  onSessionEnded: (listener: (reason: UnauthorizedReason) => void) => {
    mockSessionEndedListeners.add(listener);
    return () => {
      mockSessionEndedListeners.delete(listener);
    };
  },
  getApi: () => mockClient,
}));

jest.mock("@/lib/queryClient", () => {
  const { QueryClient } = jest.requireActual("@tanstack/react-query");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return { createQueryClient: () => client };
});

const APP_DIR = "./app";
const ACCESS_KEY = "hiveitu.accessToken";
const REFRESH_KEY = "hiveitu.refreshToken";

type Reply = { data?: unknown; error?: unknown; response: { status: number } };
const ok = (data: unknown, status = 200): Reply => ({ data, response: { status } });
const fail = (status: number, code: string, message = "Sunucu mesajı"): Reply => ({
  error: { error: { code, message, details: {} } },
  response: { status },
});

const TOKENS = {
  access_token: "access-1",
  refresh_token: "refresh-1",
  expires_in: 1800,
  session_expires_at: "2027-01-17T10:00:00Z",
};

/** POST yanıtları yola göre; sekme rozeti için okunmamış sayısı her zaman 0. */
function servePost(replies: Record<string, Reply | (() => Promise<Reply>)>) {
  mockClient.POST.mockImplementation(async (path: string) => {
    const reply = replies[path];
    if (!reply) throw new Error(`beklenmeyen POST ${path}`);
    return typeof reply === "function" ? reply() : reply;
  });
}

beforeEach(async () => {
  mockSessionEndedListeners.clear();
  await tokenStore.clearTokens();
  mockItems.clear();
  jest.clearAllMocks();
  mockClient.GET.mockImplementation(async (path: string) => {
    if (path === "/api/v1/notifications/unread-count") return ok({ count: 0 });
    throw new Error(`beklenmeyen GET ${path}`);
  });
});

async function fillSignIn(email: string, password: string) {
  await fireEvent.changeText(await screen.findByLabelText("ITU e-posta adresi"), email);
  await fireEvent.changeText(screen.getByLabelText("Şifre"), password);
  await fireEvent.press(screen.getByRole("button", { name: "Giriş yap" }));
}

test("başarılı giriş mobil oturum açar, token'ları SecureStore'a yazar ve sekmelere geçer", async () => {
  servePost({ "/api/v1/auth/login": ok(TOKENS) });
  await renderRouter(APP_DIR);
  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();

  await fillSignIn("  Ayse@ITU.edu.tr ", "gizli-sifre");

  expect(await screen.findByRole("header", { name: "Keşfet" })).toBeOnTheScreen();
  expect(screen).toHavePathname("/");
  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/auth/login", {
    body: { email: "ayse@itu.edu.tr", password: "gizli-sifre", client: "mobile" },
  });
  expect(mockItems.get(ACCESS_KEY)).toBe("access-1");
  expect(mockItems.get(REFRESH_KEY)).toBe("refresh-1");
});

test("geçersiz form sunucuya gönderilmez", async () => {
  await renderRouter(APP_DIR);
  await fillSignIn("ayse", "");

  expect(await screen.findByText("Geçerli bir e-posta adresi girin.")).toBeOnTheScreen();
  expect(screen.getByText("Şifrenizi girin.")).toBeOnTheScreen();
  expect(mockClient.POST).not.toHaveBeenCalledWith("/api/v1/auth/login", expect.anything());
});

test("hatalı şifrede web'deki metin gösterilir ve oturum açılmaz", async () => {
  servePost({ "/api/v1/auth/login": fail(401, "INVALID_CREDENTIALS") });
  await renderRouter(APP_DIR);
  await fillSignIn("ayse@itu.edu.tr", "yanlis");

  expect(await screen.findByText("E-posta veya şifre hatalı.")).toBeOnTheScreen();
  expect(screen).toHavePathname("/sign-in");
  expect(mockItems.size).toBe(0);
});

test("askıya alınmış hesapta web'deki metin gösterilir", async () => {
  servePost({ "/api/v1/auth/login": fail(403, "ACCOUNT_SUSPENDED") });
  await renderRouter(APP_DIR);
  await fillSignIn("ayse@itu.edu.tr", "gizli-sifre");

  expect(
    await screen.findByText("Bu hesap askıya alınmış. Destek için üniversite yönetimine başvurun."),
  ).toBeOnTheScreen();
  expect(screen.queryByRole("button", { name: "Doğrulama linkini yeniden gönder" })).toBeNull();
  expect(mockItems.size).toBe(0);
});

test("sunucuya ulaşılamazsa bağlantı mesajı gösterilir", async () => {
  servePost({
    "/api/v1/auth/login": () => Promise.reject(new TypeError("Network request failed")),
  });
  await renderRouter(APP_DIR);
  await fillSignIn("ayse@itu.edu.tr", "gizli-sifre");

  expect(
    await screen.findByText(
      "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
    ),
  ).toBeOnTheScreen();
});

test("doğrulanmamış hesapta web'deki metin ve linki yeniden gönderme sunulur", async () => {
  servePost({
    "/api/v1/auth/login": fail(403, "EMAIL_NOT_VERIFIED"),
    "/api/v1/auth/resend-verification": ok({ message: "Doğrulama linki gönderildi." }),
  });
  await renderRouter(APP_DIR);
  await fillSignIn("Ayse@itu.edu.tr", "gizli-sifre");

  expect(
    await screen.findByText(
      "Hesabınız doğrulanmamış. E-postanıza gelen doğrulama linkini kullanın veya yeni bir link isteyin.",
    ),
  ).toBeOnTheScreen();
  // Hatadan sonra alan değişse de link, hata alınan adrese istenir.
  await fireEvent.changeText(screen.getByLabelText("ITU e-posta adresi"), "baska@itu.edu.tr");
  await fireEvent.press(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));

  expect(
    await screen.findByText(
      "Doğrulama linki gönderildi. Gelen kutunuzda yoksa Gereksiz (spam) klasörüne de bakın.",
    ),
  ).toBeOnTheScreen();
  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/auth/resend-verification", {
    body: { email: "ayse@itu.edu.tr" },
  });
});

test("sunucu oturumu askıya alma ile kapatırsa giriş ekranında nedeni gösterilir", async () => {
  await tokenStore.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
  await renderRouter(APP_DIR);
  expect(await screen.findByRole("header", { name: "Keşfet" })).toBeOnTheScreen();

  await act(async () => {
    await tokenStore.clearTokens();
    for (const listener of [...mockSessionEndedListeners]) {
      listener({ status: 403, code: "ACCOUNT_SUSPENDED" });
    }
  });

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  expect(
    screen.getByText("Bu hesap askıya alınmış. Destek için üniversite yönetimine başvurun."),
  ).toBeOnTheScreen();
});

test("kayıt: ITU dışı adres reddedilir, başarılı kayıtta doğrulama mesajı gösterilir", async () => {
  servePost({
    "/api/v1/auth/register": ok(
      {
        user: { id: 7, email: "ayse@itu.edu.tr", full_name: "Ayşe Yılmaz" },
        verification_email_sent: true,
      },
      201,
    ),
  });
  await renderRouter(APP_DIR);
  await fireEvent.press(await screen.findByRole("button", { name: "Hesabınız yok mu? Kayıt olun" }));
  expect(await screen.findByRole("header", { name: "HiveITU hesabı oluştur" })).toBeOnTheScreen();
  expect(screen).toHavePathname("/register");

  await fireEvent.changeText(screen.getByLabelText("Ad ve soyad"), " Ayşe Yılmaz ");
  await fireEvent.changeText(screen.getByLabelText("ITU e-posta adresi"), "ayse@gmail.com");
  await fireEvent.changeText(screen.getByLabelText("Şifre"), "gizli-sifre");
  await fireEvent.press(screen.getByRole("button", { name: "Kayıt ol" }));
  // Ekran açıklaması da aynı cümle; hata, alanın erişilebilirlik ipucunda da durur.
  await waitFor(() =>
    expect(screen.getByLabelText("ITU e-posta adresi")).toHaveProp(
      "accessibilityHint",
      "Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz.",
    ),
  );
  expect(mockClient.POST).not.toHaveBeenCalled();

  await fireEvent.changeText(screen.getByLabelText("ITU e-posta adresi"), "Ayse@itu.edu.tr");
  await fireEvent.press(screen.getByRole("button", { name: "Kayıt ol" }));

  expect(await screen.findByText(/Hesabınız oluşturuldu\. Doğrulama linki/)).toBeOnTheScreen();
  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/auth/register", {
    body: { full_name: "Ayşe Yılmaz", email: "ayse@itu.edu.tr", password: "gizli-sifre" },
  });
  expect(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" })).toBeOnTheScreen();
  expect(mockItems.size).toBe(0);

  await fireEvent.press(screen.getByRole("button", { name: "Zaten hesabınız var mı? Giriş yapın" }));
  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
});

test("kayıt: e-posta gönderilemezse uyarı ve yeniden gönderme gösterilir", async () => {
  servePost({
    "/api/v1/auth/register": ok({ user: { id: 7 }, verification_email_sent: false }, 201),
    "/api/v1/auth/resend-verification": fail(503, "EMAIL_SERVICE_UNAVAILABLE"),
  });
  await renderRouter(APP_DIR, { initialUrl: "/register" });

  await fireEvent.changeText(await screen.findByLabelText("Ad ve soyad"), "Ayşe Yılmaz");
  await fireEvent.changeText(screen.getByLabelText("ITU e-posta adresi"), "ayse@itu.edu.tr");
  await fireEvent.changeText(screen.getByLabelText("Şifre"), "gizli-sifre");
  await fireEvent.press(screen.getByRole("button", { name: "Kayıt ol" }));

  expect(await screen.findByText(/doğrulama e-postası şu anda gönderilemedi/)).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole("button", { name: "Doğrulama linkini yeniden gönder" }));
  expect(
    await screen.findByText(
      "Doğrulama e-postası şu anda gönderilemiyor. Lütfen daha sonra tekrar deneyin.",
    ),
  ).toBeOnTheScreen();
});

test("girişliyken kayıt route'u sekmelere döner", async () => {
  await tokenStore.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
  await renderRouter(APP_DIR, { initialUrl: "/register" });

  expect(await screen.findByRole("header", { name: "Keşfet" })).toBeOnTheScreen();
  expect(screen.queryByRole("header", { name: "HiveITU hesabı oluştur" })).toBeNull();
});

/** Profil ekranı Kapsam dışında; çıkış kancası test için bir sekmeye takılır. */
function SignOutProbe() {
  const signOut = useSignOut();
  return (
    <Pressable accessibilityRole="button" onPress={() => void signOut()}>
      <Text>Çıkış yap</Text>
    </Pressable>
  );
}

async function renderSignedInWithSignOut() {
  await tokenStore.setTokens({ accessToken: "access-1", refreshToken: "refresh-1" });
  await renderRouter(
    {
      _layout: jest.requireActual("../../../../app/_layout"),
      "(tabs)/index": SignOutProbe,
      "(auth)/sign-in": jest.requireActual("../../../../app/(auth)/sign-in"),
    },
    { initialUrl: "/" },
  );
  expect(await screen.findByRole("button", { name: "Çıkış yap" })).toBeOnTheScreen();
}

test("çıkış sunucu oturumunu kapatır, token'ları siler ve giriş ekranına döner", async () => {
  mockClient.logout.mockImplementation(async () => {
    await tokenStore.clearTokens();
  });
  await renderSignedInWithSignOut();

  await fireEvent.press(screen.getByRole("button", { name: "Çıkış yap" }));

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  expect(mockClient.logout).toHaveBeenCalledTimes(1);
  expect(mockItems.size).toBe(0);
});

test("logout isteği başarısız olsa da cihazdaki oturum kapanır", async () => {
  mockClient.logout.mockRejectedValue(new Error("beklenmeyen hata"));
  await renderSignedInWithSignOut();

  await fireEvent.press(screen.getByRole("button", { name: "Çıkış yap" }));

  expect(await screen.findByRole("header", { name: "Giriş yap" })).toBeOnTheScreen();
  await waitFor(() => expect(mockItems.size).toBe(0));
});
