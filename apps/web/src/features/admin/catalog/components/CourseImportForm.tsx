import {
  Alert,
  Button,
  Checkbox,
  FormControlLabel,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useState } from "react";

import { type ImportReport, MAX_CSV_BYTES, TERM_CODE_MAX, TERM_NAME_MAX, useImportCourses } from "../api";
import { EXPECTED_COLUMNS, errorMessage } from "../errors";
import { wrapText } from "./common";

function fileProblem(file: File | null): string | null {
  if (!file) return null;
  if (!file.name.toLowerCase().endsWith(".csv")) return ".csv uzantılı bir dosya seçin.";
  if (file.size === 0) return "Dosya boş.";
  if (file.size > MAX_CSV_BYTES) return "Dosya en fazla 2 MB olabilir.";
  return null;
}

function Report({ report, makeCurrent }: { report: ImportReport; makeCurrent: boolean }) {
  const loaded = [`Yüklenen ders: ${report.courses_loaded}`, `Yüklenen şube: ${report.sections_loaded}`];
  const deactivated = [
    `Pasifleşen ders: ${report.courses_deactivated}`,
    `Pasifleşen şube: ${report.sections_deactivated}`,
  ];
  const lines = (texts: string[]) =>
    texts.map((text) => (
      <Typography component="li" variant="body2" key={text}>
        {text}
      </Typography>
    ));
  return (
    <Stack spacing={1} sx={{ minWidth: 0 }}>
      <Typography variant="h6" component="h3">
        Yükleme raporu
      </Typography>
      <Typography variant="body2" sx={wrapText}>
        Dönem: {report.term_code}
      </Typography>
      {/* Geçerli satır yoksa sunucu kataloğa dokunmaz (courses/service.py). */}
      {report.courses_loaded === 0 && (
        <Alert severity="info">Geçerli satır olmadığı için hiçbir şey yüklenmedi; katalog değişmedi.</Alert>
      )}
      {/* Sunucu make_current'ı yalnızca en az bir ders yüklendiyse uygular (admin/service.py). */}
      {makeCurrent && report.courses_loaded === 0 && (
        <Alert severity="warning">Geçerli satır olmadığı için dönem güncel yapılmadı.</Alert>
      )}
      <Stack component="ul" spacing={0.5} sx={{ m: 0, pl: 2 }}>
        {lines(loaded)}
      </Stack>
      {/* Kısmen geçerli bir dosya, dosyada olmayan ders ve şubeleri pasifleştirir: bunu gözden kaçırmasın. */}
      {report.courses_deactivated > 0 || report.sections_deactivated > 0 ? (
        <Alert severity="warning">
          <Stack component="ul" spacing={0.5} sx={{ m: 0, pl: 2 }}>
            {lines(deactivated)}
          </Stack>
        </Alert>
      ) : (
        <Stack component="ul" spacing={0.5} sx={{ m: 0, pl: 2 }}>
          {lines(deactivated)}
        </Stack>
      )}
      {report.skipped_rows.length === 0 ? (
        <Typography variant="body2">Atlanan satır yok.</Typography>
      ) : (
        <>
          <Typography variant="subtitle2" component="h4">
            Atlanan satırlar ({report.skipped_rows.length})
          </Typography>
          <TableContainer>
            <Table size="small" aria-label="Atlanan satırlar">
              <TableHead>
                <TableRow>
                  <TableCell>Satır</TableCell>
                  <TableCell>Gerekçe</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {report.skipped_rows.map((row) => (
                  <TableRow key={`${row.line}-${row.reason}`}>
                    <TableCell>{row.line}</TableCell>
                    {/* Gerekçe raporun verisidir (hata mesajı değil); sunucudan geldiği gibi gösterilir. */}
                    <TableCell sx={wrapText}>{row.reason}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </>
      )}
    </Stack>
  );
}

export function CourseImportForm() {
  const importCourses = useImportCourses();
  const [file, setFile] = useState<File | null>(null);
  const [termCode, setTermCode] = useState("");
  const [termName, setTermName] = useState("");
  const [makeCurrent, setMakeCurrent] = useState(false);

  const problem = fileProblem(file);
  const code = termCode.trim();
  const name = termName.trim();
  const termOk = code.length > 0 && code.length <= TERM_CODE_MAX && name.length > 0 && name.length <= TERM_NAME_MAX;
  const valid = file !== null && problem === null && termOk;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!valid || importCourses.isPending) return;
    importCourses.mutate({ file, termCode: code, termName: name, makeCurrent });
  }

  return (
    <Stack component="form" spacing={2} onSubmit={submit} noValidate sx={{ minWidth: 0 }}>
      <Typography variant="body2" color="text.secondary" sx={wrapText}>
        UTF-8 CSV, en fazla 2 MB. Sütunlar: {EXPECTED_COLUMNS.join(", ")}. Geçersiz satırlar atlanır ve
        raporda gerekçesiyle listelenir. Bu dönemde dosyada olmayan dersler ve şubeler pasifleşir.
      </Typography>
      <Stack spacing={0.5} sx={{ minWidth: 0 }}>
        <Button component="label" variant="outlined" sx={{ alignSelf: "flex-start", minHeight: 44 }}>
          Dosya seç
          <input
            hidden
            type="file"
            accept=".csv,text/csv"
            aria-label="CSV dosyası"
            // Aynı dosya yeniden seçilince de onChange tetiklensin (düzeltilip aynı adla seçilen dosya).
            onClick={(event) => {
              event.currentTarget.value = "";
            }}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </Button>
        <Typography variant="body2" sx={wrapText}>
          {file ? file.name : "Dosya seçilmedi."}
        </Typography>
        {problem && (
          <Typography variant="body2" color="error" role="alert">
            {problem}
          </Typography>
        )}
      </Stack>
      <TextField
        label="Dönem kodu"
        value={termCode}
        onChange={(event) => setTermCode(event.target.value)}
        helperText="Örnek: 2026-2027-bahar"
        required
        slotProps={{ htmlInput: { maxLength: TERM_CODE_MAX } }}
        fullWidth
      />
      <TextField
        label="Dönem adı"
        value={termName}
        onChange={(event) => setTermName(event.target.value)}
        helperText="Örnek: 2026–2027 Bahar"
        required
        slotProps={{ htmlInput: { maxLength: TERM_NAME_MAX } }}
        fullWidth
      />
      <FormControlLabel
        control={<Checkbox checked={makeCurrent} onChange={(event) => setMakeCurrent(event.target.checked)} />}
        label="Güncel dönem yap"
      />
      <Button
        type="submit"
        variant="contained"
        disabled={!valid || importCourses.isPending}
        sx={{ alignSelf: "flex-start", minHeight: 44 }}
      >
        Yükle
      </Button>
      {importCourses.isPending && <Typography variant="body2">Yükleniyor…</Typography>}
      {importCourses.isError && (
        <Alert severity="error" sx={wrapText}>
          {errorMessage(importCourses.error)}
        </Alert>
      )}
      {importCourses.data && (
        <Report report={importCourses.data} makeCurrent={importCourses.variables?.makeCurrent ?? false} />
      )}
    </Stack>
  );
}
