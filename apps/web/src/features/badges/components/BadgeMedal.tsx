import Lock from "@mui/icons-material/Lock";
import { Box } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";

import type { Badge } from "../api";
import { badgeLook } from "../look";

const HEXAGON = "polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%)";

/**
 * Petek şeklinde rozet madalyonu (#463). Kazanılan rozet kategorisinin renginde, kazanılmayan
 * gri ve kilitlidir. Süs amaçlıdır: durum rozetin yanındaki yazıda da vardır.
 */
export function BadgeMedal({
  badge,
  size,
  preview = false,
}: {
  badge: Badge;
  size: number;
  /** Kazanılmamış rozeti kilitsiz ve renkli çizer ("Sıradaki" kutusu). */
  preview?: boolean;
}) {
  const { palette, Icon } = badgeLook(badge);
  const locked = !badge.earned_at && !preview;

  return (
    <Box
      aria-hidden
      sx={{ position: "relative", width: size * 0.9, height: size, flexShrink: 0 }}
    >
      <Box
        sx={(theme) => {
          const tone = colorSchemes[`${palette}-${theme.palette.mode}`];
          return {
            width: "100%",
            height: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            clipPath: HEXAGON,
            bgcolor: locked ? "divider" : tone.primary,
            color: locked ? "text.secondary" : tone.primaryContrast,
            // İnce iç çerçeve: iki petek arasında kalan şerit.
            "&::before, &::after": {
              content: '""',
              position: "absolute",
              clipPath: HEXAGON,
            },
            "&::before": { inset: "8%", bgcolor: "currentColor", opacity: 0.45 },
            "&::after": {
              inset: "11%",
              bgcolor: locked ? "divider" : tone.primary,
            },
          };
        }}
      >
        <Icon sx={{ position: "relative", zIndex: 1, fontSize: size * 0.42 }} />
      </Box>
      {locked ? (
        <Box
          data-testid="badge-lock"
          sx={{
            position: "absolute",
            zIndex: 1,
            right: 0,
            bottom: 0,
            width: size * 0.3,
            height: size * 0.3,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: "50%",
            bgcolor: "background.paper",
            color: "text.secondary",
          }}
        >
          <Lock sx={{ fontSize: size * 0.2 }} />
        </Box>
      ) : null}
    </Box>
  );
}
