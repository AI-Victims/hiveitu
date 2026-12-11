import { colors, semanticColors } from "./colors";
import { spacing } from "./spacing";
import { typography } from "./typography";

export { colors, semanticColors };
export type { ColorToken } from "./colors";
export { spacing };
export type { SpacingToken } from "./spacing";
export { typography };
export type { TypographyToken } from "./typography";

export const tokens = {
  colors,
  semanticColors,
  spacing,
  typography,
} as const;
