import { colorPaletteNames, colorSchemes, spacing, typography } from "@hiveitu/tokens";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Pressable, StyleSheet, Text, useColorScheme } from "react-native";

import {
  DEFAULT_THEME_PREFERENCE,
  parseThemePreference,
  type ThemePreference,
  type ThemePreferenceStore,
} from "../lib/themePreference";
import {
  createStyles,
  fontFaceFor,
  fontFaces,
  resolveScheme,
  theme,
  themeFor,
  ThemeProvider,
  type AppTheme,
  useTheme,
  useThemePreference,
  withAppFont,
} from "../theme";

jest.mock("react-native/Libraries/Utilities/useColorScheme", () => ({
  __esModule: true,
  default: jest.fn(() => "light"),
}));
const mockColorScheme = useColorScheme as jest.Mock;

test("boşluk ve yazı değerleri @hiveitu/tokens'tan gelir", () => {
  expect(theme.spacing).toEqual(spacing);
  expect(theme.fontSize).toEqual(typography.fontSize);
  // #366: varsayılan yazı ailesi artık token'daki sistem yedeği değil, uygulama fontu.
  expect(theme.fontFamily).toBe(fontFaces.regular);
});

test("her kalınlık Plus Jakarta Sans'ın kendi dosyasına eşlenir", () => {
  expect(fontFaceFor(undefined)).toBe("PlusJakartaSans_400Regular");
  expect(fontFaceFor("normal")).toBe("PlusJakartaSans_400Regular");
  expect(fontFaceFor(theme.fontWeight.regular)).toBe("PlusJakartaSans_400Regular");
  expect(fontFaceFor(theme.fontWeight.medium)).toBe("PlusJakartaSans_500Medium");
  expect(fontFaceFor(theme.fontWeight.semibold)).toBe("PlusJakartaSans_600SemiBold");
  expect(fontFaceFor(theme.fontWeight.bold)).toBe("PlusJakartaSans_700Bold");
  expect(fontFaceFor("bold")).toBe("PlusJakartaSans_700Bold");
  // Token'da olmayan bir kalınlık normal yazıya düşer.
  expect(fontFaceFor("900")).toBe("PlusJakartaSans_400Regular");
});

test("withAppFont yalnızca yazı stillerine font ekler ve kalınlığı dosyaya çevirir", () => {
  const styles = withAppFont(
    StyleSheet.create({
      box: { flex: 1, padding: 8 },
      body: { fontSize: 16, color: "red" },
      title: { fontSize: 20, fontWeight: "700" },
      activeOnly: { fontWeight: "600" },
      custom: { fontFamily: "monospace", fontWeight: "700", fontSize: 12 },
    }),
  );
  expect(styles.box).toEqual({ flex: 1, padding: 8 });
  expect(styles.body).toEqual({ fontSize: 16, color: "red", fontFamily: fontFaces.regular });
  // Android'de özel fontla verilen kalınlık yapay kalınlaştırma yapar; bu yüzden kaldırılır.
  expect(styles.title).toEqual({ fontSize: 20, fontFamily: fontFaces.bold });
  expect(styles.activeOnly).toEqual({ fontFamily: fontFaces.semibold });
  // Açıkça aile verilmişse dokunulmaz.
  expect(styles.custom).toEqual({ fontFamily: "monospace", fontWeight: "700", fontSize: 12 });
});

test("createStyles tablosundaki yazılar uygulama fontunu kullanır", async () => {
  const useStyles = createStyles((t) =>
    StyleSheet.create({ label: { fontSize: t.fontSize.md, fontWeight: t.fontWeight.medium } }),
  );
  function Label() {
    return <Text style={useStyles().label}>Merhaba</Text>;
  }
  await render(<Label />);
  expect(screen.getByText("Merhaba")).toHaveStyle({ fontFamily: fontFaces.medium });
});

test("her şemanın renkleri @hiveitu/tokens'taki şemadan gelir", () => {
  for (const palette of colorPaletteNames) {
    for (const mode of ["light", "dark"] as const) {
      const scheme = `${palette}-${mode}` as keyof typeof colorSchemes;
      expect(themeFor(scheme).colors).toEqual(colorSchemes[scheme]);
      expect(themeFor(scheme).isDark).toBe(mode === "dark");
    }
  }
});

