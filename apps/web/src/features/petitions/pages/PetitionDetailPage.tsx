import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import VisibilityIcon from "@mui/icons-material/Visibility";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Divider,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { isInApp } from "../../../embed/bridge";
import {
  PETITION_TYPE_LABELS,
  type Petition,
  usePetition,
  usePetitionPdfDownload,
  usePetitionPdfView,
  useSignPetition,
  useWithdrawSignature,
} from "../api";
import { QueryErrorAlert } from "../components/QueryErrorAlert";
import { SignatureProgress } from "../components/SignatureProgress";
import { getErrorMessage, getPdfErrorMessage } from "../errors";
import { useIsEmbedMode, usePetitionsBasePath } from "../paths";

const dateFormat = new Intl.DateTimeFormat("tr-TR", { dateStyle: "long" });

function parseId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/**
 * Eşiğe ulaşıldığı imza sayısından değil `community_id`'den anlaşılır: `signature_threshold`
 * güncel değerdir ve sonradan değişebilir. Katalog dilekçelerinde eşik kuralı yoktur.
 */
function thresholdText(petition: Petition): string | null {
  if (petition.type !== "unoffered_course") return null;
  return petition.community_id !== null
    ? "İmza eşiğine ulaşıldı; bu ders için topluluk açıldı."
    : "İmza eşiğine ulaşıldığında bu ders için bir topluluk açılır.";
}

/** Dilekçe detayı: metin, imza sayısı, eşik durumu, imzala / geri çek (FR-14). */
export function PetitionDetailPage() {
  const petitionId = parseId(useParams().petitionId);
  const basePath = usePetitionsBasePath();
  const prefix = useIsEmbedMode() ? "/embed" : "";

  return (
    <Stack spacing={2} sx={{ width: "100%" }}>
      <Box>
        <Button
          component={RouterLink}
          to={basePath}
          startIcon={<ArrowBackIcon />}
          sx={{ minHeight: 44 }}
        >
          Dilekçeler
        </Button>
      </Box>
      {petitionId === null ? (
        <Alert severity="error">Dilekçe bulunamadı.</Alert>
      ) : (
        <PetitionDetail petitionId={petitionId} prefix={prefix} />
      )}
    </Stack>
  );
}

function PetitionDetail({ petitionId, prefix }: { petitionId: number; prefix: string }) {
  const petition = usePetition(petitionId);
  const sign = useSignPetition();
  const withdraw = useWithdrawSignature();

  if (petition.isPending) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
        <CircularProgress aria-label="Dilekçe yükleniyor" />
      </Box>
    );
  }
  if (petition.isError) {
    return (
      <QueryErrorAlert
        error={petition.error}
        title="Dilekçe yüklenemedi."
        onRetry={() => void petition.refetch()}
      />
    );
  }

  const data = petition.data;
  const signed = data.my_signature;
  const busy = sign.isPending || withdraw.isPending;
  const actionError = sign.error ?? withdraw.error;
  const threshold = thresholdText(data);

  return (
    <Stack spacing={2} component="article" aria-labelledby="petition-title">
      <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", rowGap: 1 }}>
        <Chip size="small" label={PETITION_TYPE_LABELS[data.type]} />
        <Chip size="small" variant="outlined" label={data.course_code} />
      </Stack>

      <Typography
        id="petition-title"
        variant="h5"
        component="h1"
        sx={{ overflowWrap: "anywhere" }}
      >
        {data.title}
      </Typography>

      <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
        {data.course_id !== null ? (
          <Link component={RouterLink} to={`${prefix}/courses/${data.course_id}`}>
            {data.course_name}
          </Link>
        ) : (
          data.course_name
        )}{" "}
        · {data.creator.full_name} · {dateFormat.format(new Date(data.created_at))}
      </Typography>

      <Typography sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{data.body}</Typography>

      <Divider />

      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          flexWrap: "wrap",
        }}
      >
        <SignatureProgress petition={data} />
        <Button
          variant={signed ? "outlined" : "contained"}
          disabled={busy}
          aria-pressed={signed}
          onClick={() => (signed ? withdraw.mutate(data.id) : sign.mutate(data.id))}
          sx={{ minHeight: 44 }}
        >
          {signed ? "İmzayı geri çek" : "İmzala"}
        </Button>
      </Box>

      <PetitionPdfActions petition={data} />

      {threshold && (
        <Alert
          severity={data.community_id !== null ? "success" : "info"}
          action={
            data.community_id !== null ? (
              <Button
                component={RouterLink}
                to={`${prefix}/communities/${data.community_id}`}
                color="inherit"
                size="small"
                sx={{ minHeight: 44 }}
              >
                Topluluğa git
              </Button>
            ) : undefined
          }
        >
          {threshold}
        </Alert>
      )}

      {actionError && (
        <Alert severity="error" onClose={() => (sign.error ? sign.reset() : withdraw.reset())}>
          {getErrorMessage(actionError)}
        </Alert>
      )}
    </Stack>
  );
}

/** İmzalayanın kendi PDF nüshası (FR-16, #499): çıktıda yalnızca ıslak imza eksik kalır. */
function PetitionPdfActions({ petition }: { petition: Petition }) {
  const view = usePetitionPdfView();
  const download = usePetitionPdfDownload();

  if (!petition.my_signature) {
    return (
      <Typography variant="body2" color="text.secondary">
        İmzaladıktan sonra dilekçeyi adınız ve imza tarihinizle PDF olarak alabilirsiniz.
      </Typography>
    );
  }

  const busy = view.isPending || download.isPending;
  const error = view.error ?? download.error;
  const run = (action: typeof view) => {
    view.reset();
    download.reset();
    action.mutate(petition.id);
  };
  const button = (action: typeof view, verb: string, icon: ReactNode) => (
    <Button
      variant="outlined"
      startIcon={action.isPending ? <CircularProgress size={18} aria-hidden /> : icon}
      disabled={busy}
      aria-label={`"${petition.title}" dilekçesini PDF olarak ${verb}`}
      onClick={() => run(action)}
      sx={{ minHeight: 44, maxWidth: "100%", whiteSpace: "normal" }}
    >
      {action.isPending ? "PDF hazırlanıyor…" : `PDF ${verb}`}
    </Button>
  );

  return (
    <>
      <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
        {/* WebView yeni sekme açamaz; uygulama indirdiği PDF'i paylaşım penceresinde gösterir. */}
        {!isInApp() && button(view, "görüntüle", <VisibilityIcon />)}
        {button(download, "indir", <PictureAsPdfIcon />)}
      </Box>
      {error && (
        <Alert severity="error" onClose={() => (view.error ? view.reset() : download.reset())}>
          {getPdfErrorMessage(error)}
        </Alert>
      )}
    </>
  );
}
