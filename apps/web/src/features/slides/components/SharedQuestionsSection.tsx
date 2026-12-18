import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  AlertTitle,
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";

import { type Question, useDocumentQuestions, useReportAnswerMutation } from "../api";
import { REPORT_MESSAGES, SlidesApiError, errorCode, errorMessage, retryPages } from "../errors";
import { Markdown } from "./Markdown";
import { ReportAnswerDialog } from "./ReportAnswerDialog";
import { LoadMore, RetryAlert, wrapText } from "./common";

function questionAnswer(question: Question) {
  if (question.is_removed) {
    return (
      <Typography variant="body2" color="text.secondary" fontStyle="italic" sx={wrapText}>
        Bu cevap bir moderatör tarafından kaldırıldı.
      </Typography>
    );
  }
  if (question.is_not_covered) {
    return (
      <Alert severity="info" sx={{ ...wrapText }}>
        <AlertTitle>Dokümanda yok</AlertTitle>
        {question.answer_text}
      </Alert>
    );
  }
  return (
    <>
      <Box sx={{ mt: 0.5 }}>
        <Markdown text={question.answer_text ?? ""} />
      </Box>
      {question.page_refs.length > 0 && (
        <Stack
          direction="row"
          spacing={1}
          useFlexGap
          sx={{ flexWrap: "wrap", mt: 1 }}
          role="group"
          aria-label="Kaynak slaytlar"
        >
          {question.page_refs.map((page) => (
            <Chip key={page} size="small" color="primary" variant="outlined" label={`Slayt ${page}`} />
          ))}
        </Stack>
      )}
    </>
  );
}

function QuestionCard({
  question,
  reporting,
  reported,
  onReport,
}: {
  question: Question;
  reporting: boolean;
  reported: boolean;
  onReport: (question: Question) => void;
}) {
  return (
    <Paper variant="outlined" sx={{ p: 1.5, minWidth: 0, ...wrapText }}>
      <Stack spacing={1}>
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
          <Typography variant="subtitle1" component="h3" fontWeight={700} sx={{ ...wrapText, flex: "1 1 100%" }}>
            {question.question_text}
          </Typography>
          <Chip size="small" label={`${question.ask_count} kez soruldu`} />
          {question.is_stale ? (
            <Chip size="small" color="warning" variant="outlined" label={`Sürüm ${question.document_version} · önceki sürüm`} />
          ) : null}
        </Stack>
        {questionAnswer(question)}
        {question.can_report ? (
          <Button
            type="button"
            size="small"
            color="error"
            variant="outlined"
            onClick={() => onReport(question)}
            disabled={reporting || reported}
            aria-label={
              reported
                ? `Bildirildi: ${question.question_text}`
                : `Yanlış cevabı bildir: ${question.question_text}`
            }
            sx={{ alignSelf: "flex-start" }}
          >
            {reported ? "Bildirildi" : "Yanlış cevabı bildir"}
          </Button>
        ) : null}
      </Stack>
    </Paper>
  );
}

