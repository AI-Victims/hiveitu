import InfoOutlined from "@mui/icons-material/InfoOutlined";
import {
  Alert,
  AlertTitle,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Paper,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";

import { type Answer, useAskQuestion, useCourseDocuments, useDocumentQuestions } from "../api";
import { JoinPrompt } from "../components/JoinPrompt";
import { SharedQuestionsSection } from "../components/SharedQuestionsSection";
import { Markdown } from "../components/Markdown";
import { BackLink, Loading, RetryAlert, parseId, useSlidesBase, wrapText } from "../components/common";
import { errorMessage, isNotMember, retryPages } from "../errors";

const QUESTION_MAX = 1000;

// #358: soru komutları. Sunucu da aynı adları tanır (büyük/küçük harf ve ı/i farkı önemsiz).
const SIMPLE = "[basit]" as const;
const AI = "[ai]" as const;
type FormatCommand = typeof SIMPLE | typeof AI;
const COMMAND_PATTERNS: Record<FormatCommand, RegExp> = {
  [SIMPLE]: /\[\s*bas[iıİI]t\s*\]/i,
  [AI]: /\[\s*a[iıİI]\s*\]/i,
};
const FRESH = /\[\s*yen[iıİI]\s*\]/i;
// Sunucudaki gibi: ad "slayt"tan sonra harf gelmemeli (`[slayt3]`, `[slayt abc]` evet; `[slaytlar]` hayır).
const SLIDE = /\[\s*slayt(?!\p{L})[^\]]*\]/giu;
const NEW_ANSWER_INFO =
  "Kayıtlı cevaplar bu dokümanı kullanan herkesle paylaşılır. Yeni cevap yalnızca size gösterilir, " +
  "kaydedilmez ve ek yapay zekâ kullanımı demektir. Kayıtlı cevap yanlış ya da yetersizse kullanın. " +
  "Yanlış bir cevabı aşağıdaki paylaşılan sorular bölümünde 'Yanlış cevabı bildir' düğmesiyle bildirebilirsiniz.";

/** Komut soruda yoksa sona ekler; kutu boşsa komut ve bir boşluk yazar. */
function withCommand(text: string, command: FormatCommand): string {
  if (COMMAND_PATTERNS[command].test(text)) return text;
  return text.trim() === "" ? `${command} ` : `${text.trimEnd()} ${command}`;
}

/** `[slayt N] ` başa yazılır; sorudaki önceki `[slayt …]` komutları silinir. */
function withSlide(text: string, slide: number): string {
  const rest = text.replace(SLIDE, "").replace(/ {2,}/g, " ").trimStart();
  return `[slayt ${slide}] ${rest}`;
}

/** Aynı soru önbelleğe bakmadan yeniden cevaplansın: `[yeni]` bir kez başa eklenir. */
function withFresh(question: string): string {
  return FRESH.test(question) ? question : `[yeni] ${question}`;
}

/** Komut eklenmiş soru sunucunun sınırına sığıyor mu? Sunucu baştaki/sondaki boşluğu saymaz. */
function fits(text: string): boolean {
  return text.trim().length <= QUESTION_MAX;
}

export function AskPage() {
  const params = useParams();
  const courseId = parseId(params.courseId);
  const documentId = parseId(params.documentId);
  const base = useSlidesBase();
  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <BackLink to={courseId ? `${base}/courses/${courseId}` : base} label="Dokümanlar" />
      {courseId === null || documentId === null ? (
        <Alert severity="warning">Doküman bulunamadı.</Alert>
      ) : (
        // Doküman değişince ekran baştan kurulur: önceki soru-cevaplar ve geç gelen cevap taşınmaz.
        <AskScreen key={`${courseId}/${documentId}`} courseId={courseId} documentId={documentId} />
      )}
    </Stack>
  );
}

type Exchange = { id: number; question: string; answer: Answer };

