import { Box, Typography } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";

import { coursePalette, splitCourseCode } from "./courseCode";

/**
 * Listelerde dersin bölüm renginde kod kutusu (BLG / 223E). Ekran okuyucu atlar: kullanan satır
 * ders kodunu yazıyla da göstermelidir.
 */
export function CourseCodeBadge({ code }: { code: string }) {
  const { letters, number } = splitCourseCode(code);
  return (
    <Box
      aria-hidden="true"
      data-testid="course-code-badge"
      sx={(theme) => {
        const tone = colorSchemes[`${coursePalette(code)}-${theme.palette.mode}`];
        return {
          flexShrink: 0,
          width: theme.spacing(12),
          height: theme.spacing(12),
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          borderRadius: 1,
          bgcolor: tone.primary,
          color: tone.primaryContrast,
        };
      }}
    >
      <Typography
        variant={letters.length > 3 ? "caption" : "body2"}
        noWrap
        sx={{ maxWidth: "100%", fontWeight: "fontWeightBold", lineHeight: 1.2 }}
      >
        {letters}
      </Typography>
      {number ? (
        <Typography variant="caption" noWrap sx={{ maxWidth: "100%", fontWeight: "fontWeightBold", lineHeight: 1.2 }}>
          {number}
        </Typography>
      ) : null}
    </Box>
  );
}