test("yazı kalınlıkları React Native'in beklediği metin değerlerine çevrilir", () => {
  expect(theme.fontWeight).toEqual({
    regular: "400",
    medium: "500",
    semibold: "600",
    bold: "700",
  });
});

test("dokunma hedefi en az 44pt'dir", () => {
  expect(theme.minTouchTarget).toBeGreaterThanOrEqual(44);
});

describe("resolveScheme", () => {
  const pref = (mode: ThemePreference["mode"], palette: ThemePreference["palette"]) => ({
    mode,
    palette,
  });

  test("açık mod cihaz koyu olsa da açık şemadır", () => {
    expect(resolveScheme(pref("light", "arduvaz"), "dark")).toBe("arduvaz-light");
  });

  test("her palet açık ve koyu modda bağımsız çözülür", () => {
    for (const palette of colorPaletteNames) {
      expect(resolveScheme({ mode: "light", palette }, "dark")).toBe(`${palette}-light`);
      expect(resolveScheme({ mode: "dark", palette }, "light")).toBe(`${palette}-dark`);
    }
  });

  test("koyu mod seçili paletin koyu şemasını kullanır", () => {
    expect(resolveScheme(pref("dark", "kehribar"), "light")).toBe("kehribar-dark");
    expect(resolveScheme(pref("dark", "adacayi"), "light")).toBe("adacayi-dark");
  });

  test("cihaz ayarı izlenirken cihazın modu belirler", () => {
    expect(resolveScheme(pref("system", "arduvaz"), "dark")).toBe("arduvaz-dark");
    expect(resolveScheme(pref("system", "arduvaz"), "light")).toBe("arduvaz-light");
    expect(resolveScheme(pref("system", "kiremit"), null)).toBe("kiremit-light");
  });
});

describe("parseThemePreference", () => {
  test("geçerli değeri okur", () => {
    expect(parseThemePreference('{"mode":"dark","palette":"arduvaz"}')).toEqual({
      mode: "dark",
      palette: "arduvaz",
    });
  });

  test("büyük metin tercihini okur", () => {
    expect(
      parseThemePreference('{"mode":"dark","palette":"visne","largeText":true}'),
    ).toEqual({ mode: "dark", palette: "visne", largeText: true });
  });

  test("boş, bozuk ya da bilinmeyen değerler varsayılana döner", () => {
    expect(parseThemePreference(null)).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference("{bozuk")).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference('{"mode":"mor","palette":"dark"}')).toEqual({
      mode: "system",
      palette: "kehribar",
    });
  });

  test("varsayılan: cihaz ayarını izle, koyu tema Kehribar", () => {
    expect(DEFAULT_THEME_PREFERENCE).toEqual({ mode: "system", palette: "kehribar" });
  });
});

function memoryStore(initial: ThemePreference = DEFAULT_THEME_PREFERENCE) {
  let saved = initial;
  const store: ThemePreferenceStore & { saved: () => ThemePreference } = {
    load: jest.fn(async () => saved),
    save: jest.fn(async (next: ThemePreference) => {
      saved = next;
    }),
    saved: () => saved,
  };
  return store;
}

function Probe() {
  const t = useTheme();
  const { setPreference } = useThemePreference();
  return (
    <>
      <Text testID="scheme">{t.scheme}</Text>
      <Text testID="font-size">{t.fontSize.md}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Koyu arduvaz"
        onPress={() => setPreference({ mode: "dark", palette: "arduvaz" })}
      />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Büyük metni aç"
        onPress={() => setPreference({ mode: "light", palette: "kehribar", largeText: true })}
      />
    </>
  );
}

