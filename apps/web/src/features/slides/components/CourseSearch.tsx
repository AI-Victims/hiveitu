import { Alert, List, ListItemButton, ListItemText, Stack, TextField, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { CourseCodeBadge } from "../../../components/CourseCodeBadge";
import { useCourseSearch } from "../api";
import { Loading, RetryAlert, useSlidesBase, wrapText } from "./common";

const QUERY_MAX = 100;
const DELAY_MS = 300;

/** Tüm derslerde arar; üye olunmayan bir dersin sayfasına giriş yolu (moderatör, yönetici ya da katılmak isteyen öğrenci). */
export function CourseSearch() {
  const base = useSlidesBase();
  const [text, setText] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setTerm(text.trim()), DELAY_MS);
    return () => clearTimeout(timer);
  }, [text]);
  const search = useCourseSearch(term);
  const items = search.data?.items ?? [];

  return (
    <Stack spacing={1} component="section" aria-label="Ders arama">
      <TextField
        type="search"
        label="Ders ara"
        helperText="Ders kodu ya da adıyla arayın. Üye olmadığınız dersler de aranır."
        value={text}
        onChange={(event) => setText(event.target.value)}
        slotProps={{ htmlInput: { maxLength: QUERY_MAX } }}
        fullWidth
      />
      {term !== "" &&
        (search.isPending ? (
          <Loading />
        ) : search.isError ? (
          <RetryAlert error={search.error} onRetry={() => void search.refetch()} />
        ) : items.length === 0 ? (
          <Alert severity="info">Bu aramayla eşleşen ders yok.</Alert>
        ) : (
          <>
            <List disablePadding aria-label="Arama sonuçları">
              {items.map((course) => (
                <ListItemButton
                  key={course.id}
                  divider
                  component={RouterLink}
                  to={`${base}/courses/${course.id}`}
                  sx={{ gap: 3 }}
                >
                  <CourseCodeBadge code={course.code} />
                  <ListItemText primary={course.name} secondary={course.code} sx={wrapText} />
                </ListItemButton>
              ))}
            </List>
            {search.data?.next_cursor && (
              <Typography variant="body2" color="text.secondary">
                Daha fazla sonuç var; aramayı daraltın.
              </Typography>
            )}
          </>
        ))}
    </Stack>
  );
}
