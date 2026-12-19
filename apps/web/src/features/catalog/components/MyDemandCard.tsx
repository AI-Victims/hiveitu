import { Button, Card, CardContent, Chip, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { MyDemand } from "../api";

interface MyDemandCardProps {
  item: MyDemand;
  detailPath: string;
  isMutating: boolean;
  onRemoveDemand: (courseId: number) => void;
}

export function MyDemandCard({
  item,
  detailPath,
  isMutating,
  onRemoveDemand,
}: MyDemandCardProps) {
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
              {item.code}
            </Typography>
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
              <Chip
                size="small"
                variant="outlined"
                label={`${item.demand_count} talep`}
                aria-label={`${item.demand_count} öğrenci bu dersi almak istiyor`}
              />
              {!item.is_active ? (
                <Chip size="small" color="warning" label="Pasif ders" />
              ) : null}
            </Stack>
          </Stack>

          <Typography
            variant="subtitle1"
            component="h2"
            fontWeight={600}
            sx={{ overflowWrap: "anywhere" }}
          >
            {item.name}
          </Typography>

          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ overflowWrap: "anywhere" }}
          >
            {item.instructor
              ? `Seçili eğitmen: ${item.instructor}${
                  item.crn ? ` (CRN: ${item.crn})` : ""
                }`
              : "Eğitmen seçilmedi"}
          </Typography>

          {!item.is_active ? (
            <Typography variant="caption" color="warning.main">
              Bu ders son katalog yüklemesinde kaldırıldı; talebiniz korunuyor.
            </Typography>
          ) : null}

          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={1}
            useFlexGap
            flexWrap="wrap"
          >
            {item.is_active ? (
              <Button
                component={RouterLink}
                to={detailPath}
                variant="outlined"
              >
                Detay ve eğitmenler
              </Button>
            ) : null}
            <Button
              type="button"
              variant="outlined"
              color="error"
              disabled={isMutating}
              onClick={() => onRemoveDemand(item.course_id)}
            >
              Listemden çıkar
            </Button>
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}
