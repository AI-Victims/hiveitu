import { Alert, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { type ReactNode, useId } from "react";

import { isAdmin, useMe, useThreshold } from "../api";
import { CourseImportForm } from "../components/CourseImportForm";
import { ThresholdForm } from "../components/ThresholdForm";
import { FORBIDDEN_MESSAGE, errorMessage, isForbidden } from "../errors";

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <Paper component="section" aria-labelledby={id} variant="outlined" sx={{ p: 2, minWidth: 0 }}>
      <Stack spacing={2} sx={{ minWidth: 0 }}>
        <Typography id={id} variant="h6" component="h2">
          {title}
        </Typography>
        {children}
      </Stack>
    </Paper>
  );
}

export function CatalogPage() {
  const me = useMe();
  const admin = isAdmin(me.data);
  const threshold = useThreshold(admin);

  if (me.isPending) {
    return <CircularProgress aria-label="Yükleniyor" />;
  }
  if (me.isError) {
    return <Alert severity="error">{errorMessage(me.error)}</Alert>;
  }
  if (!admin || isForbidden(threshold.error)) {
    return (
      <Stack sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
        <Alert severity="warning">{FORBIDDEN_MESSAGE}</Alert>
      </Stack>
    );
  }

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <Typography variant="h5" component="h1">
        Ders kataloğu
      </Typography>
      <Section title="Ders listesi yükle">
        <CourseImportForm />
      </Section>
      <Section title="Dilekçe imza eşiği">
        {threshold.isPending && <CircularProgress aria-label="Eşik yükleniyor" />}
        {threshold.isError && <Alert severity="error">{errorMessage(threshold.error)}</Alert>}
        {threshold.data && <ThresholdForm current={threshold.data} />}
      </Section>
    </Stack>
  );
}
