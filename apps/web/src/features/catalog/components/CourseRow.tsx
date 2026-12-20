import AddCircleOutline from "@mui/icons-material/AddCircleOutline";
import CheckCircle from "@mui/icons-material/CheckCircle";
import { Box, ButtonBase, IconButton, Stack, Typography } from "@mui/material";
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
}

/**
 * Katalogdaki ders satırı (#372): X'teki gibi ince ve sade. Üstte kod ve küçük talep sayısı, altında
 * ad; sağda listeye ekle/çıkar düğmesi. Eğitmenler geniş ekranda adın altında, telefonda yalnızca
 * detay sayfasında.
 */
export function CourseRow({
  course,
  inMyList,
  detailPath,
  canManageDemand,
  isMutating,
  onAddDemand,
  onRemoveDemand,
}: CourseRowProps) {
  return (
    <Box
      component="li"
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 1,
        pr: 1,
        borderBottom: 1,
        borderColor: "divider",
        "&:last-of-type": { borderBottom: 0 },
      }}
    >
      <ButtonBase
        component={RouterLink}
        to={detailPath}
        aria-label={`${course.code} ${course.name}, ${course.demand_count} talep${
          inMyList ? ", listemde" : ""
        }`}
        sx={{
          flex: 1,
          minWidth: 0,
          justifyContent: "flex-start",
          textAlign: "left",
          px: 2,
          py: 1.25,
          "&:hover": { bgcolor: "action.hover" },
        }}
      >
        <Stack spacing={0.25} sx={{ minWidth: 0 }} aria-hidden>
          <Typography variant="body2" color="text.secondary" noWrap>
            <Box
              component="span"
              sx={{ color: "primary.main", fontWeight: 700 }}
            >
              {course.code}
            </Box>
            {` · ${course.demand_count} talep`}
            {inMyList ? (
              <Box component="span" sx={{ color: "success.main" }}>
                {" · Listemde"}
              </Box>
            ) : null}
          </Typography>
          <Typography
            variant="body1"
            component="span"
            sx={{
              fontWeight: 600,
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
              overflowWrap: "anywhere",
            }}
          >
            {course.name}
          </Typography>
          {course.instructors.length > 0 ? (
            <Typography
              variant="body2"
              color="text.secondary"
              noWrap
              sx={{ display: { xs: "none", sm: "block" } }}
            >
              {course.instructors.join(", ")}
            </Typography>
          ) : null}
        </Stack>
      </ButtonBase>

      {canManageDemand ? (
        inMyList ? (
          <IconButton
            aria-label="Listemden çıkar"
            color="primary"
            disabled={isMutating}
            onClick={() => onRemoveDemand(course.id)}
            sx={{ width: 44, height: 44 }}
          >
            <CheckCircle />
          </IconButton>
        ) : (
          <IconButton
            aria-label="Almak istiyorum"
            disabled={isMutating}
            onClick={() => onAddDemand(course.id)}
            sx={{ width: 44, height: 44, color: "text.secondary" }}
          >
            <AddCircleOutline />
          </IconButton>
        )
      ) : null}
    </Box>
  );
}
