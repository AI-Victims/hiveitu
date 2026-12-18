import {
  Alert,
  AlertTitle,
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  TextField,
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
  const submit = (event: FormEvent) => {
    event.preventDefault();
    // `ask.isPending` ancak yeniden çizimden sonra değişir; aynı anda gelen ikinci submit'i ref durdurur.
    if (sending.current || trimmed === "") return;
    sending.current = true;
    ask.mutate(trimmed, {
      onSuccess: (answer) => {
        setExchanges((list) => [...list, { id: list.length, question: trimmed, answer }]);
        setQuestion("");
        setRefocus(true);
      },
      onSettled: () => {
        sending.current = false;
      },
    });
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
          </Paper>
        ))}
      </Stack>

      <Stack component="form" spacing={1.5} onSubmit={submit} noValidate>
        <TextField
          label="Sorunuz"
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