describe("ThemeProvider", () => {
  beforeEach(() => mockColorScheme.mockReturnValue("light"));

  test("sağlayıcı yoksa varsayılan açık tema kullanılır", async () => {
    await render(<Probe />);
    expect(screen.getByTestId("scheme")).toHaveTextContent("kehribar-light");
  });

  test("saklanan tercihi açılışta uygular", async () => {
    await render(
      <ThemeProvider store={memoryStore({ mode: "dark", palette: "arduvaz" })}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("scheme")).toHaveTextContent("arduvaz-dark"));
  });

  test("cihaz koyu moddayken varsayılan tercih Kehribar koyu şemasını seçer", async () => {
    mockColorScheme.mockReturnValue("dark");
    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(screen.getByTestId("scheme")).toHaveTextContent("kehribar-dark");
  });

  test("saklanan tercih okunana kadar hazır değil; okununca hazır ve tercih uygulanmış", async () => {
    let resolveLoad: (value: ThemePreference) => void = () => undefined;
    const store: ThemePreferenceStore = {
      load: jest.fn(
        () =>
          new Promise<ThemePreference>((resolve) => {
            resolveLoad = resolve;
          }),
      ),
      save: jest.fn(async () => undefined),
    };
    function ReadyProbe() {
      const { ready } = useThemePreference();
      return <Text testID="ready">{`${ready}:${useTheme().scheme}`}</Text>;
    }
    await render(
      <ThemeProvider store={store}>
        <ReadyProbe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("ready")).toHaveTextContent("false:kehribar-light");

    await act(async () => {
      resolveLoad({ mode: "dark", palette: "arduvaz" });
    });

    expect(screen.getByTestId("ready")).toHaveTextContent("true:arduvaz-dark");
  });

  test("seçim hemen uygulanır ve saklanır", async () => {
    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());

    await fireEvent.press(screen.getByRole("button", { name: "Koyu arduvaz" }));

    expect(screen.getByTestId("scheme")).toHaveTextContent("arduvaz-dark");
    expect(store.saved()).toEqual({ mode: "dark", palette: "arduvaz" });
  });

  test("büyük metin tercihi token yazı boyutlarını büyütüp saklar", async () => {
    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(screen.getByTestId("font-size")).toHaveTextContent(String(theme.fontSize.md));

    await fireEvent.press(screen.getByRole("button", { name: "Büyük metni aç" }));

    expect(screen.getByTestId("font-size")).toHaveTextContent(String(Math.round(theme.fontSize.md * 1.15)));
    expect(store.saved()).toEqual({ mode: "light", palette: "kehribar", largeText: true });
  });
});

describe("createStyles", () => {
  test("stil tablosu şemaya göre üretilir ve her şema için bir kez oluşturulur", async () => {
    const factory = jest.fn((t: AppTheme) => ({ color: t.colors.textPrimary }));
    const useStyles = createStyles(factory);
    function Styled() {
      return <Text testID="color">{useStyles().color}</Text>;
    }
    const store = memoryStore();
    const view = await render(
      <ThemeProvider store={store}>
        <Styled />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(screen.getByTestId("color")).toHaveTextContent(colorSchemes["kehribar-light"].textPrimary);

    await view.rerender(
      <ThemeProvider store={store}>
        <Styled />
      </ThemeProvider>,
    );
    expect(factory).toHaveBeenCalledTimes(1);
  });

  test("büyük metin değişince ölçeklenmiş stiller yeniden oluşturulur", async () => {
    const factory = jest.fn((t: AppTheme) => ({ fontSize: t.fontSize.md }));
    const useStyles = createStyles(factory);
    function Styled() {
      const { setPreference } = useThemePreference();
      return (
        <>
          <Text testID="scaled-font-size">{useStyles().fontSize}</Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Büyük metni aç"
            onPress={() => setPreference({ mode: "light", palette: "kehribar", largeText: true })}
          />
        </>
      );
    }

    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Styled />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(screen.getByTestId("scaled-font-size")).toHaveTextContent(String(theme.fontSize.md));

    await fireEvent.press(screen.getByRole("button", { name: "Büyük metni aç" }));

    expect(screen.getByTestId("scaled-font-size")).toHaveTextContent(
      String(Math.round(theme.fontSize.md * 1.15)),
    );
    expect(factory).toHaveBeenCalledTimes(2);
  });
});
