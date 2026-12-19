import { colorSchemeNames, colorSchemes, colors, scrimOpacity, semanticColors } from "./colors";
import { spacing } from "./spacing";
import { typography } from "./typography";

export { colorSchemeNames, colorSchemes, colors, scrimOpacity, semanticColors };
export type { ColorSchemeName, ColorToken, SchemeColors } from "./colors";
export { spacing };
export type { SpacingToken } from "./spacing";
export { typography };
export type { TypographyToken } from "./typography";

export const tokens = {
  colors,
  semanticColors,
  colorSchemes,
  spacing,
  typography,
} as const;
