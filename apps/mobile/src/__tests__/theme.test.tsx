import { colorSchemes, spacing, typography } from "@hiveitu/tokens";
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
  for (const scheme of ["light", "dark", "dim"] as const) {
    expect(themeFor(scheme).colors).toEqual(colorSchemes[scheme]);
    expect(themeFor(scheme).isDark).toBe(scheme !== "light");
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
  const pref = (mode: ThemePreference["mode"], darkVariant: ThemePreference["darkVariant"]) => ({
    mode,
    darkVariant,
  });

  test("açık mod cihaz koyu olsa da açık şemadır", () => {
    expect(resolveScheme(pref("light", "dark"), "dark")).toBe("light");
  });

  test("koyu mod seçili koyu temayı kullanır", () => {
    expect(resolveScheme(pref("dark", "dim"), "light")).toBe("dim");
    expect(resolveScheme(pref("dark", "dark"), "light")).toBe("dark");
  });

  test("cihaz ayarı izlenirken cihazın modu belirler", () => {
    expect(resolveScheme(pref("system", "dark"), "dark")).toBe("dark");
    expect(resolveScheme(pref("system", "dark"), "light")).toBe("light");
    expect(resolveScheme(pref("system", "dim"), null)).toBe("light");
  });
});

describe("parseThemePreference", () => {
  test("geçerli değeri okur", () => {
    expect(parseThemePreference('{"mode":"dark","darkVariant":"dark"}')).toEqual({
      mode: "dark",
      darkVariant: "dark",
    });
  });

  test("boş, bozuk ya da bilinmeyen değerler varsayılana döner", () => {
    expect(parseThemePreference(null)).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference("{bozuk")).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference('{"mode":"mor","darkVariant":"dark"}')).toEqual({
      mode: "system",
      darkVariant: "dark",
    });
  });

  test("varsayılan: cihaz ayarını izle, koyu tema lacivert", () => {
    expect(DEFAULT_THEME_PREFERENCE).toEqual({ mode: "system", darkVariant: "dim" });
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
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Koyu lacivert"
        onPress={() => setPreference({ mode: "dark", darkVariant: "dim" })}
      />
    </>
  );
}

describe("ThemeProvider", () => {
  beforeEach(() => mockColorScheme.mockReturnValue("light"));

  test("sağlayıcı yoksa açık tema kullanılır", async () => {
    await render(<Probe />);
    expect(screen.getByTestId("scheme")).toHaveTextContent("light");
  });

  test("saklanan tercihi açılışta uygular", async () => {
    await render(
      <ThemeProvider store={memoryStore({ mode: "dark", darkVariant: "dark" })}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("scheme")).toHaveTextContent("dark"));
  });

  test("cihaz koyu moddayken varsayılan tercih lacivert temayı seçer", async () => {
    mockColorScheme.mockReturnValue("dark");
    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(screen.getByTestId("scheme")).toHaveTextContent("dim");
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
    expect(screen.getByTestId("ready")).toHaveTextContent("false:light");

    await act(async () => {
      resolveLoad({ mode: "dark", darkVariant: "dark" });
    });

    expect(screen.getByTestId("ready")).toHaveTextContent("true:dark");
  });

  test("seçim hemen uygulanır ve saklanır", async () => {
    const store = memoryStore();
    await render(
      <ThemeProvider store={store}>
        <Probe />
      </ThemeProvider>,
    );
    await waitFor(() => expect(store.load).toHaveBeenCalled());

    await fireEvent.press(screen.getByRole("button", { name: "Koyu lacivert" }));

    expect(screen.getByTestId("scheme")).toHaveTextContent("dim");
    expect(store.saved()).toEqual({ mode: "dark", darkVariant: "dim" });
  });
});

describe("createStyles", () => {
  test("stil tablosu şemaya göre üretilir ve her şema için bir kez oluşturulur", async () => {
    const factory = jest.fn((t: ReturnType<typeof themeFor>) => ({ color: t.colors.textPrimary }));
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
    expect(screen.getByTestId("color")).toHaveTextContent(colorSchemes.light.textPrimary);

    await view.rerender(
      <ThemeProvider store={store}>
        <Styled />
      </ThemeProvider>,
    );
    expect(factory).toHaveBeenCalledTimes(1);
  });
});
