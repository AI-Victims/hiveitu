import { Box, Chip } from "@mui/material";
import { useEffect } from "react";
import { useLocation } from "react-router-dom";

import { useUnreadCountQuery } from "../api";
import { useHasSession } from "./SessionGate";

/** 99'dan büyük sayılar menüde taşmasın diye kısaltılır. */
export function formatUnreadCount(count: number): string {
  return count > 99 ? "99+" : String(count);
}

/**
 * Menüdeki "Bildirimler" öğesinin yanındaki okunmamış sayısı (FR-37, ADR-0009 §2.3).
 * Sekme görünürken 30 saniyede bir ve her sayfa değişiminde yenilenir; oturum yoksa veya sayı
 * sıfırsa hiçbir şey çizmez.
 */
export function UnreadNavBadge() {
  const authenticated = useHasSession();
  const { pathname } = useLocation();
  const unread = useUnreadCountQuery(authenticated);
  const { refetch } = unread;

  useEffect(() => {
    if (authenticated) {
      void refetch();
    }
  }, [authenticated, pathname, refetch]);

  const count = unread.data ?? 0;
  if (!authenticated || count <= 0) {
    return null;
  }

  return (
    <Chip
      component="span"
      size="small"
      color="error"
      data-testid="unread-nav-badge"
      sx={{ fontWeight: 700, cursor: "inherit" }}
      label={
        <>
          <span aria-hidden="true">{formatUnreadCount(count)}</span>
          <Box component="span" sx={visuallyHidden}>
            {`${count} okunmamış`}
          </Box>
        </>
      }
    />
  );
}

/** Yalnızca ekran okuyucunun okuyacağı metin. */
const visuallyHidden = {
  position: "absolute",
  width: "1px",
  height: "1px",
  overflow: "hidden",
  clip: "rect(0 0 0 0)",
  whiteSpace: "nowrap",
} as const;
