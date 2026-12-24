import DownloadIcon from "@mui/icons-material/Download";
import { Alert, Box, Button, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";

import { useLinkedPdf } from "../api";
import { getPdfErrorMessage } from "../errors";

const MAX_PAGE_WIDTH = 900;

/**
 * Dilekçenin PDF'ini sekmede gösterir (FR-16, #499). Android Chrome PDF'i göstermeyip indirdiği
 * için var; mobil uygulama da telefonun tarayıcısında bu sayfayı açar. Giriş istemez: yetki,
 * adresteki kısa ömürlü anahtardadır.
 */
export function PetitionPdfPage() {
  const token = useLocation().hash.slice(1);
  const pdf = useLinkedPdf(token);

  return (
    <Stack spacing={2} sx={{ width: "100%", maxWidth: MAX_PAGE_WIDTH, mx: "auto" }}>
      <Stack
        direction="row"
        spacing={1}
        sx={{ alignItems: "center", justifyContent: "space-between" }}
      >
        <Typography variant="h6" component="h1">
          Dilekçe
        </Typography>
        {pdf.data && <DownloadButton content={pdf.data} />}
      </Stack>
      {token === "" ? (
        <Alert severity="error">PDF bağlantısı eksik. Dilekçe sayfasından yeniden açın.</Alert>
      ) : pdf.isError ? (
        <Alert severity="error">{getPdfErrorMessage(pdf.error)}</Alert>
      ) : pdf.data ? (
        <PdfPages content={pdf.data} />
      ) : (
        <Loading />
      )}
    </Stack>
  );
}

function Loading() {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
      <CircularProgress aria-label="PDF yükleniyor" />
    </Box>
  );
}

function DownloadButton({ content }: { content: Blob }) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    const created = URL.createObjectURL(content);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [content]);

  return (
    <Button
      component="a"
      href={url}
      download="dilekce.pdf"
      variant="contained"
      startIcon={<DownloadIcon />}
      sx={{ minHeight: 44 }}
    >
      İndir
    </Button>
  );
}

function PdfPages({ content }: { content: Blob }) {
  const container = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let cancelled = false;
    const draw = async () => {
      const { renderPdf } = await import("../pdfRender");
      const pages = await renderPdf(content, container.current?.clientWidth || MAX_PAGE_WIDTH);
      if (cancelled) return;
      container.current?.replaceChildren(...pages);
      setStatus("ready");
    };
    draw().catch(() => {
      if (!cancelled) setStatus("error");
    });
    return () => {
      cancelled = true;
    };
  }, [content]);

  return (
    <>
      {status === "loading" && <Loading />}
      {status === "error" && (
        <Alert severity="warning">PDF burada gösterilemedi. İndirip açabilirsiniz.</Alert>
      )}
      <Paper
        ref={container}
        variant="outlined"
        sx={{ overflow: "hidden", visibility: status === "ready" ? "visible" : "hidden" }}
      />
    </>
  );
}