export function SharedQuestionsSection({ documentId }: { documentId: number }) {
  const questionsQuery = useDocumentQuestions(documentId);
  const reportMutation = useReportAnswerMutation(documentId);
  const [reportTarget, setReportTarget] = useState<Question | null>(null);
  const [reportError, setReportError] = useState("");
  const [notice, setNotice] = useState<{ severity: "success" | "error"; text: string } | null>(null);
  const [reportedIds, setReportedIds] = useState<Set<number>>(() => new Set());

  const items = questionsQuery.data?.pages.flatMap((page) => page.items) ?? [];
  const currentQuestions = items.filter((question) => !question.is_stale);
  const staleGroups = new Map<number, Question[]>();
  for (const question of items) {
    if (!question.is_stale) continue;
    const group = staleGroups.get(question.document_version) ?? [];
    group.push(question);
    staleGroups.set(question.document_version, group);
  }

  function openReport(question: Question) {
    setReportTarget(question);
    setReportError("");
    setNotice(null);
  }

  async function submitReport(reason: string): Promise<boolean> {
    if (!reportTarget) return false;
    const target = reportTarget;
    setReportError("");
    try {
      await reportMutation.mutateAsync({
        qaId: target.qa_id,
        answerVersion: target.answer_version,
        reason,
      });
      setReportTarget(null);
      setReportedIds((current) => new Set(current).add(target.qa_id));
      setNotice({ severity: "success", text: "Bildirim moderasyon kuyruğuna iletildi." });
      return true;
    } catch (error) {
      const message = errorMessage(error, REPORT_MESSAGES);
      const code = error instanceof SlidesApiError ? error.code : errorCode(error);
      if (code === "ITEM_REMOVED" || code === "ANSWER_VERSION_OUTDATED") {
        setReportTarget(null);
        setReportError("");
        setNotice({ severity: "error", text: message });
        return false;
      }
      setReportError(message);
      return false;
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0, ...wrapText }} component="section" aria-labelledby="shared-questions-title">
      <Stack spacing={2}>
        <Stack spacing={0.5}>
          <Typography id="shared-questions-title" variant="h6" component="h2" sx={wrapText}>
            Paylaşılan Sorular
          </Typography>
          <Typography variant="caption" color="text.secondary" sx={wrapText}>
            Topluluğun bu dokümanda sorduğu sorular en çok sorulan önce listelenir.
          </Typography>
        </Stack>

        {notice ? <Alert severity={notice.severity}>{notice.text}</Alert> : null}

        {questionsQuery.isPending ? (
          <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
            <CircularProgress size={20} aria-hidden />
            <Typography variant="body2" color="text.secondary">
              Paylaşılan sorular yükleniyor…
            </Typography>
          </Stack>
        ) : (
          <>
            {questionsQuery.isError && items.length === 0 ? (
              <RetryAlert error={questionsQuery.error} onRetry={() => void retryPages(questionsQuery)} />
            ) : items.length === 0 && !questionsQuery.isError ? (
              <Alert severity="info" sx={wrapText}>
                Bu dokümanda henüz paylaşılan soru yok. İlk soruyu siz sorabilirsiniz.
              </Alert>
            ) : null}

            {currentQuestions.length > 0 ? (
              <Stack spacing={1.5} aria-label="Güncel sürüm soruları" component="div" role="list">
                {currentQuestions.map((question) => (
                  <Box key={question.qa_id} role="listitem">
                    <QuestionCard
                      question={question}
                      reporting={reportMutation.isPending && reportTarget?.qa_id === question.qa_id}
                      reported={reportedIds.has(question.qa_id)}
                      onReport={openReport}
                    />
                  </Box>
                ))}
              </Stack>
            ) : null}

            {currentQuestions.length === 0 && staleGroups.size > 0 ? (
              <Typography variant="body2" color="text.secondary">
                Güncel sürümde henüz paylaşılan soru yok.
              </Typography>
            ) : null}

            {[...staleGroups.entries()].map(([version, group]) => (
              <Accordion key={version} variant="outlined" disableGutters>
                <AccordionSummary
                  expandIcon={<ExpandMoreIcon />}
                  aria-controls={`stale-questions-${version}-content`}
                  id={`stale-questions-${version}-header`}
                >
                  <Typography variant="subtitle2" sx={wrapText}>
                    Sürüm {version} · Önceki sürüm soruları
                  </Typography>
                </AccordionSummary>
                <AccordionDetails>
                  <Stack spacing={1.5}>
                    <Typography variant="caption" color="text.secondary">
                      Bu sorular önceki bir doküman sürümüne aittir; güncel cevaplarda kullanılmaz.
                    </Typography>
                    {group.map((question) => (
                      <QuestionCard
                        key={question.qa_id}
                        question={question}
                        reporting={reportMutation.isPending && reportTarget?.qa_id === question.qa_id}
                        reported={reportedIds.has(question.qa_id)}
                        onReport={openReport}
                      />
                    ))}
                  </Stack>
                </AccordionDetails>
              </Accordion>
            ))}

            {questionsQuery.isError && items.length > 0 ? (
              <RetryAlert error={questionsQuery.error} onRetry={() => void retryPages(questionsQuery)} />
            ) : null}
            {questionsQuery.hasNextPage && !questionsQuery.isError ? (
              <LoadMore
                loading={questionsQuery.isFetchingNextPage}
                onClick={() => void questionsQuery.fetchNextPage()}
              />
            ) : null}
          </>
        )}
      </Stack>

      {reportTarget ? (
        <ReportAnswerDialog
          key={reportTarget.qa_id}
          open
          questionText={reportTarget.question_text}
          submitting={reportMutation.isPending}
          serverError={reportError}
          onClose={() => {
            setReportTarget(null);
            setReportError("");
          }}
          onSubmit={submitReport}
        />
      ) : null}
    </Paper>
  );
}
