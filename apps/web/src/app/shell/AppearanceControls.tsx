import {
  Box,
  Divider,
  FormControl,
  FormControlLabel,
  FormLabel,
  Radio,
  RadioGroup,
  Switch,
  useTheme,
} from "@mui/material";
import {
  appearancePaletteNames,
  colorPalettes,
  type ThemePaletteName,
} from "@hiveitu/tokens";

import { useThemePreference } from "../themePreference";

/**
 * Paylaşılan görünüm kontrolleri: Koyu/Açık mod anahtarı ve dört renk paleti.
 * Görünüm diyaloğu ve hızlı geçiş paneli aynı tercih state'ine bağlanır (#363).
 */
export function AppearanceControls({ idPrefix = "appearance" }: { idPrefix?: string }) {
  const { preference, setPreference } = useThemePreference();
  const theme = useTheme();
  const paletteLabelId = `${idPrefix}-palette`;

  return (
    <Box>
      <FormControlLabel
        label="Koyu mod"
        labelPlacement="start"
        control={
          <Switch
            checked={theme.palette.mode === "dark"}
            onChange={(event) =>
              setPreference({
                ...preference,
                mode: event.target.checked ? "dark" : "light",
              })
            }
            slotProps={{ input: { "aria-label": "Koyu mod" } }}
          />
        }
        sx={{
          ml: 0,
          mr: 0,
          width: "100%",
          minHeight: 44,
          justifyContent: "space-between",
        }}
      />
      <Divider sx={{ my: 1.5 }} />
      <FormControl fullWidth>
        <FormLabel id={paletteLabelId}>Renk teması</FormLabel>
        <RadioGroup
          aria-labelledby={paletteLabelId}
          value={preference.palette}
          onChange={(event) =>
            setPreference({
              ...preference,
              palette: event.target.value as ThemePaletteName,
            })
          }
          sx={{
            display: "grid",
            gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
            gap: 1.25,
            mt: 0.75,
          }}
        >
          {appearancePaletteNames.map((id) => {
            const palette = colorPalettes[id];
            const scheme = palette[theme.palette.mode === "dark" ? "dark" : "light"];
            const previewColors = [
              scheme.background,
              scheme.surfaceElevated,
              scheme.textSecondary,
              scheme.primary,
            ];
            const selected = preference.palette === id;
            return (
              <FormControlLabel
                key={id}
                value={id}
                control={
                  <Radio
                    size="small"
                    sx={{
                      position: "absolute",
                      opacity: 0,
                      width: 0,
                      height: 0,
                      p: 0,
                      m: 0,
                    }}
                    slotProps={{ input: { "aria-label": palette.label } }}
                  />
                }
                label={
                  <Box
                    aria-hidden
                    sx={{
                      width: "100%",
                      height: 68,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      borderRadius: 2,
                      overflow: "hidden",
                      border: 2,
                      borderColor: selected ? "primary.main" : "divider",
                      bgcolor: selected ? "action.selected" : "action.hover",
                    }}
                  >
                    {previewColors.map((color, index) => (
                      <Box
                        key={`${color}-${index}`}
                        sx={{
                          width: 42,
                          height: 42,
                          borderRadius: "50%",
                          flexShrink: 0,
                          ml: index > 0 ? "-13px" : 0,
                          bgcolor: color,
                        }}
                      />
                    ))}
                  </Box>
                }
                sx={{
                  m: 0,
                  p: 0,
                  width: "100%",
                  minWidth: 0,
                  position: "relative",
                  "& .MuiFormControlLabel-label": { flex: 1, minWidth: 0 },
                  "&:focus-within .MuiFormControlLabel-label > .MuiBox-root": {
                    outline: "2px solid",
                    outlineColor: "primary.main",
                    outlineOffset: 2,
                  },
                }}
              />
            );
          })}
        </RadioGroup>
      </FormControl>
    </Box>
  );
}
