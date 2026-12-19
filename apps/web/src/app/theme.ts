import { createTheme, type Theme } from "@mui/material/styles";
import {
  colorSchemes,
  scrimOpacity,
  spacing as spacingTokens,
  typography as typographyTokens,
  type ColorSchemeName,
} from "@hiveitu/tokens";

/**
 * Seçilen renk şemasından (#363) MUI teması üretir: `light`, `dim` (lacivert) ya da `dark`
 * (tam siyah). Renkler yalnızca `@hiveitu/tokens`'tan gelir.
 */
/** Saydamlık token'ını 8 haneli hex'in son iki hanesine çevirir (0.4 → "66"). */
const scrimAlpha = Math.round(scrimOpacity * 255)
  .toString(16)
  .padStart(2, "0");

export function createAppTheme(scheme: ColorSchemeName): Theme {
  const c = colorSchemes[scheme];
  return createTheme({
    palette: {
      mode: scheme === "light" ? "light" : "dark",
      primary: { main: c.primary, contrastText: c.primaryContrast },
      secondary: { main: c.secondary, contrastText: c.secondaryContrast },
      background: { default: c.background, paper: c.background },
      text: { primary: c.textPrimary, secondary: c.textSecondary },
      divider: c.border,
      success: { main: c.success },
      warning: { main: c.warning },
      error: { main: c.error, contrastText: c.errorContrast },
      info: { main: c.info },
    },
    spacing: spacingTokens[1],
    typography: {
      fontFamily: typographyTokens.fontFamily.web,
      fontSize: typographyTokens.fontSize.md,
      fontWeightRegular: typographyTokens.fontWeight.regular,
      fontWeightMedium: typographyTokens.fontWeight.medium,
      fontWeightBold: typographyTokens.fontWeight.bold,
    },
    shape: {
      borderRadius: 8,
    },
    components: {
      MuiButton: {
        styleOverrides: {
          root: {
            minHeight: 44,
            textTransform: "none",
            borderRadius: 9999,
            fontWeight: typographyTokens.fontWeight.bold,
          },
        },
      },
      // Büyük harfli sekme başlıkları ("TÜM DERSLER") zor okunuyordu (#366).
      MuiTab: {
        styleOverrides: {
          root: {
            textTransform: "none",
            fontWeight: typographyTokens.fontWeight.semibold,
            fontSize: typographyTokens.fontSize.md,
          },
        },
      },
      // Koyu modda MUI kâğıtlara açık bir katman ekler; X tarzında düz yüzey isteniyor.
      MuiPaper: {
        styleOverrides: { root: { backgroundImage: "none" } },
      },
      MuiDialog: {
        styleOverrides: { paper: { backgroundColor: c.background } },
      },
      MuiBackdrop: {
        styleOverrides: {
          root: ({ ownerState }) =>
            ownerState.invisible ? {} : { backgroundColor: `${c.scrim}${scrimAlpha}` },
        },
      },
    },
  });
}

/** Açık tema; tema sağlayıcısı dışında (ör. testler) kullanılır. */
export const theme = createAppTheme("light");
