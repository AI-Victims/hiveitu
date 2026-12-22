import PushPinIcon from "@mui/icons-material/PushPin";
import { Button, Chip } from "@mui/material";

/** Herkese görünür. `span`: başlık metninin içinde de durabilsin. */
export function PinnedChip() {
  return (
    <Chip component="span" size="small" color="primary" variant="outlined" icon={<PushPinIcon />} label="Sabitlendi" />
  );
}

/** Yalnızca `can_moderate` olana gösterilir (#424). Onay istemez: geri alınabilir. */
export function PinButton({
  title,
  isPinned,
  disabled,
  onClick,
}: {
  title: string;
  isPinned: boolean;
  disabled: boolean;
  onClick: () => void;
}) {
  const action = isPinned ? "Sabitlemeyi kaldır" : "Sabitle";
  return (
    <Button
      size="small"
      aria-label={`${action}: ${title}`}
      disabled={disabled}
      onClick={onClick}
      sx={{ alignSelf: "flex-start", flexShrink: 0, minHeight: 44 }}
    >
      {action}
    </Button>
  );
}
