import { router } from "expo-router";
import { act, fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";
import { Alert, Linking } from "react-native";

import { useCurrentCourseSection } from "@/components/shell";
import { embedSchemeScript } from "../embedTheme";
import { NETWORK_ERROR_MESSAGE } from "../api";
import CoursesScreen, { CONFIG_ERROR_MESSAGE, LOAD_ERROR_MESSAGE } from "../screens/CoursesScreen";

const WEB = "http://192.168.1.10:5173";

const mockClient = { POST: jest.fn() };
jest.mock("@/lib/api", () => ({ getApi: () => mockClient }));

const mockSharePetitionPdf = jest.fn();
jest.mock("../petitionPdf", () => ({
  sharePetitionPdf: (petitionId: number) => mockSharePetitionPdf(petitionId),
}));

// Testte gerçek WebView yok: son verilen prop'lar saklanır, olaylar elle tetiklenir.
type WebViewProps = {
  source: { uri: string };
  incognito?: boolean;
  injectedJavaScriptBeforeContentLoaded?: string;
  onShouldStartLoadWithRequest: (request: { url: string }) => boolean;
  onNavigationStateChange: (navigation: { url: string; canGoBack: boolean }) => void;
  onError: () => void;
  onHttpError: (event: { nativeEvent: { statusCode: number } }) => void;
  onLoadEnd?: () => void;
  onMessage: (event: { nativeEvent: { data: string; url: string } }) => void;
};
let mockWebViewProps: WebViewProps | null = null;
const mockInjectJavaScript = jest.fn();
jest.mock("react-native-webview", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const { View } = jest.requireActual<typeof import("react-native")>("react-native");
  const WebView = React.forwardRef(function MockWebView(props: WebViewProps & { testID?: string }, ref) {
    React.useImperativeHandle(ref, () => ({ injectJavaScript: mockInjectJavaScript, goBack: jest.fn() }));
    mockWebViewProps = props;
    return React.createElement(View, { testID: props.testID });
  });
  return { __esModule: true, WebView, default: WebView };
});

function webView(): WebViewProps {
  if (!mockWebViewProps) throw new Error("WebView render edilmedi");
  return mockWebViewProps;
}

function handoffOk(code: string) {
  return {
    data: { handoff_code: code, expires_in: 60, expires_at: "2026-12-18T10:00:00Z" },
    response: { status: 201 },
  };
}

async function navigate(url: string) {
  await act(async () => webView().onNavigationStateChange({ url, canGoBack: false }));
}

async function renderScreen() {
  await renderRouter({ index: CoursesScreen }, { initialUrl: "/" });
  await screen.findByTestId("courses-webview");
}

const originalWebUrl = process.env.EXPO_PUBLIC_WEB_URL;

beforeEach(() => {
  jest.clearAllMocks();
  mockWebViewProps = null;
  process.env.EXPO_PUBLIC_WEB_URL = WEB;
});

afterAll(() => {
  process.env.EXPO_PUBLIC_WEB_URL = originalWebUrl;
});

test("handoff koduyla katalogu açar; ikinci giriş istemez ve depolamaz", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  const url = new URL(webView().source.uri);
  expect(url.origin + url.pathname).toBe(`${WEB}/embed/handoff`);
  expect(url.searchParams.get("code")).toBe("kod-1");
  expect(url.searchParams.get("next")).toBe("/embed/courses");
  expect(webView().incognito).toBe(true);
  expect(mockClient.POST).toHaveBeenCalledWith("/api/v1/auth/handoff");
});

test("web sayfası uygulamanın temasıyla açılır (#366)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();
  // Sağlayıcı olmadan açık tema etkindir; betik sayfa yüklenmeden önce şemayı yazar.
  expect(webView().injectedJavaScriptBeforeContentLoaded).toBe(embedSchemeScript("kehribar-light"));
});

test("sayfa yüklenince tema betiği yeniden gönderilir (Android)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();
  mockInjectJavaScript.mockClear();

  await act(async () => webView().onLoadEnd?.());
  expect(mockInjectJavaScript).toHaveBeenCalledWith(embedSchemeScript("kehribar-light"));
});

test("oturum açılana kadar bölümler kilitli; sonra bölüm değişimi yeni handoff istemez", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  const studyGroups = () => screen.getByRole("tab", { name: "Çalışma Grupları" });
  expect(studyGroups()).toBeDisabled();

  await navigate(`${WEB}/embed/courses`);
  expect(studyGroups()).toBeEnabled();

  await fireEvent.press(studyGroups());
  expect(webView().source.uri).toBe(`${WEB}/embed/study-groups`);
  await fireEvent.press(screen.getByRole("tab", { name: "Slayt Asistanı" }));
  expect(webView().source.uri).toBe(`${WEB}/embed/slides`);
  expect(mockClient.POST).toHaveBeenCalledTimes(1);
});

