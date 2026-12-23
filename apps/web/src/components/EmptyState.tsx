import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

import communitiesImage from "./empty-state/communities.svg";
import eventsImage from "./empty-state/events.svg";
import listingsImage from "./empty-state/listings.svg";
import notificationsImage from "./empty-state/notifications.svg";
import petitionsImage from "./empty-state/petitions.svg";
import slidesImage from "./empty-state/slides.svg";
import studyGroupsImage from "./empty-state/study-groups.svg";

export const EMPTY_ILLUSTRATIONS = {
  listings: listingsImage,
  petitions: petitionsImage,
  communities: communitiesImage,
  slides: slidesImage,
  "study-groups": studyGroupsImage,
  notifications: notificationsImage,
  events: eventsImage,
} as const;

interface EmptyStateProps {
  illustration: keyof typeof EMPTY_ILLUSTRATIONS;
  title: string;
  description?: string;
  /** Yalnızca kullanıcının yapabileceği bir işlem varsa verilir. */
  action?: ReactNode;
  headingLevel?: "h2" | "h3";
}

/**
 * Tam sayfa boş ekran (#464): çizim, başlık, açıklama ve isteğe bağlı düğme.
 * Hata ve yükleniyor durumları için kullanılmaz. Çizim süstür, ekran okuyucu atlar; metin
 * `status` olduğu için süzgeç değişip liste boşalınca duyurulur.
 */
export function EmptyState({
  illustration,
  title,
  description,
  action,
  headingLevel = "h2",
}: EmptyStateProps) {
  return (
    <Stack alignItems="center" spacing={2} sx={{ py: 3, px: 1, textAlign: "center" }}>
      <Box
        component="img"
        src={EMPTY_ILLUSTRATIONS[illustration]}
        alt=""
        width={280}
        height={192}
        data-testid={`empty-illustration-${illustration}`}
        sx={{ display: "block", width: 224, maxWidth: "100%", height: "auto" }}
      />
      <Box role="status" sx={{ maxWidth: 420, overflowWrap: "anywhere" }}>
        {/* Tema yalnızca h2'yi kalın yapar; h3 de aynı görünsün. */}
        <Typography variant="h6" component={headingLevel} sx={{ fontWeight: "fontWeightBold" }}>
          {title}
        </Typography>
        {description ? (
          <Typography color="text.secondary" sx={{ mt: 0.5 }}>
            {description}
          </Typography>
        ) : null}
      </Box>
      {action}
    </Stack>
  );
}
