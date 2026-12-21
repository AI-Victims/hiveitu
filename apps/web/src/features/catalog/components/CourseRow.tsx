import Bookmark from "@mui/icons-material/Bookmark";
import BookmarkBorder from "@mui/icons-material/BookmarkBorder";
import { Box, ButtonBase, IconButton, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import type { MouseEvent } from "react";
import { Link as RouterLink } from "react-router-dom";

import type { CourseSummary } from "../api";

interface CourseRowProps {
  course: CourseSummary;
  inMyList: boolean;
  detailPath: string;
  canManageDemand: boolean;
  isMutating: boolean;
  onAddDemand: (courseId: number) => void;
  onRemoveDemand: (courseId: number) => void;
  /** Mobil görünümde kart tıklanınca detay bottom sheet'ini açar. */
  onOpen?: (event: MouseEvent<HTMLElement>) => void;
}

/**
 * Katalogdaki kompakt ders kartı: tamamı tıklanabilir, sağ üstte tek bir kaydet/kaldır
 * düğmesi vardır. Çerçeve yerine yüzey tonu ve aralık kullanılır; CRN/sayaçlar tabular-nums
 * hizasındadır.
 */
export function CourseRow({
  course,
  inMyList,
  detailPath,
  canManageDemand,
  isMutating,
  onAddDemand,
  onRemoveDemand,
  onOpen,
}: CourseRowProps) {
  const instructorText =
    course.instructors.length > 2
      ? `${course.instructors.slice(0, 2).join(", ")} (+${course.instructors.length - 2} eğitmen)`
      : course.instructors.join(", ");

  return (
    <Box
      component="li"
      sx={{
        position: "relative",
        borderRadius: 2,
        bgcolor: "action.hover",
        overflow: "hidden",
        borderTop: "1px solid",
        borderTopColor: (theme) =>
          theme.palette.mode === "dark" ? alpha(theme.palette.text.primary, 0.07) : "transparent",
        "&:hover": { bgcolor: "action.selected" },
      }}
    >
      <ButtonBase
        component={RouterLink}
        to={detailPath}
        onClick={onOpen}
        aria-label={`${course.code} ${course.name}, ${course.demand_count} talep${
          inMyList ? ", listemde" : ""
        }`}
        sx={{
          display: "block",
          width: "100%",
          minWidth: 0,
          textAlign: "left",
          px: 1.75,
          py: 1.25,
          pr: 8,
          color: "text.primary",
          "&:hover": { bgcolor: "transparent" },
        }}
      >
        <Stack spacing={0.5} sx={{ minWidth: 0 }} aria-hidden>
          <Stack
            direction="row"
            spacing={0.75}
            alignItems="center"
            sx={{ minWidth: 0 }}
          >
            <Typography
              component="span"
              sx={{
                color: "primary.main",
                fontWeight: 700,
                fontSize: 14,
                fontVariantNumeric: "tabular-nums",
              }}
            >
              {course.code}
            </Typography>
            {inMyList ? (
              <Box
                component="span"
                sx={(theme) => ({
                  borderRadius: 999,
                  px: 0.75,
                  py: 0.125,
                  fontSize: 11,
                  fontWeight: 600,
                  whiteSpace: "nowrap",
                  color: "success.main",
                  bgcolor: alpha(theme.palette.success.main, 0.14),
                })}
              >
                Listemde
              </Box>
            ) : null}
          </Stack>

          <Typography
            component="span"
            sx={{
              fontWeight: 600,
              fontSize: 15,
              lineHeight: 1.3,
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
          >
            {course.name}
          </Typography>

          {instructorText ? (
            <Typography
              component="span"
              color="text.secondary"
              noWrap
              sx={{ fontSize: 13, lineHeight: 1.3 }}
            >
              {instructorText}
            </Typography>
          ) : null}
        </Stack>
      </ButtonBase>

      <Box
        component="span"
        aria-hidden
        sx={{
          position: "absolute",
          top: 48,
          right: 4,
          width: 44,
          textAlign: "center",
          color: "text.secondary",
          fontSize: 11,
          lineHeight: 1.2,
          fontVariantNumeric: "tabular-nums",
          pointerEvents: "none",
        }}
      >
        {course.demand_count} talep
      </Box>

      {canManageDemand ? (
        <IconButton
          aria-label={inMyList ? "Listemden çıkar" : "Almak istiyorum"}
          aria-pressed={inMyList}
          disabled={isMutating}
          onClick={(event) => {
            event.stopPropagation();
            if (inMyList) onRemoveDemand(course.id);
            else onAddDemand(course.id);
          }}
          sx={{
            position: "absolute",
            top: 4,
            right: 4,
            zIndex: 1,
            width: 44,
            height: 44,
            color: inMyList ? "primary.main" : "text.secondary",
            transition: "transform 140ms ease, color 140ms ease",
            "&:hover": { bgcolor: "action.hover" },
            "&:active": { transform: "scale(0.9)" },
            "@media (prefers-reduced-motion: reduce)": {
              transition: "none",
              "&:active": { transform: "none" },
            },
          }}
        >
          {inMyList ? <Bookmark fontSize="small" /> : <BookmarkBorder fontSize="small" />}
        </IconButton>
      ) : null}
    </Box>
  );
}
