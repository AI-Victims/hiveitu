import Bookmark from "@mui/icons-material/Bookmark";
import { Box, ButtonBase, IconButton, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import type { MouseEvent } from "react";
import { Link as RouterLink } from "react-router-dom";

import type { MyDemand } from "../api";
import { CrnCopy } from "./CrnCopy";

interface MyDemandCardProps {
  item: MyDemand;
  detailPath: string;
  isMutating: boolean;
  onRemoveDemand: (courseId: number, restoreCrn?: string | null) => void;
  /** Mobil görünümde kart tıklanınca detay bottom sheet'ini açar. */
  onOpen?: (event: MouseEvent<HTMLElement>) => void;
}

/**
 * "Listem" sekmesindeki kompakt ders kartı. Aktif derslerin tamamı tıklanabilir; listeden
 * çıkarma sağ üstteki tek düğmedir. CRN tıklanınca kartı açmadan panoya kopyalanır.
 */
export function MyDemandCard({
  item,
  detailPath,
  isMutating,
  onRemoveDemand,
  onOpen,
}: MyDemandCardProps) {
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
        ...(item.is_active ? { "&:hover": { bgcolor: "action.selected" } } : {}),
      }}
    >
      {item.is_active ? (
        <ButtonBase
          component={RouterLink}
          to={detailPath}
          onClick={onOpen}
          aria-label={`${item.code} ${item.name}`}
          sx={{ position: "absolute", inset: 0, zIndex: 0, borderRadius: 2 }}
        />
      ) : null}

      <Box
        sx={{
          position: "relative",
          zIndex: 1,
          px: 1.75,
          py: 1.25,
          pr: 8,
          pointerEvents: item.is_active ? "none" : "auto",
        }}
      >
        <Stack spacing={0.5} sx={{ minWidth: 0 }}>
          <Stack direction="row" spacing={0.75} alignItems="center" sx={{ minWidth: 0 }}>
            <Typography
              component="span"
              sx={{
                color: "primary.main",
                fontWeight: 700,
                fontSize: 14,
                fontVariantNumeric: "tabular-nums",
              }}
            >
              {item.code}
            </Typography>
            {!item.is_active ? (
              <Box
                component="span"
                sx={(theme) => ({
                  borderRadius: 999,
                  px: 0.75,
                  py: 0.125,
                  fontSize: 11,
                  fontWeight: 600,
                  whiteSpace: "nowrap",
                  color: "warning.main",
                  bgcolor: alpha(theme.palette.warning.main, 0.14),
                })}
              >
                Pasif ders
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
            {item.name}
          </Typography>

          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 0.5,
              flexWrap: "wrap",
              minWidth: 0,
            }}
          >
            <Typography
              component="span"
              color="text.secondary"
              noWrap
              sx={{ fontSize: 13, lineHeight: 1.3 }}
            >
              {item.instructor ?? "Eğitmen tercihi yok"}
            </Typography>
            {item.instructor && item.crn ? (
              <Typography
                component="span"
                color="text.secondary"
                sx={{ fontSize: 13, lineHeight: 1 }}
              >
                ·
              </Typography>
            ) : null}
            {item.crn ? (
              <Box component="span" sx={{ display: "inline-flex", pointerEvents: "auto" }}>
                <CrnCopy crn={item.crn} />
              </Box>
            ) : null}
          </Box>

          {!item.is_active ? (
            <Typography component="span" sx={{ fontSize: 12, color: "warning.main" }}>
              Bu ders son katalog yüklemesinde kaldırıldı; talebiniz korunuyor.
            </Typography>
          ) : null}
        </Stack>
      </Box>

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
          zIndex: 1,
        }}
      >
        {item.demand_count} talep
      </Box>

      <IconButton
        aria-label="Listemden çıkar"
        disabled={isMutating}
        onClick={(event) => {
          event.stopPropagation();
          onRemoveDemand(item.course_id, item.crn);
        }}
        sx={{
          position: "absolute",
          top: 4,
          right: 4,
          zIndex: 2,
          width: 44,
          height: 44,
          color: "primary.main",
          transition: "transform 140ms ease, color 140ms ease",
          "&:hover": { bgcolor: "action.hover" },
          "&:active": { transform: "scale(0.9)" },
          "@media (prefers-reduced-motion: reduce)": {
            transition: "none",
            "&:active": { transform: "none" },
          },
        }}
      >
        <Bookmark fontSize="small" />
      </IconButton>
    </Box>
  );
}
