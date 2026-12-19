import {
  Card,
  CardContent,
  LinearProgress,
  Stack,
  Typography,
} from "@mui/material";

import type { InstructorPreference } from "../api";

interface InstructorPreferenceListProps {
  preferences: readonly InstructorPreference[];
  totalDemand: number;
}

export function InstructorPreferenceList({
  preferences,
  totalDemand,
}: InstructorPreferenceListProps) {
  return (
    <Card variant="outlined" sx={{ minWidth: 0 }}>
      <CardContent sx={{ minWidth: 0 }}>
        <Stack spacing={1.5}>
          <div>
            <Typography variant="h6" component="h2">
              Eğitmen Tercih Sayaçları
            </Typography>
            <Typography variant="caption" color="text.secondary">
              Eğitmen tercihi yalnızca sayaçtır; puanlama veya yorum içermez.
            </Typography>
          </div>

          {preferences.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              Bu ders için aktif eğitmen bilgisi bulunmuyor.
            </Typography>
          ) : (
            <Stack spacing={1.5}>
              {preferences.map((item) => {
                const percentage =
                  totalDemand > 0
                    ? Math.min(
                        100,
                        Math.round((item.count / totalDemand) * 100),
                      )
                    : 0;
                return (
                  <Stack key={item.instructor} spacing={0.5}>
                    <Stack
                      direction="row"
                      spacing={1}
                      justifyContent="space-between"
                      alignItems="baseline"
                      useFlexGap
                      flexWrap="wrap"
                    >
                      <Typography
                        variant="body2"
                        fontWeight={600}
                        sx={{ overflowWrap: "anywhere" }}
                      >
                        {item.instructor}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {item.count} öğrenci
                      </Typography>
                    </Stack>
                    <LinearProgress
                      variant="determinate"
                      value={percentage}
                      aria-label={`${item.instructor} tercih oranı`}
                    />
                  </Stack>
                );
              })}
            </Stack>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
