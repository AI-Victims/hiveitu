import { Box } from "@mui/material";
import { useEffect, useRef, useState, type MouseEvent } from "react";

/** Panoya yazar; Clipboard API yoksa sessizce metin alanı kopyalamasına düşer. */
export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Aşağıdaki yerel yedek yöntem denenir.
  }
  try {
    if (typeof document === "undefined") return false;
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    textarea.style.pointerEvents = "none";
    document.body.appendChild(textarea);
    textarea.select();
    const copied = document.execCommand("copy");
    document.body.removeChild(textarea);
    return copied;
  } catch {
    return false;
  }
}

/**
 * Tıklanabilir CRN metni. Kart içinde veya radyo satırında kullanıldığında tıklama olayını
 * yukarı taşımaz; kopyalanınca kısa süreli "Kopyalandı" geri bildirimi gösterir.
 */
export function CrnCopy({
  crn,
  stopPropagation = true,
  prefix = true,
}: {
  crn: string;
  stopPropagation?: boolean;
  prefix?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    },
    [],
  );

  const handleClick = async (event: MouseEvent<HTMLButtonElement>) => {
    if (stopPropagation) {
      event.preventDefault();
      event.stopPropagation();
    }
    const ok = await copyToClipboard(crn);
    if (!ok) return;
    setCopied(true);
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => {
      timerRef.current = null;
      setCopied(false);
    }, 1600);
  };

  return (
    <Box
      component="button"
      type="button"
      onClick={(event) => void handleClick(event)}
      aria-label={`${crn} CRN'sini kopyala`}
      sx={{
        all: "unset",
        boxSizing: "border-box",
        cursor: "pointer",
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        minHeight: 28,
        minWidth: 44,
        px: 0.75,
        py: 0.25,
        borderRadius: 1,
        color: copied ? "success.main" : "primary.main",
        fontFamily: "inherit",
        fontSize: 12,
        fontWeight: 600,
        lineHeight: 1.4,
        fontVariantNumeric: "tabular-nums",
        whiteSpace: "nowrap",
        transition: "color 150ms ease, background-color 150ms ease, transform 150ms ease",
        "&:hover": { bgcolor: "action.selected" },
        "&:active": { transform: "scale(0.96)" },
        "&:focus-visible": {
          outline: "2px solid",
          outlineColor: "primary.main",
          outlineOffset: 1,
        },
        "@media (prefers-reduced-motion: reduce)": {
          transition: "none",
          "&:active": { transform: "none" },
        },
      }}
    >
      {copied ? "Kopyalandı" : prefix ? `CRN ${crn}` : crn}
    </Box>
  );
}
