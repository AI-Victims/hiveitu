/* @vitest-environment jsdom */
import { useTheme } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { createAppTheme } from "./theme";
import {
  AppThemeProvider,
  DEFAULT_THEME_PREFERENCE,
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
