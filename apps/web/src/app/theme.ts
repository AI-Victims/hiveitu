import { createTheme, type Theme } from "@mui/material/styles";
import {
  colorSchemes,
  scrimOpacity,
  spacing as spacingTokens,
  typography as typographyTokens,
  type ColorSchemeName,
} from "@hiveitu/tokens";

/**
 * Seçilen renk şemasından (#363) MUI teması üretir: Kehribar, Adaçayı, Arduvaz ve Kiremit
 * paletlerinin açık/koyu şemaları (`kehribar-light`, `kiremit-dark` …). Renkler yalnızca
 * `@hiveitu/tokens`'tan gelir.
 */
/** Token rengini verilen saydamlıkla rgba() biçimine çevirir. */
function withAlpha(color: string, opacity: number): string {
  if (color.startsWith("#")) {
    const alpha = Math.round(opacity * 255)
      .toString(16)
      .padStart(2, "0");
    return `${color}${alpha}`;
  }
  if (color.startsWith("rgb(")) {
    return color.replace("rgb(", "rgba(").replace(")", `, ${opacity})`);
  }
  return color;
}

const PAGE_TITLE = {
  fontSize: "1.75rem",
  fontWeight: typographyTokens.fontWeight.bold,
  lineHeight: 1.25,
  letterSpacing: "-0.01em",
  "@media (max-width:599.95px)": { fontSize: "1.5rem" },
} as const;

const SECTION_TITLE = {
  fontSize: "1.25rem",
  fontWeight: typographyTokens.fontWeight.bold,
  lineHeight: 1.3,
} as const;

export function createAppTheme(scheme: ColorSchemeName): Theme {
  const c = colorSchemes[scheme];
  return createTheme({
    palette: {
      mode: scheme.endsWith("-dark") ? "dark" : "light",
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
      // Seçici düğmeler de ("TÜMÜ / OKUNMAMIŞ") büyük harfsiz (#367).
      MuiToggleButton: {
        styleOverrides: {
          root: {
            textTransform: "none",
            fontWeight: typographyTokens.fontWeight.semibold,
          },
        },
      },
      /**
       * Sayfa ve bölüm başlıkları her sayfada aynı görünsün (#367). Sayfalar farklı varyantlar
       * (h4, h5 …) kullansa da `h1` olarak çizilen başlık sayfa başlığı, `h2` bölüm başlığıdır.
       */
      MuiTypography: {
        variants: [
          { props: { component: "h1" }, style: PAGE_TITLE },
          { props: { component: "h2" }, style: SECTION_TITLE },
        ],
      },
      // Kabuk içeriğe zaten kenar boşluğu verir; sayfadaki Container ikinci kez eklemesin (#367).
      // Liste/detay sayfaları içerik sütununu doldurur; yalnızca formlar (sm) dar kalır (#367).
      MuiContainer: {
        defaultProps: { disableGutters: true },
        styleOverrides: {
          maxWidthMd: ({ theme }) => ({ [theme.breakpoints.up("md")]: { maxWidth: "none" } }),
          maxWidthLg: ({ theme }) => ({ [theme.breakpoints.up("lg")]: { maxWidth: "none" } }),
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
            ownerState.invisible ? {} : { backgroundColor: withAlpha(c.scrim, scrimOpacity) },
        },
      },
    },
  });
}

/** Varsayılan açık tema; tema sağlayıcısı dışında (ör. testler) kullanılır. */
export const theme = createAppTheme("kehribar-light");