function AskScreen({ courseId, documentId }: { courseId: number; documentId: number }) {
  const documents = useCourseDocuments(courseId);
  const ask = useAskQuestion(documentId);
  const questions = useDocumentQuestions(documentId);
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const sending = useRef(false);
  const questionBox = useRef<HTMLTextAreaElement>(null);
  // Cevap gelince odak soru kutusuna döner; kutu istek sürerken devre dışıydı.
  const [refocus, setRefocus] = useState(false);
  useEffect(() => {
    if (refocus && !ask.isPending) {
      questionBox.current?.focus();
      setRefocus(false);
    }
  }, [refocus, ask.isPending]);

  // Tek dokümanı getiren uç yok: başlık, liste sayfaları gezilerek bulunur. Hata gezmeyi durdurur.
  const document = documents.data?.pages.flatMap((page) => page.items).find((d) => d.id === documentId);
  const { hasNextPage, isFetching, isError, fetchNextPage } = documents;
  useEffect(() => {
    if (!document && hasNextPage && !isFetching && !isError) void fetchNextPage();
  }, [document, hasNextPage, isFetching, isError, fetchNextPage]);

  if (isNotMember(documents.error) || isNotMember(ask.error) || isNotMember(questions.error)) {
    return (
      <JoinPrompt
        courseId={courseId}
        onJoined={() => {
          sending.current = false;
          ask.reset();
        }}
      />
    );
  }
  if (!document) {
    if (documents.isError) {
      return <RetryAlert error={documents.error} onRetry={() => void retryPages(documents)} />;
    }
    // Önbellekteki liste yenilenirken doküman henüz görünmeyebilir: "bulunamadı" ancak istek bitince.
    if (documents.isPending || isFetching || hasNextPage) return <Loading />;
    return <Alert severity="warning">Doküman bulunamadı.</Alert>;
  }

  const trimmed = question.trim();
  // `fromBox`: kutudaki soru gönderildi; başarılıysa kutu boşalır. "Yeni cevap üret" kutuya dokunmaz.
  const send = (text: string, fromBox: boolean) => {
    // `ask.isPending` ancak yeniden çizimden sonra değişir; aynı anda gelen ikinci submit'i ref durdurur.
    if (sending.current || text === "") return;
    sending.current = true;
    ask.mutate(text, {
      onSuccess: (answer) => {
        setExchanges((list) => [...list, { id: list.length, question: text, answer }]);
        if (fromBox) setQuestion("");
        setRefocus(true);
      },
      onSettled: () => {
        sending.current = false;
      },
    });
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send(trimmed, true);
  };

  return (
    <>
      <Box>
        <Typography variant="h5" component="h1" sx={wrapText}>
          {document.title}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {document.page_count} sayfa · Cevaplar yalnızca bu dokümandan gelir.
        </Typography>
      </Box>

      <Stack spacing={2} role="log" aria-live="polite" aria-label="Soru ve cevaplar">
        {exchanges.map(({ id, question: asked, answer }) => (
          <Paper key={id} variant="outlined" sx={{ p: 2, ...wrapText }}>
            <Typography variant="subtitle2" component="p" color="text.secondary" sx={wrapText}>
              {asked}
            </Typography>
            {answer.is_not_covered ? (
              <Alert severity="info" sx={{ mt: 1, ...wrapText }}>
                <AlertTitle>Dokümanda yok</AlertTitle>
                {answer.answer_text}
              </Alert>
            ) : (
              <>
                <Box sx={{ mt: 1 }}>
                  <Markdown text={answer.answer_text} />
                </Box>
                {answer.page_refs.length > 0 && (
                  <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", mt: 1 }} role="group" aria-label="Kaynak slaytlar">
                    {answer.page_refs.map((page) => (
                      <Chip key={page} size="small" color="primary" variant="outlined" label={`Slayt ${page}`} />
                    ))}
                  </Stack>
                )}
              </>
            )}
            <NewAnswer
              disabled={ask.isPending || !fits(withFresh(asked))}
              onClick={() => send(withFresh(asked), false)}
            />
          </Paper>
        ))}
      </Stack>

      <Stack component="form" spacing={1.5} onSubmit={submit} noValidate>
        <TextField
          label="Sorunuz"
          placeholder="Örnek: Garantör nedir? · [slayt 3] [basit]"
          multiline
          minRows={3}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          slotProps={{ htmlInput: { maxLength: QUESTION_MAX } }}
          helperText={`${question.length}/${QUESTION_MAX}`}
          disabled={ask.isPending}
          inputRef={questionBox}
          fullWidth
        />
        <CommandBar
          question={question}
          pageCount={document.page_count}
          disabled={ask.isPending}
          onCommand={(command) => {
            setQuestion((text) => withCommand(text, command));
            questionBox.current?.focus();
          }}
          onSlide={(slide) => {
            setQuestion((text) => withSlide(text, slide));
            setRefocus(true);
          }}
        />
        {ask.isError && (
          <Alert severity="error" sx={wrapText}>
            {errorMessage(ask.error)}
          </Alert>
        )}
        {ask.isPending && (
          <Stack direction="row" spacing={1} sx={{ alignItems: "center" }} role="status">
            <CircularProgress size="1.25rem" aria-hidden />
            <Typography variant="body2">Cevap hazırlanıyor, bu birkaç saniye sürebilir…</Typography>
          </Stack>
        )}
        <Button type="submit" variant="contained" disabled={ask.isPending || trimmed === ""} sx={{ alignSelf: "flex-end" }}>
          Sor
        </Button>
      </Stack>

      <SharedQuestionsSection documentId={documentId} />
    </>
  );
}

