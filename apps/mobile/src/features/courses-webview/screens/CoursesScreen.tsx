import { useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  BackHandler,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { WebView, type WebViewMessageEvent, type WebViewNavigation } from "react-native-webview";
import type {
  ShouldStartLoadRequest,
  WebViewHttpErrorEvent,
} from "react-native-webview/lib/WebViewTypes";

import { createStyles, useTheme } from "@/theme";

import { parseBridgeMessage } from "../bridge";
import { SectionTabs } from "../components/SectionTabs";
import { embedSchemeScript } from "../embedTheme";
import {
  buildEmbedUrl,
  getWebBaseUrl,
  isEmbedPage,
  isHandoffPage,
  isWebOrigin,
  openUrlScript,
} from "../embedUrl";
import { useHandoffUrl } from "../hooks/useHandoffUrl";
import { setCurrentCourseSection } from "@/components/shell";
import { PDF_ERROR_MESSAGE, sharePetitionPdf } from "../petitionPdf";
import { sectionForUrl, visibleSections, type CourseSection } from "../sections";

export const CONFIG_ERROR_MESSAGE = "Dersler şu anda açılamıyor: web adresi ayarlanmamış.";
export const LOAD_ERROR_MESSAGE = "Sayfa yüklenemedi. Lütfen tekrar deneyin.";

/** Web oturumu düşerse (giriş sayfasına yönlenirse) en fazla bu aralıkta bir kez yeni handoff. */
const RENEW_INTERVAL_MS = 30_000;

function readWebBaseUrl(): string | null {
  try {
    return getWebBaseUrl();
  } catch {
    return null;
  }
}

/**
 * Dersler sekmesi (FR-39, ADR-0003, T-11.3): ders özellikleri web'in `/embed/*` sayfalarıdır.
 * Mobil oturumdan tek kullanımlık bir handoff kodu alınır; kullanıcı ikinci kez giriş yapmaz.
 *
 * Güvenlik:
 * - WebView `incognito`: web oturumu cihaza yazılmaz, yalnızca WebView yaşarken bellektedir.
 *   Çıkışta oturum kapısı sekmeleri kaldırır, WebView ve içindeki oturum da gider.
 * - Yalnızca web uygulamasının adresi WebView'da açılır; diğer bağlantılar sistem tarayıcısında.
 * - Web'den gelen köprü mesajları doğrulanır (`bridge.ts`); mesajla token taşınmaz.
 */
export default function CoursesScreen() {
  const styles = useStyles();
  const webBaseUrl = useMemo(() => readWebBaseUrl(), []);
  const sections = useMemo(() => visibleSections(), []);
  // `?section=slides&t=…` ile (yan menüden) belirli bölüm açılır (#370). `t` her istekte
  // değişir; böylece aynı bölüm, kullanıcı arada başka bölüme geçtiyse yeniden açılabilir.
  const { section: sectionParam, t: requestId } = useLocalSearchParams<{
    section?: string;
    t?: string;
  }>();
  const requestKey = sectionParam ? `${sectionParam}:${requestId ?? ""}` : undefined;
  const requested = sections.find((section) => section.key === sectionParam);
  const [selected, setSelected] = useState<CourseSection>(requested ?? sections[0]);
  const { state, restart } = useHandoffUrl(webBaseUrl, (requested ?? sections[0]).path);
  useEffect(() => {
    setCurrentCourseSection(selected.key);
    return () => setCurrentCourseSection(null);
  }, [selected.key]);

  // Oturum açıldıktan sonra seçilen bölümün adresi; null iken handoff adresi açılır.
  const [sectionUri, setSectionUri] = useState<string | null>(null);
  const [sessionReady, setSessionReady] = useState(false);
  const [loadError, setLoadError] = useState(false);
  // WebView aynı `source`'u yeniden açmaz; her artışta `sectionUri` betikle açılır (#472).
  const [reopenCount, setReopenCount] = useState(0);

  // Açık oturumda bölümün ana sayfasına gider; yeni handoff istemez.
  const openInSession = (baseUrl: string, section: CourseSection) => {
    const target = buildEmbedUrl(baseUrl, section.path);
    setSelected(section);
    if (target === sectionUri) setReopenCount((count) => count + 1);
    else setSectionUri(target);
  };

  // Ekran açıkken yan menüden yeni bir bölüm istenirse ona geç (render sırasında ayarlanır).
  // Son işlenen istek tutulur; aynı istek gelmedikçe sekmeden yapılan seçim korunur.
  const [handledRequest, setHandledRequest] = useState(requestKey);
  if (requestKey !== handledRequest) {
    setHandledRequest(requestKey);
    if (requested && webBaseUrl) {
      if (sessionReady && !loadError) {
        openInSession(webBaseUrl, requested);
      } else if (loadError || requested.key !== selected.key) {
        setSelected(requested);
        setLoadError(false);
        setSectionUri(null);
        setSessionReady(false);
        restart(requested.path);
      }
    }
  }

  const webViewRef = useRef<WebView<object>>(null);
  // Web sayfası uygulamanın temasıyla açılsın; tema değişince açık sayfa da güncellensin (#366).
  const theme = useTheme();
  const { scheme } = theme;
  const schemeScript = embedSchemeScript(scheme);
  useEffect(() => {
    webViewRef.current?.injectJavaScript(schemeScript);
  }, [schemeScript]);
  useEffect(() => {
    if (reopenCount > 0 && sectionUri) {
      webViewRef.current?.injectJavaScript(openUrlScript(sectionUri));
    }
    // Yalnızca yeniden açma isteğinde çalışır; `sectionUri` değişince sayfayı `source` açar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reopenCount]);
  const canGoBackRef = useRef(false);
  const lastRenewRef = useRef(0);

  const restartHandoff = useCallback(
    (next: string) => {
      setSectionUri(null);
      setSessionReady(false);
      setLoadError(false);
      canGoBackRef.current = false;
      restart(next);
    },
    [restart],
  );

  // Android geri tuşu önce WebView geçmişinde geri gider.
  useFocusEffect(
    useCallback(() => {
      const subscription = BackHandler.addEventListener("hardwareBackPress", () => {
        if (!canGoBackRef.current) return false;
        webViewRef.current?.goBack();
        return true;
      });
      return () => subscription.remove();
    }, []),
  );

  const onSelect = (section: CourseSection) => {
    if (!webBaseUrl) return;
    if (loadError) {
      // Hata ekranında WebView (ve içindeki oturum) yoktur; "Tekrar dene" gibi yeniden başlar.
      setSelected(section);
      restartHandoff(section.path);
      return;
    }
    openInSession(webBaseUrl, section);
  };

  const onNavigationStateChange = useCallback(
    (navigation: WebViewNavigation) => {
      if (!webBaseUrl) return;
      canGoBackRef.current = navigation.canGoBack;
      if (isEmbedPage(webBaseUrl, navigation.url)) {
        setSessionReady(true);
        // Web içindeki bir bağlantı başka bölüme götürdüyse seçim ona uyar; `source` değişmez.
        const current = sectionForUrl(webBaseUrl, navigation.url, sections);
        if (current) setSelected(current);
        return;
      }
      if (!isWebOrigin(webBaseUrl, navigation.url) || isHandoffPage(webBaseUrl, navigation.url)) {
        return;
      }
      // Embed dışına (ör. web giriş sayfasına) düştü: web oturumu yok veya süresi doldu.
      const now = Date.now();
      if (now - lastRenewRef.current >= RENEW_INTERVAL_MS) {
        lastRenewRef.current = now;
        restartHandoff(selected.path);
      } else {
        setLoadError(true);
      }
    },
    [webBaseUrl, restartHandoff, sections, selected.path],
  );

  const onShouldStartLoadWithRequest = useCallback(
    (request: ShouldStartLoadRequest) => {
      if (!webBaseUrl) return false;
      if (isWebOrigin(webBaseUrl, request.url) || request.url.startsWith("about:")) return true;
      Linking.openURL(request.url).catch(() => undefined);
      return false;
    },
    [webBaseUrl],
  );

  // WebView dosya indiremez; dilekçe PDF'ini uygulama indirip paylaşım penceresini açar (#452).
  const pdfBusyRef = useRef(false);
  const [pdfBusy, setPdfBusy] = useState(false);
  const onMessage = useCallback(
    async (event: WebViewMessageEvent) => {
      const message = webBaseUrl ? parseBridgeMessage(webBaseUrl, event.nativeEvent) : null;
      if (!message || pdfBusyRef.current) return;
      pdfBusyRef.current = true;
      setPdfBusy(true);
      try {
        await sharePetitionPdf(message.petitionId);
      } catch (error) {
        Alert.alert("PDF indirilemedi", error instanceof Error ? error.message : PDF_ERROR_MESSAGE);
      } finally {
        pdfBusyRef.current = false;
        setPdfBusy(false);
      }
    },
    [webBaseUrl],
  );

  const retry = useCallback(() => restartHandoff(selected.path), [restartHandoff, selected.path]);

  if (!webBaseUrl) {
    return <Message text={CONFIG_ERROR_MESSAGE} />;
  }

  const uri = sectionUri ?? (state.status === "ready" ? state.url : null);
  const errorText = state.status === "error" ? state.message : loadError ? LOAD_ERROR_MESSAGE : null;

  return (
    <View style={styles.container}>
      <SectionTabs
        sections={sections}
        selectedKey={selected.key}
        disabled={!sessionReady}
        onSelect={onSelect}
      />
      {pdfBusy ? (
        <View style={styles.progress} accessibilityLiveRegion="polite">
          <ActivityIndicator color={theme.colors.primary} />
          <Text style={styles.body}>PDF hazırlanıyor…</Text>
        </View>
      ) : null}
      {errorText ? (
        <Message text={errorText} onRetry={retry} />
      ) : uri ? (
        <WebView
          ref={webViewRef}
          testID="courses-webview"
          accessibilityLabel={`${selected.label} sayfası`}
          source={{ uri }}
          style={styles.webView}
          injectedJavaScriptBeforeContentLoaded={schemeScript}
          // Android'de yükleme öncesi betik bazen yeni sayfaya ulaşmıyor; yüklenince yeniden gönder.
          onLoadEnd={() => webViewRef.current?.injectJavaScript(schemeScript)}
          incognito
          setSupportMultipleWindows={false}
          startInLoadingState
          renderLoading={() => <Loading />}
          onShouldStartLoadWithRequest={onShouldStartLoadWithRequest}
          onNavigationStateChange={onNavigationStateChange}
          onMessage={onMessage}
          onError={() => setLoadError(true)}
          // Yalnızca ana sayfanın yanıtı için çağrılır; 4xx/5xx boş bir sayfada sessiz kalmasın.
          onHttpError={(event: WebViewHttpErrorEvent) => {
            if (event.nativeEvent.statusCode >= 400) setLoadError(true);
          }}
        />
      ) : (
        <Loading />
      )}
    </View>
  );
}

function Loading() {
  const theme = useTheme();
  const styles = useStyles();
  return (
    <View style={styles.center}>
      <ActivityIndicator color={theme.colors.primary} accessibilityLabel="Dersler yükleniyor" />
      <Text style={styles.body}>Dersler hazırlanıyor…</Text>
    </View>
  );
}

function Message({ text, onRetry }: { text: string; onRetry?: () => void }) {
  const styles = useStyles();
  return (
    <View style={styles.center}>
      <Text style={styles.body} accessibilityRole="alert">
        {text}
      </Text>
      {onRetry ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Tekrar dene"
          onPress={onRetry}
          style={styles.button}
        >
          <Text style={styles.buttonLabel}>Tekrar dene</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: theme.colors.background,
    },
    webView: {
      flex: 1,
      backgroundColor: theme.colors.background,
    },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      padding: theme.spacing[4],
      gap: theme.spacing[3],
      backgroundColor: theme.colors.background,
    },
    progress: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: theme.spacing[2],
      padding: theme.spacing[2],
    },
    body: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
    button: {
      minHeight: theme.minTouchTarget,
      minWidth: theme.minTouchTarget,
      paddingHorizontal: theme.spacing[4],
      justifyContent: "center",
      borderRadius: theme.spacing[2],
      backgroundColor: theme.colors.primary,
    },
    buttonLabel: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
  }),
);
