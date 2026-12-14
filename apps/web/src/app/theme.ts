import { createTheme } from "@mui/material/styles";
import {
  semanticColors,
  spacing as spacingTokens,
  typography as typographyTokens,
} from "@hiveitu/tokens";

export const theme = createTheme({
  palette: {
    primary: {
      main: semanticColors.primary,
      contrastText: semanticColors.primaryContrast,
    },
    secondary: {
      main: semanticColors.secondary,
      contrastText: semanticColors.secondaryContrast,
    },
    background: {
      default: semanticColors.background,
      paper: semanticColors.surface,
    },
    text: {
      primary: semanticColors.textPrimary,
      secondary: semanticColors.textSecondary,
    },
    divider: semanticColors.border,
    success: { main: semanticColors.success },
    warning: { main: semanticColors.warning },
    error: { main: semanticColors.error },
    info: { main: semanticColors.info },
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
        },
      },
    },
  },
});
