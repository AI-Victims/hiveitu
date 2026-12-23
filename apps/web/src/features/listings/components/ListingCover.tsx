import { Box } from "@mui/material";

import gameImage from "../assets/game.svg";
import otherImage from "../assets/other.svg";
import sportImage from "../assets/sport.svg";
import type { ListingCategory } from "../form";

const IMAGES: Record<ListingCategory, string> = {
  sport: sportImage,
  game: gameImage,
  other: otherImage,
};

interface ListingCoverProps {
  category: ListingCategory;
  /** İptal edilen ilanda görsel soluk görünür. */
  dimmed?: boolean;
  maxHeight?: number;
}

/**
 * Kategorinin hazır görseli (#462). Yalnızca süs: kategori metin olarak da yazar, ekran okuyucu atlar.
 * Yer baştan ayrıldığı için görsel geç gelse ya da yüklenemese de kart oynamaz; düz renk kalır.
 */
export function ListingCover({ category, dimmed = false, maxHeight = 160 }: ListingCoverProps) {
  return (
    <Box
      sx={{ width: "100%", aspectRatio: "8 / 3", maxHeight, overflow: "hidden", bgcolor: "action.hover" }}
    >
      <Box
        component="img"
        src={IMAGES[category]}
        alt=""
        data-testid={`listing-image-${category}`}
        sx={{
          display: "block",
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity: dimmed ? 0.45 : 1,
        }}
      />
    </Box>
  );
}
