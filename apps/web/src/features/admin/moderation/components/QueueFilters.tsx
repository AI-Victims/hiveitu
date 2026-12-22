import Close from "@mui/icons-material/Close";
import ExpandLess from "@mui/icons-material/ExpandLess";
import ExpandMore from "@mui/icons-material/ExpandMore";
import {
  Box,
  Button,
  Checkbox,
  Collapse,
  FormControlLabel,
  FormHelperText,
  Stack,
  TextField,
} from "@mui/material";
import { useId, useState } from "react";

import type { ItemState } from "../api";
import {
  MIN_AI_SCORE_OPTIONS,
  MIN_REPORTS_OPTIONS,
  NO_FILTERS,
  type QueueFilters as Filters,
  SORT_OPTIONS,
  SOURCE_OPTIONS,
  TYPE_OPTIONS,
  activeFilterCount,
  appliedFilters,
  disabledFilters,
} from "../filters";

/** Telefonda dokunma hedefi (apps/web/AGENTS.md). */
const touch = { minHeight: 44 } as const;
const touchSelect = { "& select": { ...touch, boxSizing: "border-box" } } as const;

function Choice<T extends string | number>({
  label,
  value,
  options,
  onChange,
  locked,
  disabledReason,
}: {
  label: string;
  value: T | null;
  options: { value: T; label: string }[];
  onChange: (value: T | null) => void;
  locked: boolean;
  disabledReason?: string;
}) {
  const id = useId();
  return (
    <TextField
      id={id}
      select
      fullWidth
      size="small"
      label={label}
      disabled={locked || Boolean(disabledReason)}
      helperText={disabledReason}
      value={value ?? ""}
      onChange={(event) =>
        onChange(options.find((option) => String(option.value) === event.target.value)?.value ?? null)
      }
      slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
      sx={touchSelect}
    >
      <option value="">Tümü</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </TextField>
  );
}

type Props = { filters: Filters; state: ItemState | null; locked: boolean; onChange: (filters: Filters) => void };

export function QueueFilters({ filters, state, locked, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const sortId = useId();
  const helpId = useId();
  const count = activeFilterCount(appliedFilters(filters, state));
  const disabled = disabledFilters(state);
  const set = (change: Partial<Filters>) => onChange({ ...filters, ...change });

  return (
    <Stack spacing={1.5}>
      <Stack direction="row" useFlexGap sx={{ flexWrap: "wrap", alignItems: "center", gap: 1 }}>
        <TextField
          id={sortId}
          select
          size="small"
          label="Sırala"
          disabled={locked}
          value={filters.sort}
          onChange={(event) =>
            set({ sort: SORT_OPTIONS.find((option) => option.value === event.target.value)?.value ?? NO_FILTERS.sort })
          }
          slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
          sx={touchSelect}
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </TextField>
        <Button
          onClick={() => setOpen(!open)}
          disabled={locked}
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          endIcon={open ? <ExpandLess /> : <ExpandMore />}
          sx={touch}
        >
          {count > 0 ? `Filtreler (${count})` : "Filtreler"}
        </Button>
        {/* Bölüm kapalıyken de görünür: hatırlanan bir filtre unutulmasın. */}
        {count > 0 && (
          <Button
            color="inherit"
            disabled={locked}
            onClick={() => onChange({ ...NO_FILTERS, sort: filters.sort })}
            sx={touch}
          >
            Filtreleri temizle
          </Button>
        )}
        {filters.communityId !== null && (
          <Button
            variant="outlined"
            endIcon={<Close />}
            aria-label={`Topluluk no: ${filters.communityId} filtresini kaldır`}
            disabled={locked}
            onClick={() => set({ communityId: null })}
            sx={touch}
          >
            Topluluk no: {filters.communityId}
          </Button>
        )}
      </Stack>
      <Collapse in={open} unmountOnExit id={panelId}>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "minmax(0, 1fr)", sm: "repeat(2, minmax(0, 1fr))" },
            gap: 3,
            pt: 1.5,
          }}
        >
          <Choice locked={locked} label="Tür" value={filters.itemType} options={TYPE_OPTIONS} onChange={(itemType) => set({ itemType })} />
          <Choice locked={locked} label="Kaynak" value={filters.source} options={SOURCE_OPTIONS} onChange={(source) => set({ source })} />
          <Choice
            locked={locked}
            label="En az yeni bildirim"
            value={filters.minReports}
            options={MIN_REPORTS_OPTIONS}
            onChange={(minReports) => set({ minReports })}
            disabledReason={disabled.minReports}
          />
          <Choice
            locked={locked}
            label="En az AI puanı"
            value={filters.minAiScore}
            options={MIN_AI_SCORE_OPTIONS}
            onChange={(minAiScore) => set({ minAiScore })}
          />
          <Box>
            <FormControlLabel
              label="Yeniden bildirilenler"
              sx={touch}
              disabled={locked || Boolean(disabled.reopened)}
              control={
                <Checkbox
                  checked={filters.reopened}
                  onChange={(_, reopened) => set({ reopened })}
                  slotProps={{ input: { "aria-describedby": helpId } }}
                />
              }
            />
            <FormHelperText id={helpId} sx={{ mt: 0 }}>
              {disabled.reopened ?? "Reddedildikten sonra yeniden bildirilen açık öğeler."}
            </FormHelperText>
          </Box>
        </Box>
      </Collapse>
    </Stack>
  );
}