test("parametreyle istenen bölüm açılır; açıkken yeni istek bölümü değiştirir (#370)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderRouter({ index: CoursesScreen }, { initialUrl: "/?section=slides&t=1" });
  await screen.findByTestId("courses-webview");
  expect(new URL(webView().source.uri).searchParams.get("next")).toBe("/embed/slides");

  await navigate(`${WEB}/embed/slides`);
  await act(async () => router.setParams({ section: "study-groups", t: "2" }));
  expect(webView().source.uri).toBe(`${WEB}/embed/study-groups`);
  expect(mockClient.POST).toHaveBeenCalledTimes(1);
});

test("açık bölüm paylaşılır (yan menü vurgusu için)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  let seen: string | null = null;
  function Probe() {
    seen = useCurrentCourseSection();
    return null;
  }
  await renderRouter(
    {
      index: function Screen() {
        return (
          <>
            <CoursesScreen />
            <Probe />
          </>
        );
      },
    },
    { initialUrl: "/" },
  );
  await screen.findByTestId("courses-webview");
  expect(seen).toBe("catalog");
  await navigate(`${WEB}/embed/courses`);
  await fireEvent.press(screen.getByRole("tab", { name: "Slayt Asistanı" }));
  expect(seen).toBe("slides");
});

test("beş ders özelliği de sekme olarak görünür (FR-39, #451)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  expect(screen.getAllByRole("tab").map((tab) => tab.props.accessibilityLabel)).toEqual([
    "Katalog",
    "Topluluklar",
    "Dilekçeler",
    "Çalışma Grupları",
    "Slayt Asistanı",
  ]);
});

test("Topluluklar ve Dilekçeler ikinci giriş istemeden açılır (FR-39, #451)", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();
  await navigate(`${WEB}/embed/courses`);

  await fireEvent.press(screen.getByRole("tab", { name: "Topluluklar" }));
  expect(webView().source.uri).toBe(`${WEB}/embed/communities`);
  await fireEvent.press(screen.getByRole("tab", { name: "Dilekçeler" }));
  expect(webView().source.uri).toBe(`${WEB}/embed/petitions`);
  expect(mockClient.POST).toHaveBeenCalledTimes(1);
});

test.each([
  ["communities", "/embed/communities"],
  ["petitions", "/embed/petitions"],
])("?section=%s doğrudan o bölümü açar (#451)", async (section, path) => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderRouter({ index: CoursesScreen }, { initialUrl: `/?section=${section}&t=1` });
  await screen.findByTestId("courses-webview");
  expect(new URL(webView().source.uri).searchParams.get("next")).toBe(path);
});

test("handoff başarısızsa hata gösterir; tekrar dene yeni kod ister", async () => {
  mockClient.POST.mockRejectedValueOnce(new TypeError("Network request failed"));
  await renderRouter({ index: CoursesScreen }, { initialUrl: "/" });

  expect(await screen.findByText(NETWORK_ERROR_MESSAGE)).toBeOnTheScreen();
  expect(screen.queryByTestId("courses-webview")).toBeNull();

  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-2"));
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));

  await screen.findByTestId("courses-webview");
  expect(new URL(webView().source.uri).searchParams.get("code")).toBe("kod-2");
  expect(mockClient.POST).toHaveBeenCalledTimes(2);
});

test("yalnızca web uygulaması WebView'da açılır; diğer bağlantılar tarayıcıda", async () => {
  const openURL = jest.spyOn(Linking, "openURL").mockResolvedValue(undefined);
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  expect(webView().onShouldStartLoadWithRequest({ url: `${WEB}/embed/courses/3` })).toBe(true);
  expect(webView().onShouldStartLoadWithRequest({ url: "https://www.itu.edu.tr/duyuru" })).toBe(
    false,
  );
  expect(openURL).toHaveBeenCalledWith("https://www.itu.edu.tr/duyuru");
  expect(openURL).toHaveBeenCalledTimes(1);
});

test("web oturumu düşerse seçili bölüm için bir kez yeni handoff ister, tekrarında hata gösterir", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();
  await navigate(`${WEB}/embed/courses`);
  await fireEvent.press(screen.getByRole("tab", { name: "Slayt Asistanı" }));

  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-2"));
  await navigate(`${WEB}/auth/login`);

  await waitFor(() =>
    expect(new URL(webView().source.uri).searchParams.get("code")).toBe("kod-2"),
  );
  expect(new URL(webView().source.uri).searchParams.get("next")).toBe("/embed/slides");

  await navigate(`${WEB}/auth/login`);
  expect(screen.getByText(LOAD_ERROR_MESSAGE)).toBeOnTheScreen();
  expect(mockClient.POST).toHaveBeenCalledTimes(2);
});

