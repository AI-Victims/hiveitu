import { Alert, List, ListItem, ListItemButton, ListItemText, Typography } from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink } from "react-router-dom";

import { useUnofferedSearch } from "../api";
import { petitionDetailPath, usePetitionsBasePath } from "../paths";

const TITLE = "Açılmayan ders dilekçeleri";

interface UnofferedPetitionMatchesProps {
  query: string;
  /** Hiç dilekçe eşleşmezse gösterilir. */
  empty: ReactNode;
}

/** Katalogda olmayan derslerin aramayla eşleşen dilekçeleri; satır dilekçeyi açar (#444). */
export function UnofferedPetitionMatches({ query, empty }: UnofferedPetitionMatchesProps) {
  const basePath = usePetitionsBasePath();
  const { data: petitions, isError } = useUnofferedSearch(query);

  if (isError) return <Alert severity="error">{TITLE} aranamadı.</Alert>;
  if (!petitions) return null;
  if (petitions.length === 0) return empty;
  return (
    <>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
        {TITLE}
      </Typography>
      <List dense aria-label={TITLE}>
        {petitions.map((petition) => (
          <ListItem key={petition.id} disablePadding>
            <ListItemButton
              component={RouterLink}
              to={petitionDetailPath(basePath, petition.id)}
              sx={{ minHeight: 44 }}
            >
              <ListItemText
                primary={petition.course_code}
                secondary={`${petition.course_name} · ${petition.signature_count} imza`}
                sx={{ overflowWrap: "anywhere" }}
              />
            </ListItemButton>
          </ListItem>
        ))}
      </List>
    </>
  );
}
