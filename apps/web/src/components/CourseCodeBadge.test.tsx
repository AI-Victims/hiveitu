// @vitest-environment jsdom
import { ThemeProvider } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { createAppTheme } from "../app/theme";
import { CourseCodeBadge } from "./CourseCodeBadge";
import { COURSE_PALETTES, coursePalette, splitCourseCode } from "./courseCode";

afterEach(cleanup);

describe("coursePalette", () => {
  it.each([
    ["BLG 223E", "civit"],
    ["BLG 101", "civit"],
    ["MAT 103E", "adacayi"],
    ["FIZ 101E", "murdum"],
    ["ING 201E", "kiremit"],
    ["EKO 201", "kehribar"],
    ["PYZO 253", "tas"],
    ["ÇEV 101", "arduvaz"],
    ["", "arduvaz"],
  ])("%s dersinin paleti %s", (code, palette) => {
    expect(coursePalette(code)).toBe(palette);
  });

  it("bilinen ve bilinmeyen her bölüm kodu paletlerden birini alır", () => {
    for (const letters of ["XYZ", "QW", "ŞĞÜÖ", "ITB"]) {
      expect(COURSE_PALETTES).toContain(coursePalette(`${letters} 999`));
    }
  });
});

describe("splitCourseCode", () => {
  it.each([
    ["BLG 223E", "BLG", "223E"],
    ["PYZO 253", "PYZO", "253"],
    ["ÇEV101", "ÇEV", "101"],
    ["Seminer", "Seminer", ""],
    ["", "", ""],
  ])("%s kodunu harflere ve numaraya ayırır", (code, letters, number) => {
    expect(splitCourseCode(code)).toEqual({ letters, number });
  });
});

function luminance(rgb: string): number {
  const weights = [0.2126, 0.7152, 0.0722];
  return weights.reduce((sum, weight, index) => {
    const value = Number(rgb.match(/\d+/g)?.[index]) / 255;
    return sum + weight * (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  }, 0);
}

describe("CourseCodeBadge", () => {
  it.each(["light", "dark"] as const)("rengi dersin bölümünden gelir, tonu temaya uyar: %s", (mode) => {
    render(
      <ThemeProvider theme={createAppTheme(`arduvaz-${mode}`)}>
        <CourseCodeBadge code="MAT 103E" />
      </ThemeProvider>,
    );

    const style = getComputedStyle(screen.getByTestId("course-code-badge"));
    const tone = colorSchemes[`adacayi-${mode}`];
    expect(style.backgroundColor).toBe(tone.primary);
    expect(style.color).toBe(tone.primaryContrast);
    expect([style.width, style.height]).toEqual(["48px", "48px"]);
  });

  it("harfleri ve numarayı ayrı satırlarda gösterir; ekran okuyucu atlar", () => {
    render(<CourseCodeBadge code="BLG 223E" />);

    expect(screen.getByText("BLG")).toBeTruthy();
    expect(screen.getByText("223E")).toBeTruthy();
    expect(screen.getByTestId("course-code-badge").getAttribute("aria-hidden")).toBe("true");
  });

  it("dört harfli bölüm kodu kutuya sığsın diye küçük yazılır", () => {
    render(
      <ThemeProvider theme={createAppTheme("kehribar-light")}>
        <CourseCodeBadge code="ÇĞÖM 499E" />
        <CourseCodeBadge code="BLG 223E" />
      </ThemeProvider>,
    );
    const size = (text: string) => getComputedStyle(screen.getByText(text)).fontSize;

    expect(size("ÇĞÖM")).toBe(size("499E"));
    expect(size("BLG")).not.toBe(size("223E"));
  });

  it("numarasız kodda boş satır bırakmaz", () => {
    render(<CourseCodeBadge code="Seminer" />);

    expect(screen.getByTestId("course-code-badge").children).toHaveLength(1);
  });

  it.each(COURSE_PALETTES.flatMap((name) => [`${name}-light`, `${name}-dark`] as const))(
    "%s kutusunda kod okunur (en az 4,5:1)",
    (scheme) => {
      const { primary, primaryContrast } = colorSchemes[scheme];
      const box = luminance(primary) + 0.05;
      const text = luminance(primaryContrast) + 0.05;
      expect(Math.max(box / text, text / box)).toBeGreaterThanOrEqual(4.5);
    },
  );
});
