export const typography = {
  /**
   * Uygulama fontu Plus Jakarta Sans (#366). Web'de değişken font (`@fontsource-variable`)
   * yüklenir. Mobilde her kalınlık ayrı dosyadır; eşleme `apps/mobile/src/theme.tsx`
   * içindeki `fontFaces`'tedir. `native` font yüklenemezse kullanılan yedektir.
   */
  fontFamily: {
    web: '"Plus Jakarta Sans Variable", "Plus Jakarta Sans", "Roboto", "Helvetica", "Arial", sans-serif',
    native: "System",
  },
  fontWeight: {
    regular: 400,
    medium: 500,
    semibold: 600,
    bold: 700,
  },
  fontSize: {
    xs: 12,
    sm: 14,
    md: 16,
    lg: 20,
    xl: 24,
    xxl: 32,
    display: 40,
  },
  lineHeightMultiplier: {
    tight: 1.2,
    normal: 1.5,
    relaxed: 1.7,
  },
} as const;

export type TypographyToken = keyof typeof typography;
export type FontSizeToken = keyof typeof typography.fontSize;
export type FontWeightToken = keyof typeof typography.fontWeight;