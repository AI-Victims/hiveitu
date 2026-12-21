/* @vitest-environment jsdom */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { ThemeProvider, Typography, useTheme } from "@mui/material";
import { colorPaletteNames, colorPalettes, colorSchemes } from "@hiveitu/tokens";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { createAppTheme } from "./theme";
import {
  AppThemeProvider,
  applyThemeCssVariables,
  DEFAULT_THEME_PREFERENCE,
  EMBED_SCHEME_EVENT,
  EMBED_SCHEME_GLOBAL,
  parseThemePreference,
  readEmbedScheme,
  resolveScheme,
  THEME_PREFERENCE_KEY,
} from "./themePreference";

describe("index.html first-paint theme bootstrap", () => {
  it("keeps every bootstrap palette background and text in sync with shared tokens", () => {
    const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
    for (const name of colorPaletteNames) {
      for (const mode of ["light", "dark"] as const) {
        expect(html).toContain(colorPalettes[name][mode].background);
        expect(html).toContain(colorPalettes[name][mode].textPrimary);
      }
    }
    expect(html).toContain("window.__HIVEITU_EMBED_SCHEME__");
  });
});

describe("createAppTheme (#363)", () => {
  it.each([
    "kehribar-light",
    "kehribar-dark",
    "adacayi-light",
    "adacayi-dark",
    "arduvaz-light",
    "arduvaz-dark",
    "kiremit-light",
    "kiremit-dark",
  ] as const)("%s şemasının renklerini MUI paletine koyar", (scheme) => {
    const t = createAppTheme(scheme);
    const c = colorSchemes[scheme];
    expect(t.palette.mode).toBe(scheme.endsWith("-dark") ? "dark" : "light");
    expect(t.palette.primary.main).toBe(c.primary);
    expect(t.palette.background.default).toBe(c.background);
    expect(t.palette.text.primary).toBe(c.textPrimary);
    expect(t.palette.divider).toBe(c.border);
  });
});

describe("tutarlı başlıklar (#367)", () => {
  afterEach(() => cleanup());

  it("farklı varyantlı sayfa başlıkları aynı boyut ve kalınlıkta çizilir", () => {
    render(
      <ThemeProvider theme={createAppTheme("kehribar-dark")}>
        <Typography variant="h4" component="h1">
          Etkinlikler
        </Typography>
        <Typography variant="h5" component="h1">
          Çalışma Grupları
        </Typography>
        <Typography variant="h5" component="h2">
          Bekleyen Davetlerim
        </Typography>
      </ThemeProvider>,
    );
    const a = getComputedStyle(screen.getByText("Etkinlikler"));
    const b = getComputedStyle(screen.getByText("Çalışma Grupları"));
    expect(a.fontSize).toBe("28px");
    expect(b.fontSize).toBe(a.fontSize);
    expect(b.fontWeight).toBe(a.fontWeight);
    expect(a.fontWeight).toBe("700");
    expect(getComputedStyle(screen.getByText("Bekleyen Davetlerim")).fontSize).toBe("20px");
  });
});

describe("resolveScheme / parseThemePreference", () => {
  it("cihaz ayarını izlerken cihaza, aksi halde seçime uyar", () => {
    expect(resolveScheme({ mode: "system", palette: "arduvaz" }, true)).toBe("arduvaz-dark");
    expect(resolveScheme({ mode: "system", palette: "arduvaz" }, false)).toBe("arduvaz-light");
    expect(resolveScheme({ mode: "dark", palette: "adacayi" }, false)).toBe("adacayi-dark");
    expect(resolveScheme({ mode: "light", palette: "adacayi" }, true)).toBe("adacayi-light");
    expect(resolveScheme({ mode: "dark", palette: "kiremit" }, false)).toBe("kiremit-dark");
  });

  it("her palet açık ve koyu modda bağımsız çözülür", () => {
    for (const palette of colorPaletteNames) {
      expect(resolveScheme({ mode: "light", palette }, true)).toBe(`${palette}-light`);
      expect(resolveScheme({ mode: "dark", palette }, false)).toBe(`${palette}-dark`);
    }
  });

  it("bozuk değerlerde varsayılana döner", () => {
    expect(parseThemePreference(null)).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference("{")).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference('{"mode":"dark","palette":"x"}')).toEqual({
      mode: "dark",
      palette: "kehribar",
    });
  });
});

