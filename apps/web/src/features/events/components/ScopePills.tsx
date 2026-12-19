import { Chip, Stack } from "@mui/material";

/** Takvim ve haritada hangi etkinliklerin gösterileceği (#367). */
export type EventScope = "week" | "today" | "now";

const SCOPES: { value: EventScope; label: string; ariaLabel?: string }[] = [
  { value: "week", label: "Hafta" },
  { value: "today", label: "Bugün" },
  // Görünen yazı kısa; ekran okuyucu tam adı okur.
  { value: "now", label: "Şu an", ariaLabel: "Şu an gerçekleşenler" },
];

/**
 * Anahtar (switch) yerine küçük hap seçiciler: seçili olan dolu ve kalın, diğerleri sade.
 * Tek seçimli olduğu için radyo grubu olarak okunur.
 */
export function ScopePills({
  value,
  onChange,
}: {
  value: EventScope;
  onChange: (scope: EventScope) => void;
}) {
  return (
    <Stack direction="row" gap={0.75} role="radiogroup" aria-label="Etkinlik zamanı">
      {SCOPES.map((scope) => {
        const selected = scope.value === value;
        return (
          <Chip
            key={scope.value}
            role="radio"
            aria-checked={selected}
            aria-label={scope.ariaLabel}
            label={scope.label}
            clickable
            onClick={() => onChange(scope.value)}
            sx={{
              height: 32,
              px: 0.5,
              borderRadius: 9999,
              fontWeight: selected ? 700 : 500,
              color: selected ? "text.primary" : "text.secondary",
              bgcolor: selected ? "action.selected" : "transparent",
              border: 1,
              borderColor: selected ? "transparent" : "divider",
              "&:hover": { bgcolor: selected ? "action.selected" : "action.hover" },
            }}
          />
        );
      })}
    </Stack>
  );
}
