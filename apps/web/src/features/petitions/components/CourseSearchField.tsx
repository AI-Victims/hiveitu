import {
  Alert,
  Box,
  Button,
  List,
  ListItemButton,
  ListItemText,
  TextField,
  Typography,
} from "@mui/material";
import { useDeferredValue, useState } from "react";

import { type CourseSummary, MIN_SEARCH_LENGTH, useCourseSearch } from "../api";
import { UnofferedPetitionMatches } from "./UnofferedPetitionMatches";

interface CourseSearchFieldProps {
  value: CourseSummary | null;
  onChange: (course: CourseSummary | null) => void;
  error?: string;
  /** Katalogda olmayan derslerin dilekçelerini de arar (dilekçe listesi). */
  includeUnoffered?: boolean;
}

/** Katalogdan ders seçimi: `GET /courses?q=` ile arar (en az 2 karakter). */
export function CourseSearchField({
  value,
  onChange,
  error,
  includeUnoffered = false,
}: CourseSearchFieldProps) {
  const [query, setQuery] = useState("");
  const deferredQuery = useDeferredValue(query);
  const results = useCourseSearch(deferredQuery);

  if (value) {
    return (
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          flexWrap: "wrap",
        }}
      >
        <Typography sx={{ overflowWrap: "anywhere" }}>
          <strong>{value.code}</strong> · {value.name}
        </Typography>
        <Button onClick={() => onChange(null)} sx={{ minHeight: 44 }}>
          Dersi değiştir
        </Button>
      </Box>
    );
  }

  const notFound = results.data?.length === 0 && (
    <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
      Ders bulunamadı.
    </Typography>
  );

  return (
    <Box>
      <TextField
        label="Ders ara"
        placeholder="Ders kodu veya adı (ör. BLG 101E)"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        error={Boolean(error)}
        helperText={error ?? "En az 2 karakter yazın."}
        fullWidth
      />
      {results.isError && <Alert severity="error">Dersler yüklenemedi.</Alert>}
      {results.data && results.data.length > 0 && (
        <List dense aria-label="Ders sonuçları">
          {results.data.map((course) => (
            <ListItemButton key={course.id} onClick={() => onChange(course)} sx={{ minHeight: 44 }}>
              <ListItemText primary={course.code} secondary={course.name} />
            </ListItemButton>
          ))}
        </List>
      )}
      {includeUnoffered && deferredQuery.trim().length >= MIN_SEARCH_LENGTH ? (
        <UnofferedPetitionMatches query={deferredQuery} empty={notFound} />
      ) : (
        notFound
      )}
    </Box>
  );
}
