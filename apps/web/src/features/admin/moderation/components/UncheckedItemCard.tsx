import { Button, Card, CardActions, CardContent, Chip, Stack, Typography } from "@mui/material";

import type { UncheckedItem } from "../api";
import { AuthorLine, TYPE_LABELS, formatDate, wrapText } from "./common";

type Props = { item: UncheckedItem; busy: boolean; onQueue: (item: UncheckedItem) => void };

export function UncheckedItemCard({ item, busy, onQueue }: Props) {
  const label = TYPE_LABELS[item.item_type];
  return (
    <Card component="article" aria-label={`${label} (kontrol ${item.id})`} variant="outlined">
      <CardContent>
        <Stack spacing={1}>
          <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
            <Chip size="small" color="primary" label={label} />
            {item.community_id !== null && (
              <Typography variant="caption" color="text.secondary">
                Topluluk no: {item.community_id}
              </Typography>
            )}
          </Stack>
          <AuthorLine author={item.author} />
          <Typography variant="body1" sx={wrapText} color={item.current_text === null ? "text.secondary" : undefined}>
            {item.current_text ?? "İçerik kaldırılmış ya da silinmiş."}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Son deneme: {formatDate(item.check_started_at)}
            {item.invalid_answers > 0 ? ` · ${item.invalid_answers} geçersiz AI yanıtı` : ""}
          </Typography>
        </Stack>
      </CardContent>
      <CardActions>
        <Button variant="contained" disabled={busy} onClick={() => onQueue(item)}>
          Kuyruğa al
        </Button>
      </CardActions>
    </Card>
  );
}
