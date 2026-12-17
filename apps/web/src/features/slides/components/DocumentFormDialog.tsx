import UploadFileIcon from "@mui/icons-material/UploadFile";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  FormHelperText,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useId, useRef, useState } from "react";

import { type SlideDocument, useAddDocument, useReplaceDocument } from "../api";
import { DOCUMENT_MESSAGES, errorMessage } from "../errors";
import { wrapText } from "./common";

const TITLE_MAX = 200;
const MAX_BYTES = 20 * 1024 * 1024; // Sunucudaki sınırla aynı (FR-22).

type Errors = Partial<Record<"title" | "file" | "consent", string>>;

function validate(title: string, file: File | null, consent: boolean): Errors {
  const errors: Errors = {};
  if (title === "") errors.title = "Başlık boş olamaz.";
  else if (title.length > TITLE_MAX) errors.title = `Başlık en fazla ${TITLE_MAX} karakter olabilir.`;
  if (!file) errors.file = "Bir PDF dosyası seçin.";
  else if (!file.name.toLowerCase().endsWith(".pdf")) errors.file = "Yalnızca PDF dosyası yüklenebilir.";
  else if (file.size > MAX_BYTES) errors.file = "Dosya 20 MB'tan büyük olamaz.";
  if (!consent) errors.consent = "Devam etmek için paylaşım onayını işaretleyin.";
  return errors;
}

const megabytes = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} MB`;

type Props = { courseId: number; document?: SlideDocument; onClose: () => void; onDone: (message: string) => void };

/**
 * Doküman ekleme (`document` yok) ve değiştirme penceresi. Her açılışta yeniden kurulur, önceki
 * girişler taşınmaz. Hata olunca form korunur; işlem sürerken pencere kapanmaz.
 */
export function DocumentFormDialog({ courseId, document, onClose, onDone }: Props) {
  const replacing = document !== undefined;
  const add = useAddDocument(courseId);
  const replace = useReplaceDocument(courseId, document?.id ?? 0);
  const mutation = replacing ? replace : add;
  const [title, setTitle] = useState(document?.title ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const sending = useRef(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const fileHelpId = useId();
  const busy = mutation.isPending;
  // Bir alan değişince yalnızca onun hatası silinir; öbürleri sonraki gönderime kadar kalır.
  const clearError = (field: keyof Errors) => setErrors((current) => ({ ...current, [field]: undefined }));

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (sending.current) return;
    const trimmed = title.trim();
    const found = validate(trimmed, file, consent);
    setErrors(found);
    if (Object.keys(found).length > 0 || !file) return;
    sending.current = true;
    mutation.mutate(
      { title: trimmed, file },
      {
        onSuccess: () => onDone(replacing ? "Doküman değiştirildi." : "Doküman eklendi."),
        onSettled: () => {
          sending.current = false;
        },
      },
    );
  };

  const networkMessage = replacing
    ? "Bağlantı koptu; doküman değiştirilmiş olabilir. Yeniden göndermek yeni bir sürüm açar; önce listeyi kontrol edin."
    : "Bağlantı koptu; doküman eklenmiş olabilir. Yeniden göndermeden önce listeyi kontrol edin.";

  return (
    <Dialog open fullWidth onClose={() => !busy && onClose()} disableEscapeKeyDown={busy}>
      <Box component="form" onSubmit={submit} noValidate>
        <DialogTitle>{replacing ? "Dokümanı değiştir" : "Doküman ekle"}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {replacing && (
              <Alert severity="warning" sx={wrapText}>
                Yeni dosya dokümanın yeni sürümü olur. Önceki sürüme sorulan sorular ve cevapları artık kullanılmaz.
              </Alert>
            )}
            <TextField
              label="Başlık"
              required
              value={title}
              onChange={(event) => {
                setTitle(event.target.value);
                clearError("title");
              }}
              error={Boolean(errors.title)}
              helperText={errors.title ?? `${title.trim().length}/${TITLE_MAX}`}
              slotProps={{ htmlInput: { maxLength: TITLE_MAX } }}
              disabled={busy}
              fullWidth
            />
            <Box>
              <input
                ref={fileInput}
                type="file"
                accept="application/pdf,.pdf"
                aria-label="PDF dosyası"
                hidden
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null);
                  clearError("file");
                  // Aynı dosya düzeltilip yeniden seçilince de onChange çalışsın.
                  event.target.value = "";
                }}
              />
              <Button
                variant="outlined"
                startIcon={<UploadFileIcon />}
                onClick={() => fileInput.current?.click()}
                disabled={busy}
                aria-describedby={fileHelpId}
              >
                PDF seç
              </Button>
              <FormHelperText id={fileHelpId} error={Boolean(errors.file)} sx={wrapText}>
                {errors.file ?? (file ? `${file.name} · ${megabytes(file.size)}` : "Yalnızca PDF, en fazla 20 MB.")}
              </FormHelperText>
            </Box>
            <Box>
              <FormControlLabel
                control={<Checkbox checked={consent} onChange={(event) => {
                      setConsent(event.target.checked);
                      clearError("consent");
                    }} />}
                label="Bu dosyayı dersin topluluğuyla paylaşma hakkım olduğunu onaylıyorum."
                disabled={busy}
              />
              {errors.consent && <FormHelperText error>{errors.consent}</FormHelperText>}
            </Box>
            {mutation.isError && (
              <Alert severity="error" sx={wrapText}>
                {errorMessage(mutation.error, { ...DOCUMENT_MESSAGES, NETWORK_ERROR: networkMessage })}
              </Alert>
            )}
            {busy && (
              <Stack direction="row" spacing={1} sx={{ alignItems: "center" }} role="status">
                <CircularProgress size="1.25rem" aria-hidden />
                <Typography variant="body2">Doküman yükleniyor ve işleniyor; bu biraz sürebilir…</Typography>
              </Stack>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={busy}>
            İptal
          </Button>
          <Button type="submit" variant="contained" disabled={busy}>
            {replacing ? "Değiştir" : "Ekle"}
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}
