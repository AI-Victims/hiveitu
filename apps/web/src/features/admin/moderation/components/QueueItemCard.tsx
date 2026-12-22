import { Box, Button, Card, CardActions, CardContent, Checkbox, Chip, Stack, Typography } from "@mui/material";

import type { ReactNode } from "react";

import type { ItemState, QueueItem } from "../api";
import { AuthorLine, TYPE_LABELS, categoryLabel, formatDate, wrapText } from "./common";

const STATE_LABELS: Record<ItemState, string> = {
  open: "Açık",
  removed: "Kaldırıldı",
  dismissed: "Reddedildi",
};

type Props = {
  item: QueueItem;
  busy: boolean;
  selected: boolean;
  onSelect: (item: QueueItem, selected: boolean) => void;
  onRemove: (item: QueueItem) => void;
  onDismiss: (item: QueueItem) => void;
  onCommunity: (communityId: number) => void;
};

/** Daha önce reddedilmiş açık öğede toplamın kaçının yeni olduğu da yazılır. */
function reportCountText(item: QueueItem): string {
  if (item.report_count === 0) return "Bildirim yok; AI işaretledi ya da bir moderatör kuyruğa aldı.";
  const total = `${item.report_count} bildirim`;
  // Bildirimi yokken reddedilen öğede toplam ile yeni sayı eşittir; zamanı bilinmeyen eski
  // reddetmede ise yalnızca sayılar farklıdır.
  const dismissedBefore = item.dismissed_at !== null || item.new_report_count !== item.report_count;
  if (item.state !== "open" || !dismissedBefore) return total;
  return `${total} · ${item.new_report_count > 0 ? `${item.new_report_count} yeni` : "yeni bildirim yok"}`;
}

type AiFlag = QueueItem["ai_flags"][number];

function TextBlock({ title, text, flags = [] }: { title: string; text: string; flags?: AiFlag[] }) {
  return (
    <Box>
      <Typography variant="caption" color="text.secondary" component="p">
        {title}
      </Typography>
      <Typography variant="body1" sx={wrapText}>
        {text}
      </Typography>
      {flags.map((flag) => (
        <AiFlagInfo key={flag.content_version} flag={flag} />
      ))}
    </Box>
  );
}

function AiFlagInfo({ flag }: { flag: AiFlag }): ReactNode {
  return (
    <Typography variant="body2" color="warning.main" sx={wrapText}>
      AI işaretledi (sürüm {flag.content_version}) · {flag.score.toFixed(2)} · {categoryLabel(flag.category)} ·{" "}
      {flag.reason}
    </Typography>
  );
}

function CommunityButton({
  id,
  disabled,
  onClick,
}: {
  id: number;
  disabled: boolean;
  onClick: (id: number) => void;
}) {
  return (
    <Button
      size="small"
      title="Bu topluluğa göre süz"
      disabled={disabled}
      onClick={() => onClick(id)}
      sx={{ minHeight: 44 }}
    >
      Topluluk no: {id}
    </Button>
  );
}

