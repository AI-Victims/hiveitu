import { Box } from "@mui/material";
import { colorSchemes } from "@hiveitu/tokens";

import { clubInitials, clubPalette } from "../clubLook";
import type { EventOut } from "../types";

/** Kulübün renginde baş harfli kutu. Süstür: kulübün adı yanında yazar, ekran okuyucu atlar. */
export function ClubBadge({ club }: { club: EventOut["club"] }) {
  return (
    <Box
      aria-hidden="true"
      sx={(theme) => {
        const tone = colorSchemes[`${clubPalette(club.id)}-${theme.palette.mode}`];
        return {
          flexShrink: 0,
          width: theme.spacing(12),
          height: theme.spacing(12),
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          borderRadius: 1,
          bgcolor: tone.primary,
          color: tone.primaryContrast,
          fontWeight: "fontWeightBold",
        };
      }}
    >
      {clubInitials(club.name)}
    </Box>
  );
}
