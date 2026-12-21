import { Box, Skeleton, Stack } from "@mui/material";

/** Katalog listesi yüklenirken gerçek kartların silüetini andıran sade iskelet satırlar. */
export function CourseListSkeleton({ count = 3 }: { count?: number }) {
  return (
    <Stack spacing={1} role="status" aria-label="Dersler yükleniyor">
      {Array.from({ length: count }, (_, index) => (
        <Box
          key={index}
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2,
            px: 2,
            py: 1.25,
            borderRadius: 2,
            bgcolor: "action.hover",
          }}
        >
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            <Skeleton variant="text" width="28%" height={16} />
            <Skeleton variant="text" width="68%" height={22} />
            <Skeleton variant="text" width="42%" height={14} />
          </Box>
          <Skeleton variant="rounded" width={44} height={44} sx={{ borderRadius: 2 }} />
        </Box>
      ))}
    </Stack>
  );
}

/** Ders detayı yüklenirken özet ve tercih bölümlerinin iskeleti. */
export function CourseDetailSkeleton() {
  return (
    <Stack spacing={1.5} role="status" aria-label="Ders bilgileri yükleniyor">
      <Box sx={{ p: 2, borderRadius: 2, bgcolor: "action.hover" }}>
        <Skeleton variant="text" width="24%" height={16} />
        <Skeleton variant="text" width="62%" height={28} />
        <Skeleton variant="text" width="40%" height={16} />
      </Box>
      <Box sx={{ p: 2, borderRadius: 2, bgcolor: "action.hover" }}>
        <Skeleton variant="text" width="32%" height={18} />
        <Skeleton variant="text" width="80%" height={20} />
        <Skeleton variant="text" width="72%" height={20} />
        <Skeleton variant="rounded" width={160} height={44} sx={{ borderRadius: 2, mt: 1 }} />
      </Box>
    </Stack>
  );
}