/**
 * Soru kutusunun altındaki komut düğmeleri ve ipucu (#358). `[yeni]` burada yok. Eklenince soru
 * `QUESTION_MAX`'ı aşacak komut devre dışıdır.
 */
function CommandBar({
  question,
  pageCount,
  disabled,
  onCommand,
  onSlide,
}: {
  question: string;
  pageCount: number;
  disabled: boolean;
  onCommand: (command: FormatCommand) => void;
  onSlide: (slide: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState("");
  const slide = /^[0-9]+$/.test(value) ? Number(value) : null;
  const tooLarge = slide !== null && slide > pageCount;
  const tooLong = slide !== null && slide >= 1 && !tooLarge && !fits(withSlide(question, slide));
  const valid = slide !== null && slide >= 1 && !tooLarge && !tooLong;
  const close = () => {
    setOpen(false);
    setValue("");
  };
  const confirm = () => {
    if (!valid) return;
    onSlide(slide);
    close();
  };

  return (
    <Box>
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap" }} role="group" aria-label="Soru komutları">
        <Button
          variant="outlined"
          size="small"
          sx={{ minHeight: 44 }}
          disabled={disabled || !fits(withSlide(question, 1))}
          onClick={() => setOpen(true)}
        >
          [slayt N]
        </Button>
        <Button
          variant="outlined"
          size="small"
          sx={{ minHeight: 44 }}
          disabled={disabled || !fits(withCommand(question, SIMPLE))}
          onClick={() => onCommand(SIMPLE)}
        >
          {SIMPLE}
        </Button>
        <Button
          variant="outlined"
          size="small"
          sx={{ minHeight: 44 }}
          disabled={disabled || !fits(withCommand(question, AI))}
          onClick={() => onCommand(AI)}
        >
          {AI}
        </Button>
      </Stack>
      <Typography variant="caption" component="p" color="text.secondary" sx={{ mt: 1, ...wrapText }}>
        <span>
          [slayt N] tek slaytı kullanır, [basit] sade dille anlatır, [ai] slaytta olmayan etiketli bir açıklama
          ekler.
        </span>{" "}
        <span>Belli bir slaytı açıklatmak için 'slaytı açıkla' yazmak yerine [slayt N] düğmesini kullanın.</span>
      </Typography>
      <Dialog open={open} onClose={close} fullWidth maxWidth="xs">
        <Box
          component="form"
          noValidate
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            confirm();
          }}
        >
          <DialogTitle>Slayt seçin</DialogTitle>
          <DialogContent>
            <TextField
              label="Slayt numarası"
              value={value}
              onChange={(event) => setValue(event.target.value.trim())}
              error={tooLarge || tooLong}
              helperText={
                tooLarge
                  ? `Bu dokümanda ${pageCount} slayt var.`
                  : tooLong
                    ? "Soru çok uzun, komut eklenemez."
                    : `1–${pageCount}`
              }
              slotProps={{ htmlInput: { inputMode: "numeric", pattern: "[0-9]*" } }}
              autoFocus
              fullWidth
              margin="dense"
            />
          </DialogContent>
          <DialogActions>
            <Button onClick={close}>Vazgeç</Button>
            <Button type="submit" variant="contained" disabled={!valid}>
              Tamam
            </Button>
          </DialogActions>
        </Box>
      </Dialog>
    </Box>
  );
}

/** Cevabın altında "Yeni cevap üret" ve ayrı bir bilgi simgesi (#358). */
function NewAnswer({ disabled, onClick }: { disabled: boolean; onClick: () => void }) {
  const [info, setInfo] = useState(false);
  return (
    <Stack direction="row" spacing={0.5} sx={{ alignItems: "center", mt: 1 }}>
      <Button size="small" variant="text" disabled={disabled} onClick={onClick}>
        Yeni cevap üret
      </Button>
      <Tooltip
        title={NEW_ANSWER_INFO}
        open={info}
        onOpen={() => setInfo(true)}
        onClose={() => setInfo(false)}
        enterTouchDelay={0}
        leaveTouchDelay={8000}
      >
        <IconButton aria-label="Yeni cevap hakkında bilgi" size="small" onClick={() => setInfo(true)} sx={{ minWidth: 44, minHeight: 44 }}>
          <InfoOutlined fontSize="small" />
        </IconButton>
      </Tooltip>
    </Stack>
  );
}