describe("applyThemeCssVariables", () => {
  it("etkin paletin renklerini merkezi CSS değişkenlerine yazar", () => {
    const root = document.createElement("div");
    applyThemeCssVariables("kiremit-dark", root);
    const c = colorSchemes["kiremit-dark"];
    expect(root.style.getPropertyValue("--hive-background")).toBe(c.background);
    expect(root.style.getPropertyValue("--hive-surface")).toBe(c.surface);
    expect(root.style.getPropertyValue("--hive-text-primary")).toBe(c.textPrimary);
    expect(root.style.getPropertyValue("--hive-accent")).toBe(c.primary);
    expect(root.style.getPropertyValue("--hive-success-soft-bg")).toBe(c.successSoftBg);
    expect(root.style.getPropertyValue("--hive-neutral-soft-text")).toBe(c.neutralSoftText);
    expect(root.dataset.theme).toBe("kiremit-dark");
    expect(root.style.colorScheme).toBe("dark");
  });
});

function Probe() {
  const t = useTheme();
  return <span data-testid="bg">{t.palette.background.default}</span>;
}

describe("AppThemeProvider", () => {
  beforeEach(() => window.localStorage.clear());
  afterEach(() => cleanup());

  it("varsayılan olarak (jsdom'da cihaz açık) açık temayı uygular", () => {
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["kehribar-light"].background,
    );
    expect(document.documentElement.dataset.theme).toBe("kehribar-light");
    expect(document.documentElement.style.getPropertyValue("--hive-background")).toBe(
      colorSchemes["kehribar-light"].background,
    );
  });

  it("saklanan tercihi açılışta uygular", () => {
    window.localStorage.setItem(
      THEME_PREFERENCE_KEY,
      JSON.stringify({ mode: "dark", palette: "arduvaz" }),
    );
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["arduvaz-dark"].background,
    );
  });
});

describe("mobil WebView teması (#366)", () => {
  const win = window as unknown as Record<string, unknown>;
  beforeEach(() => window.localStorage.clear());
  afterEach(() => {
    delete win[EMBED_SCHEME_GLOBAL];
    cleanup();
  });

  it.each([
    ["light", "kehribar-light"],
    ["dark", "kehribar-dark"],
    ["dim", "arduvaz-dark"],
    ["kehribar-dark", "kehribar-dark"],
  ])("eski ve yeni embed şemalarını tanır: %s → %s", (legacy, expected) => {
    win[EMBED_SCHEME_GLOBAL] = legacy;
    expect(readEmbedScheme()).toBe(expected);
  });

  it("uygulamanın yazdığı şema web tercihinin önüne geçer", () => {
    window.localStorage.setItem(
      THEME_PREFERENCE_KEY,
      JSON.stringify({ mode: "light", palette: "kehribar" }),
    );
    win[EMBED_SCHEME_GLOBAL] = "kehribar-dark";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["kehribar-dark"].background,
    );
  });

  it("uygulama temayı değiştirince sayfa hemen uyar", () => {
    win[EMBED_SCHEME_GLOBAL] = "kehribar-light";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["kehribar-light"].background,
    );

    act(() => {
      win[EMBED_SCHEME_GLOBAL] = "adacayi-dark";
      window.dispatchEvent(new Event(EMBED_SCHEME_EVENT));
    });
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["adacayi-dark"].background,
    );
  });

  it("geçersiz değer yok sayılır, web tercihi kullanılır", () => {
    window.localStorage.setItem(
      THEME_PREFERENCE_KEY,
      JSON.stringify({ mode: "dark", palette: "arduvaz" }),
    );
    win[EMBED_SCHEME_GLOBAL] = "<script>";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(
      colorSchemes["arduvaz-dark"].background,
    );
  });
});