export function QueueItemCard({ item, busy, selected, onSelect, onRemove, onDismiss, onCommunity }: Props) {
  const label = TYPE_LABELS[item.item_type];
  const removed = item.state === "removed";
  const shownText = item.current_text ?? item.removed_text;
  const otherTexts = item.reported_texts.filter((reported) => reported.text !== shownText);

  // AI işaretli sürümün metni zaten bir blokta görünüyorsa bilgi o bloğa eklenir; yoksa ayrı blok olur.
  const flagsOfCurrent = item.ai_flags.filter((flag) => flag.text === shownText);
  const flagsOfOther = (version: number, text: string) =>
    item.ai_flags.filter((flag) => flag.text !== shownText && (flag.content_version === version || flag.text === text));
  const claimed = new Set(flagsOfCurrent);
  for (const reported of otherTexts) for (const flag of flagsOfOther(reported.content_version, reported.text)) claimed.add(flag);
  const standaloneFlags = item.ai_flags.filter((flag) => !claimed.has(flag));

  return (
    <Card component="article" aria-label={`${label} (kayıt ${item.id})`} variant="outlined">
      <CardContent>
        <Stack spacing={1.5}>
          <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
            {item.state === "open" && (
              <Checkbox
                checked={selected}
                disabled={busy}
                onChange={(_, checked) => onSelect(item, checked)}
                slotProps={{ input: { "aria-label": `${label} (kayıt ${item.id}) seç` } }}
                sx={{ minWidth: 44, minHeight: 44 }}
              />
            )}
            <Chip size="small" color="primary" label={label} />
            <Chip size="small" variant="outlined" label={STATE_LABELS[item.state]} />
            {item.community_id !== null && (
              <CommunityButton id={item.community_id} disabled={busy} onClick={onCommunity} />
            )}
          </Stack>

          <AuthorLine author={item.author} />

          {item.current_text !== null ? (
            <TextBlock title="Şu anki metin" text={item.current_text} flags={flagsOfCurrent} />
          ) : (
            !removed && (
              <Typography variant="body2" color="text.secondary">
                İçerik silinmiş ya da kaynağı kaldırılmış.
              </Typography>
            )
          )}

          {removed && (
            <Stack spacing={0.5}>
              {item.removed_text !== null && <TextBlock title="Kaldırılan metin" text={item.removed_text} />}
              <Typography variant="body2" color="text.secondary" sx={wrapText}>
                Kaldıran: {item.removed_by?.full_name ?? "Bilinmiyor"}
                {item.removed_at ? ` · ${formatDate(item.removed_at)}` : ""}
              </Typography>
            </Stack>
          )}

          {otherTexts.map((reported) => (
            <TextBlock
              key={reported.content_version}
              title={`Bildirilen metin (sürüm ${reported.content_version})`}
              text={reported.text}
              flags={flagsOfOther(reported.content_version, reported.text)}
            />
          ))}

          {standaloneFlags.map((flag) => (
            <TextBlock
              key={`flag-${flag.content_version}`}
              title={`İşaretlenen metin (sürüm ${flag.content_version})`}
              text={flag.text}
              flags={[flag]}
            />
          ))}

          <Box>
            <Typography variant="subtitle2">
              {reportCountText(item)}
            </Typography>
            {item.dismissed_at !== null && (
              <Typography variant="body2" color="text.secondary">
                Son reddetme: {formatDate(item.dismissed_at)}
              </Typography>
            )}
            {item.reports.length > 0 && (
              <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
                {item.reports.map((report) => (
                  <Typography
                    component="li"
                    variant="body2"
                    key={`${report.reporter.id}-${report.created_at}`}
                    sx={wrapText}
                  >
                    {report.reporter.full_name}: {report.reason}{" "}
                    <Typography component="span" variant="caption" color="text.secondary">
                      ({formatDate(report.created_at)})
                    </Typography>
                  </Typography>
                ))}
              </Box>
            )}
          </Box>

          {item.ai_score !== null && item.ai_score !== undefined && (
            <Box>
              <Typography variant="subtitle2">
                AI puanı: {item.ai_score.toFixed(2)}
                {item.ai_category ? ` · ${categoryLabel(item.ai_category)}` : ""}
              </Typography>
              {item.ai_reason && (
                <Typography variant="body2" sx={wrapText}>
                  AI gerekçesi: {item.ai_reason}
                </Typography>
              )}
            </Box>
          )}
        </Stack>
      </CardContent>

      {!removed && (
        <CardActions sx={{ flexWrap: "wrap", gap: 1 }}>
          <Button color="error" variant="contained" disabled={busy} onClick={() => onRemove(item)}>
            Kaldır
          </Button>
          {item.state === "open" && (
            <Button variant="outlined" disabled={busy} onClick={() => onDismiss(item)}>
              Reddet
            </Button>
          )}
        </CardActions>
      )}
    </Card>
  );
}