test("sayfa yüklenemezse hata ve tekrar dene gösterir", async () => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  await act(async () => webView().onError());
  expect(screen.getByText(LOAD_ERROR_MESSAGE)).toBeOnTheScreen();

  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-2"));
  await fireEvent.press(screen.getByRole("button", { name: "Tekrar dene" }));
  await screen.findByTestId("courses-webview");
  expect(new URL(webView().source.uri).searchParams.get("code")).toBe("kod-2");
});

test.each([404, 503])("sayfa %i dönerse hata gösterir", async (statusCode) => {
  mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
  await renderScreen();

  await act(async () => webView().onHttpError({ nativeEvent: { statusCode } }));
  expect(screen.getByText(LOAD_ERROR_MESSAGE)).toBeOnTheScreen();
});

test("web adresi ayarlı değilse istek atmadan açıklama gösterir", async () => {
  delete process.env.EXPO_PUBLIC_WEB_URL;
  await renderRouter({ index: CoursesScreen }, { initialUrl: "/" });

  expect(await screen.findByText(CONFIG_ERROR_MESSAGE)).toBeOnTheScreen();
  expect(mockClient.POST).not.toHaveBeenCalled();
});

describe("bölüm seçimi açık sayfayla uyuşur (#472)", () => {
  const tab = (name: string) => screen.getByRole("tab", { name });
  const openScript = (path: string) => expect.stringContaining(`location.assign("${WEB}${path}")`);

  async function openCommunities() {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderScreen();
    await navigate(`${WEB}/embed/courses`);
    await fireEvent.press(tab("Topluluklar"));
    await navigate(`${WEB}/embed/communities`);
    mockInjectJavaScript.mockClear();
  }

  test("web sayfası başka bölüme geçince seçim ona uyar; sayfa yeniden yüklenmez", async () => {
    await openCommunities();
    expect(tab("Topluluklar")).toBeSelected();

    await navigate(`${WEB}/embed/courses/3`);
    expect(tab("Katalog")).toBeSelected();
    expect(tab("Topluluklar")).not.toBeSelected();

    await navigate(`${WEB}/embed/courses/3/community`);
    expect(tab("Topluluklar")).toBeSelected();

    expect(webView().source.uri).toBe(`${WEB}/embed/communities`);
    expect(mockInjectJavaScript).not.toHaveBeenCalled();
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("web başka bölüme geçtikten sonra eski bölüme basınca ana sayfası açılır", async () => {
    await openCommunities();
    await navigate(`${WEB}/embed/courses`);

    await fireEvent.press(tab("Topluluklar"));
    expect(tab("Topluluklar")).toBeSelected();
    expect(mockInjectJavaScript).toHaveBeenCalledTimes(1);
    expect(mockInjectJavaScript).toHaveBeenCalledWith(openScript("/embed/communities"));
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("detay sayfasındayken seçili bölüme her basışta ana sayfası açılır", async () => {
    await openCommunities();
    await navigate(`${WEB}/embed/communities/7`);
    await fireEvent.press(tab("Topluluklar"));
    await navigate(`${WEB}/embed/communities/8`);
    await fireEvent.press(tab("Topluluklar"));

    expect(mockInjectJavaScript).toHaveBeenCalledTimes(2);
    expect(mockInjectJavaScript).toHaveBeenLastCalledWith(openScript("/embed/communities"));
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("menüden istenen bölüm, web arada başka bölüme geçmiş olsa da açılır", async () => {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderRouter({ index: CoursesScreen }, { initialUrl: "/?section=catalog&t=1" });
    await screen.findByTestId("courses-webview");
    await navigate(`${WEB}/embed/courses`);
    await act(async () => router.setParams({ section: "slides", t: "2" }));
    await navigate(`${WEB}/embed/slides`);
    await navigate(`${WEB}/embed/courses/3`);
    mockInjectJavaScript.mockClear();

    await act(async () => router.setParams({ section: "slides", t: "3" }));
    expect(tab("Slayt Asistanı")).toBeSelected();
    expect(mockInjectJavaScript).toHaveBeenCalledTimes(1);
    expect(mockInjectJavaScript).toHaveBeenCalledWith(openScript("/embed/slides"));
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("menüden açık olan bölüm istenince ana sayfası açılır", async () => {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderRouter({ index: CoursesScreen }, { initialUrl: "/?section=slides&t=1" });
    await screen.findByTestId("courses-webview");
    await navigate(`${WEB}/embed/slides/courses/3`);

    await act(async () => router.setParams({ section: "slides", t: "2" }));
    expect(webView().source.uri).toBe(`${WEB}/embed/slides`);
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("oturum açılırken aynı bölüm yeniden istenirse yeni handoff istenmez", async () => {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderRouter({ index: CoursesScreen }, { initialUrl: "/?section=slides&t=1" });
    await screen.findByTestId("courses-webview");

    await act(async () => router.setParams({ section: "slides", t: "2" }));
    expect(new URL(webView().source.uri).searchParams.get("code")).toBe("kod-1");
    expect(mockClient.POST).toHaveBeenCalledTimes(1);
  });

  test("sayfa yüklenemediyse bölüme basmak onu yeni oturumla açar", async () => {
    await openCommunities();
    await act(async () => webView().onError());
    expect(screen.getByText(LOAD_ERROR_MESSAGE)).toBeOnTheScreen();

    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-2"));
    await fireEvent.press(tab("Dilekçeler"));
    await screen.findByTestId("courses-webview");
    expect(screen.queryByText(LOAD_ERROR_MESSAGE)).toBeNull();
    const url = new URL(webView().source.uri);
    expect(url.searchParams.get("code")).toBe("kod-2");
    expect(url.searchParams.get("next")).toBe("/embed/petitions");
  });

  test.each([
    ["seçili bölüm", "slides", "/embed/slides"],
    ["başka bölüm", "study-groups", "/embed/study-groups"],
  ])("sayfa yüklenemediyse menüden istenen %s yeni oturumla açılır", async (_, section, path) => {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderRouter({ index: CoursesScreen }, { initialUrl: "/?section=slides&t=1" });
    await screen.findByTestId("courses-webview");
    await navigate(`${WEB}/embed/slides`);
    await act(async () => webView().onError());
    expect(screen.getByText(LOAD_ERROR_MESSAGE)).toBeOnTheScreen();

    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-2"));
    await act(async () => router.setParams({ section, t: "2" }));
    await screen.findByTestId("courses-webview");
    expect(screen.queryByText(LOAD_ERROR_MESSAGE)).toBeNull();
    const url = new URL(webView().source.uri);
    expect(url.searchParams.get("code")).toBe("kod-2");
    expect(url.searchParams.get("next")).toBe(path);
  });
});

describe("dilekçe PDF'i (FR-16, #452)", () => {
  const PETITION = `${WEB}/embed/petitions/5`;
  const PROGRESS = "PDF hazırlanıyor…";

  async function requestPdf(url = PETITION) {
    const data = JSON.stringify({ type: "petition-pdf", petitionId: 5 });
    // İndirmenin bitmesi beklenmez; süren indirme de sınanıyor.
    await act(async () => {
      webView().onMessage({ nativeEvent: { data, url } });
    });
  }

  beforeEach(async () => {
    mockClient.POST.mockResolvedValueOnce(handoffOk("kod-1"));
    await renderScreen();
    await navigate(PETITION);
  });

  test("indirme sürerken bilgi verir ve ikinci isteği başlatmaz; bitince yenisi başlar", async () => {
    let finish = () => {};
    mockSharePetitionPdf.mockReturnValueOnce(new Promise<void>((resolve) => (finish = resolve)));

    await requestPdf();
    expect(mockSharePetitionPdf).toHaveBeenCalledWith(5);
    expect(screen.getByText(PROGRESS)).toBeTruthy();
    await requestPdf();
    expect(mockSharePetitionPdf).toHaveBeenCalledTimes(1);

    await act(async () => finish());
    expect(screen.queryByText(PROGRESS)).toBeNull();
    mockSharePetitionPdf.mockResolvedValueOnce(undefined);
    await requestPdf();
    expect(mockSharePetitionPdf).toHaveBeenCalledTimes(2);
  });

  test("hata olursa Türkçe uyarı gösterir", async () => {
    const alert = jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
    mockSharePetitionPdf.mockRejectedValueOnce(new Error("Sunucuya ulaşılamadı."));

    await requestPdf();

    expect(alert).toHaveBeenCalledWith("PDF indirilemedi", "Sunucuya ulaşılamadı.");
    expect(screen.queryByText(PROGRESS)).toBeNull();
    alert.mockRestore();
  });

  test("Android'de adres yalnızca köken gelse de PDF'i indirir (#493)", async () => {
    await requestPdf(WEB);
    expect(mockSharePetitionPdf).toHaveBeenCalledWith(5);
  });

  test("yabancı kökenden gelen mesaj yok sayılır", async () => {
    await requestPdf("https://evil.example/embed/petitions/5");
    expect(mockSharePetitionPdf).not.toHaveBeenCalled();
  });
});
