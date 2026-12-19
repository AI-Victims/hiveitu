import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import GroupsIcon from "@mui/icons-material/Groups";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControl,
  FormControlLabel,
  FormLabel,
  Paper,
  Radio,
  RadioGroup,
  Stack,
  Typography,
} from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { Link as RouterLink, useLocation, useParams } from "react-router-dom";

import { useCourseDetail, useRemoveDemand, useSetDemand } from "../api";
import { AuthGate } from "../components/AuthGate";
import { InstructorPreferenceList } from "../components/InstructorPreferenceList";
import { errorMessage, isCourseNotFound } from "../errors";
import { catalogBasePath, courseCommunityPath } from "../filters";

interface FeedbackState {
  severity: "success" | "error";
  text: string;
}

function CourseDetailContent() {
  const location = useLocation();
  const { courseId } = useParams();
  const backPath = catalogBasePath(location.pathname);

  const parsedCourseId =
    courseId && /^\d+$/.test(courseId) ? Number(courseId) : NaN;
  const isValidCourseId =
    Number.isInteger(parsedCourseId) && parsedCourseId > 0;

  const detailQuery = useCourseDetail(parsedCourseId, isValidCourseId);
  const setDemand = useSetDemand();
  const removeDemand = useRemoveDemand();

  const [selectedCrn, setSelectedCrn] = useState<string>("");
  const [feedback, setFeedback] = useState<FeedbackState | null>(null);
  const mutatingRef = useRef(false);

  const course = detailQuery.data;
  const courseKey = course?.id;
  const myDemandCrn = course?.my_demand?.crn ?? "";

  useEffect(() => {
    if (courseKey === undefined) return;
    setSelectedCrn(myDemandCrn);
  }, [courseKey, myDemandCrn]);

  const isMutating = setDemand.isPending || removeDemand.isPending;

  async function handleSaveDemand() {
    if (!course || mutatingRef.current || isMutating) return;
    mutatingRef.current = true;
    setFeedback(null);
    const wasInList = course.my_demand !== null;
    try {
      await setDemand.mutateAsync({
        courseId: course.id,
        crn: selectedCrn === "" ? null : selectedCrn,
      });
      setFeedback({
        severity: "success",
        text: wasInList
          ? "Eğitmen tercihiniz güncellendi."
          : "Ders 'almak istiyorum' listenize eklendi.",
      });
    } catch (err) {
      setFeedback({
        severity: "error",
        text: errorMessage(err, "İsteğiniz kaydedilemedi."),
      });
    } finally {
      mutatingRef.current = false;
    }
  }

  async function handleRemoveDemand() {
    if (!course || mutatingRef.current || isMutating) return;
    mutatingRef.current = true;
    setFeedback(null);
    try {
      await removeDemand.mutateAsync(course.id);
      setSelectedCrn("");
      setFeedback({
        severity: "success",
        text: "Ders 'almak istiyorum' listenizden çıkarıldı.",
      });
    } catch (err) {
      setFeedback({
        severity: "error",
        text: errorMessage(err, "Ders listenizden çıkarılamadı."),
      });
    } finally {
      mutatingRef.current = false;
    }
  }

  return (
    <Box sx={{ width: "100%", minWidth: 0 }}>
      <Stack spacing={2}>
        <Box>
          <Button
            component={RouterLink}
            to={backPath}
            variant="text"
            startIcon={<ArrowBackIcon />}
          >
            Ders kataloğuna dön
          </Button>
        </Box>

        {!isValidCourseId ? (
          <Alert severity="error">Geçersiz ders numarası.</Alert>
        ) : detailQuery.isPending ? (
          <Stack direction="row" spacing={1} alignItems="center" sx={{ py: 2 }}>
            <CircularProgress size={20} />
            <Typography color="text.secondary">
              Ders bilgileri yükleniyor…
            </Typography>
          </Stack>
        ) : isCourseNotFound(detailQuery.error) ? (
          <Paper variant="outlined" sx={{ p: 3 }}>
            <Alert severity="info">Ders bulunamadı.</Alert>
          </Paper>
        ) : detailQuery.isError || !course ? (
          <Alert
            severity="error"
            action={
              <Button
                color="inherit"
                size="small"
                onClick={() => void detailQuery.refetch()}
              >
                Tekrar dene
              </Button>
            }
          >
            {errorMessage(detailQuery.error, "Ders detayları yüklenemedi.")}
          </Alert>
        ) : (
          <>
            <Card variant="outlined" sx={{ minWidth: 0 }}>
              <CardContent sx={{ minWidth: 0 }}>
                <Stack spacing={1.5}>
                  <Stack
                    direction="row"
                    spacing={1}
                    useFlexGap
                    flexWrap="wrap"
                    alignItems="center"
                    justifyContent="space-between"
                  >
                    <Typography
                      variant="subtitle1"
                      color="primary"
                      fontWeight={700}
                    >
                      {course.code}
                    </Typography>
                    <Chip
                      size="small"
                      color="primary"
                      variant="outlined"
                      label={course.term.name}
                    />
                  </Stack>

                  <Typography
                    variant="h5"
                    component="h1"
                    fontWeight={700}
                    sx={{ overflowWrap: "anywhere" }}
                  >
                    {course.name}
                  </Typography>

                  <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                    <Chip
                      color="secondary"
                      label={`${course.demand_count} öğrenci almak istiyor`}
                    />
                    {course.my_demand ? (
                      <Chip color="success" label="Listemde" />
                    ) : null}
                  </Stack>

                  <Box>
                    <Button
                      component={RouterLink}
                      to={courseCommunityPath(location.pathname, course.id)}
                      variant="outlined"
                      startIcon={<GroupsIcon />}
                      sx={{ minHeight: 44 }}
                    >
                      Ders topluluğu
                    </Button>
                  </Box>
                </Stack>
              </CardContent>
            </Card>

            <Card variant="outlined" sx={{ minWidth: 0 }}>
              <CardContent sx={{ minWidth: 0 }}>
                <Stack spacing={2}>
                  {course.my_demand ? (
                    <Alert severity="success">
                      Bu ders &apos;almak istiyorum&apos; listenizde.{" "}
                      {course.my_demand.instructor
                        ? `Seçili eğitmen: ${course.my_demand.instructor}${
                            course.my_demand.crn
                              ? ` (CRN: ${course.my_demand.crn})`
                              : ""
                          }.`
                        : "Eğitmen tercihi yapılmadı."}
                    </Alert>
                  ) : null}

                  <FormControl component="fieldset">
                    <FormLabel component="legend">
                      Eğitmen / Şube Tercihi
                    </FormLabel>
                    <RadioGroup
                      aria-label="Eğitmen / Şube Tercihi"
                      value={selectedCrn}
                      onChange={(event) => setSelectedCrn(event.target.value)}
                    >
                      <FormControlLabel
                        value=""
                        control={<Radio />}
                        label="Eğitmen tercihim yok"
                        sx={{ minHeight: 44 }}
                      />
                      {course.sections.map((section) => (
                        <FormControlLabel
                          key={section.crn}
                          value={section.crn}
                          control={<Radio />}
                          label={`${section.instructor} (CRN: ${section.crn})`}
                          sx={{ minHeight: 44 }}
                        />
                      ))}
                    </RadioGroup>
                  </FormControl>

                  {course.sections.length === 0 ? (
                    <Typography variant="caption" color="text.secondary">
                      Bu ders için aktif şube bulunmuyor; eğitmen seçmeden
                      listenize ekleyebilirsiniz.
                    </Typography>
                  ) : null}

                  {feedback ? (
                    <Alert
                      severity={feedback.severity}
                      role={feedback.severity === "error" ? "alert" : "status"}
                    >
                      {feedback.text}
                    </Alert>
                  ) : null}

                  <Stack
                    direction={{ xs: "column", sm: "row" }}
                    spacing={1.5}
                    useFlexGap
                    flexWrap="wrap"
                  >
                    <Button
                      type="button"
                      variant="contained"
                      disabled={isMutating}
                      onClick={() => void handleSaveDemand()}
                    >
                      {course.my_demand
                        ? "Tercihi güncelle"
                        : "Almak istiyorum"}
                    </Button>

                    {course.my_demand ? (
                      <Button
                        type="button"
                        variant="outlined"
                        color="error"
                        disabled={isMutating}
                        onClick={() => void handleRemoveDemand()}
                      >
                        Listemden çıkar
                      </Button>
                    ) : null}
                  </Stack>
                </Stack>
              </CardContent>
            </Card>

            <InstructorPreferenceList
              preferences={course.instructor_preferences}
              totalDemand={course.demand_count}
            />
          </>
        )}
      </Stack>
    </Box>
  );
}

export function CourseDetailPage() {
  return (
    <AuthGate>
      <CourseDetailContent />
    </AuthGate>
  );
}
