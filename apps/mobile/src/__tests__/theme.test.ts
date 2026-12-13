import { semanticColors, spacing, typography } from "@hiveitu/tokens";

import { theme } from "../theme";

test("renk ve boşluk değerleri @hiveitu/tokens'tan gelir", () => {
  expect(theme.colors).toEqual(semanticColors);
  expect(theme.spacing).toEqual(spacing);
  expect(theme.fontSize).toEqual(typography.fontSize);
  expect(theme.fontFamily).toBe(typography.fontFamily.native);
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
