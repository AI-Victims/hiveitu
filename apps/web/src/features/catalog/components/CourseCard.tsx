import { Button, Card, CardContent, Chip, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { CourseSummary, MyDemand } from "../api";

interface CourseCardProps {
  course: CourseSummary;
  myDemand?: MyDemand;
  detailPath: string;
  canManageDemand: boolean;
  isMutating: boolean;
  onAddDemand: (courseId: number) => void;
  onRemoveDemand: (courseId: number) => void;
}

export function CourseCard({
  course,
  myDemand,
  detailPath,
  canManageDemand,
  isMutating,
  onAddDemand,
  onRemoveDemand,
}: CourseCardProps) {
  const inMyList = myDemand !== undefined;

  return (
    <Card variant="outlined" sx={{ minWidth: 0 }}>
      <CardContent sx={{ minWidth: 0 }}>
        <Stack spacing={1.5}>
          <Stack
            direction="row"
            spacing={1}
            useFlexGap
            flexWrap="wrap"
            alignItems="center"
            justifyContent="space-between"
          >
            <Typography variant="subtitle2" color="primary" fontWeight={700}>
              {course.code}
            </Typography>
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
              <Chip
                size="small"
                variant="outlined"
                label={`${course.demand_count} talep`}
                aria-label={`${course.demand_count} öğrenci bu dersi almak istiyor`}
              />
              {inMyList ? (
                <Chip size="small" color="success" label="Listemde" />
              ) : null}
            </Stack>
          </Stack>

          <Typography
            variant="subtitle1"
            component="h2"
            fontWeight={600}
            sx={{ overflowWrap: "anywhere" }}
          >
            {course.name}
          </Typography>

          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ overflowWrap: "anywhere" }}
          >
            Eğitmenler:{" "}
            {course.instructors.length > 0
              ? course.instructors.join(", ")
              : "Aktif eğitmen bilgisi yok"}
          </Typography>

          {myDemand ? (
            <Typography
              variant="caption"
              color="text.secondary"
              sx={{ overflowWrap: "anywhere" }}
            >
              {myDemand.instructor
                ? `Seçili eğitmen: ${myDemand.instructor}${
                    myDemand.crn ? ` (CRN: ${myDemand.crn})` : ""
                  }`
                : "Eğitmen seçilmedi"}
            </Typography>
          ) : null}

          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={1}
            useFlexGap
            flexWrap="wrap"
          >
            <Button
              component={RouterLink}
              to={detailPath}
              variant="outlined"
            >
              Detay ve eğitmenler
            </Button>

            {canManageDemand ? (
              inMyList ? (
                <Button
                  type="button"
                  variant="outlined"
                  color="error"
                  disabled={isMutating}
                  onClick={() => onRemoveDemand(course.id)}
                >
                  Listemden çıkar
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="contained"
                  disabled={isMutating}
                  onClick={() => onAddDemand(course.id)}
                >
                  Almak istiyorum
                </Button>
              )
            ) : null}
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}
