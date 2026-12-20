/* @vitest-environment jsdom */
import { ThemeProvider, Typography, useTheme } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { createAppTheme } from "./theme";
import {
  AppThemeProvider,
  DEFAULT_THEME_PREFERENCE,
  EMBED_SCHEME_EVENT,
  EMBED_SCHEME_GLOBAL,
  parseThemePreference,
  resolveScheme,
  THEME_PREFERENCE_KEY,
} from "./themePreference";

describe("createAppTheme (#363)", () => {
  it.each(["light", "dark", "dim"] as const)("%s şemasının renklerini MUI paletine koyar", (scheme) => {
    const t = createAppTheme(scheme);
    const c = colorSchemes[scheme];
    expect(t.palette.mode).toBe(scheme === "light" ? "light" : "dark");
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
      <ThemeProvider theme={createAppTheme("dim")}>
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
    expect(resolveScheme({ mode: "system", darkVariant: "dark" }, true)).toBe("dark");
    expect(resolveScheme({ mode: "system", darkVariant: "dark" }, false)).toBe("light");
    expect(resolveScheme({ mode: "dark", darkVariant: "dim" }, false)).toBe("dim");
    expect(resolveScheme({ mode: "light", darkVariant: "dim" }, true)).toBe("light");
  });

  it("bozuk değerlerde varsayılana döner", () => {
    expect(parseThemePreference(null)).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference("{")).toEqual(DEFAULT_THEME_PREFERENCE);
    expect(parseThemePreference('{"mode":"dark","darkVariant":"x"}')).toEqual({
      mode: "dark",
      darkVariant: "dim",
    });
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
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.light.background);
  });

  it("saklanan tercihi açılışta uygular", () => {
    window.localStorage.setItem(THEME_PREFERENCE_KEY, JSON.stringify({ mode: "dark", darkVariant: "dim" }));
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.dim.background);
  });
});

describe("mobil WebView teması (#366)", () => {
  const win = window as unknown as Record<string, unknown>;
  beforeEach(() => window.localStorage.clear());
  afterEach(() => {
    delete win[EMBED_SCHEME_GLOBAL];
    cleanup();
  });

  it("uygulamanın yazdığı şema web tercihinin önüne geçer", () => {
    window.localStorage.setItem(THEME_PREFERENCE_KEY, JSON.stringify({ mode: "light", darkVariant: "dim" }));
    win[EMBED_SCHEME_GLOBAL] = "dark";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.dark.background);
  });

  it("uygulama temayı değiştirince sayfa hemen uyar", () => {
    win[EMBED_SCHEME_GLOBAL] = "light";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.light.background);

    act(() => {
      win[EMBED_SCHEME_GLOBAL] = "dim";
      window.dispatchEvent(new Event(EMBED_SCHEME_EVENT));
    });
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.dim.background);
  });

  it("geçersiz değer yok sayılır, web tercihi kullanılır", () => {
    window.localStorage.setItem(THEME_PREFERENCE_KEY, JSON.stringify({ mode: "dark", darkVariant: "dim" }));
    win[EMBED_SCHEME_GLOBAL] = "<script>";
    render(
      <AppThemeProvider>
        <Probe />
      </AppThemeProvider>,
    );
    expect(screen.getByTestId("bg").textContent).toBe(colorSchemes.dim.background);
  });
});
