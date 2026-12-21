import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import AutoAwesomeOutlined from "@mui/icons-material/AutoAwesomeOutlined";
import CloseIcon from "@mui/icons-material/Close";
import GroupsIcon from "@mui/icons-material/Groups";
import {
  Alert,
  Box,
  Button,
  FormControlLabel,
  Radio,
  RadioGroup,
  Stack,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import { useEffect, useRef, useState } from "react";
import { Link as RouterLink, useLocation, useParams } from "react-router-dom";

import { useCourseDetail, useRemoveDemand, useSetDemand } from "../api";
import { AuthGate } from "../components/AuthGate";
import { CourseDetailSkeleton } from "../components/CatalogSkeleton";
import { CrnCopy } from "../components/CrnCopy";
import { InstructorPreferenceList } from "../components/InstructorPreferenceList";
import { errorMessage, isCourseNotFound } from "../errors";
import { catalogBasePath, courseCommunityPath, isEmbedPath } from "../filters";

interface FeedbackState {
  courseId: number;
  severity: "success" | "error";
  text: string;
}

const badgeBase = {
  borderRadius: 999,
  px: 1,
  py: 0.25,
  fontSize: 12,
  fontWeight: 600,
  display: "inline-block",
} as const;

/**
 * Ders detayı: özet, eğitmen/CRN tercihi, ekleme-güncelleme ve kaldırma. Tam sayfa route'ta
 * geri bağlantısıyla; mobil katalogda ise `onClose` verilerek bottom sheet içinde kullanılır.
 */
export function CourseDetailContent({
  courseIdOverride,
  onClose,
  onBack,
  onDemandChange,
}: {
  courseIdOverride?: number;
  onClose?: () => void;
  /** Masaüstü sağ panelde yalnızca ok ikonuyla paneli kapatır. */
  onBack?: () => void;
  /** Ana katalogdaki geri alma bildirimiyle çakışmayı önler. */
  onDemandChange?: () => void;
}) {
  const location = useLocation();
  const { courseId } = useParams();
  const backPath = catalogBasePath(location.pathname);
  const embedPrefix = isEmbedPath(location.pathname) ? "/embed" : "";

  const rawCourseId = courseIdOverride !== undefined ? String(courseIdOverride) : (courseId ?? "");
  const parsedCourseId = /^\d+$/.test(rawCourseId) ? Number(rawCourseId) : NaN;
  const isValidCourseId = Number.isInteger(parsedCourseId) && parsedCourseId > 0;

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
    setFeedback(null);
  }, [parsedCourseId]);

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
      onDemandChange?.();
      setFeedback({
        courseId: course.id,
        severity: "success",
        text: wasInList
          ? "Eğitmen tercihiniz güncellendi."
          : "Ders listenize eklendi.",
      });
    } catch (err) {
      setFeedback({
        courseId: course.id,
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
      onDemandChange?.();
      setSelectedCrn("");
      setFeedback({
        courseId: course.id,
        severity: "success",
        text: "Ders listenizden çıkarıldı.",
      });
    } catch (err) {
      setFeedback({
        courseId: course.id,
        severity: "error",
        text: errorMessage(err, "Ders listenizden çıkarılamadı."),
      });
    } finally {
      mutatingRef.current = false;
    }
  }

  return (
    <Box sx={{ width: "100%", minWidth: 0 }}>
      <Stack spacing={1.5}>
        <Box>
          {onClose ? (
            <Button
              type="button"
              variant="text"
              startIcon={<CloseIcon />}
              onClick={onClose}
              sx={{ minHeight: 44, borderRadius: 2 }}
            >
              Kapat
            </Button>
          ) : onBack ? (
            <Button
              type="button"
              variant="text"
              onClick={onBack}
              aria-label="Ders detayını kapat"
              sx={{ minHeight: 44, minWidth: 44, px: 1, borderRadius: 2 }}
            >
              <ArrowBackIcon fontSize="small" />
            </Button>
          ) : (
            <Button
              component={RouterLink}
              to={backPath}
              variant="text"
              startIcon={<ArrowBackIcon />}
              sx={{ minHeight: 44, borderRadius: 2 }}
            >
              Ders kataloğuna dön
            </Button>
          )}
        </Box>

        {!isValidCourseId ? (
          <Alert severity="error">Geçersiz ders numarası.</Alert>
        ) : detailQuery.isPending ? (
          <CourseDetailSkeleton />
        ) : isCourseNotFound(detailQuery.error) ? (
          <Box
            sx={{
              p: 2,
              borderRadius: 2,
              bgcolor: "action.hover",
            }}
          >
            <Alert severity="info">Ders bulunamadı.</Alert>
          </Box>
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
            <Box
              sx={{
                minWidth: 0,
                p: 2,
                borderRadius: 2,
                bgcolor: "action.hover",
              }}
            >
              <Stack spacing={1.25}>
                <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                  <Typography
                    component="span"
                    sx={{
                      color: "primary.main",
                      fontWeight: 700,
                      fontSize: 15,
                      fontVariantNumeric: "tabular-nums",
                    }}
                  >
                    {course.code}
                  </Typography>
                  <Box
                    component="span"
                    sx={(theme) => ({
                      ...badgeBase,
                      color: "text.secondary",
                      bgcolor: alpha(theme.palette.text.secondary, 0.1),
                    })}
                  >
                    {course.term.name}
                  </Box>
                </Stack>

                <Typography
                  variant="h5"
                  component="h1"
                  fontWeight={700}
                  sx={{ overflowWrap: "anywhere" }}
                >
                  {course.name}
                </Typography>

                <Stack direction="row" spacing={0.75} useFlexGap flexWrap="wrap" alignItems="center">
                  <Box
                    component="span"
                    sx={(theme) => ({
                      ...badgeBase,
                      color: "text.secondary",
                      bgcolor: alpha(theme.palette.text.secondary, 0.1),
                      fontVariantNumeric: "tabular-nums",
                    })}
                  >
                    {`${course.demand_count} öğrenci almak istiyor`}
                  </Box>
                  {course.my_demand ? (
                    <Box
                      component="span"
                      sx={(theme) => ({
                        ...badgeBase,
                        color: "success.main",
                        bgcolor: alpha(theme.palette.success.main, 0.14),
                      })}
                    >
                      Listemde
                    </Box>
                  ) : null}
                  {course.my_demand?.instructor ? (
                    <Box
                      component="span"
                      sx={{ display: "inline-flex", alignItems: "center", gap: 0.5, flexWrap: "wrap" }}
                    >
                      <Typography component="span" color="text.secondary" sx={{ fontSize: 13 }}>
                        {course.my_demand.instructor}
                      </Typography>
                      {course.my_demand.crn ? (
                        <>
                          <Typography component="span" color="text.secondary" sx={{ fontSize: 13 }}>
                            ·
                          </Typography>
                          <CrnCopy crn={course.my_demand.crn} />
                        </>
                      ) : null}
                    </Box>
                  ) : null}
                </Stack>

                <Stack direction="row" spacing={0.5} useFlexGap flexWrap="wrap" alignItems="center">
                  <Button
                    component={RouterLink}
                    to={courseCommunityPath(location.pathname, course.id)}
                    variant="outlined"
                    startIcon={<GroupsIcon />}
                    sx={{
                      minHeight: 40,
                      borderRadius: 2,
                      borderColor: "divider",
                      color: "text.primary",
                    }}
                  >
                    Ders topluluğu
                  </Button>
                  <Button
                    component={RouterLink}
                    to={`${embedPrefix}/study-groups?courseId=${course.id}`}
                    variant="text"
                    size="small"
                    startIcon={<GroupsIcon />}
                    sx={{ minHeight: 36, borderRadius: 1.5, px: 1.25 }}
                  >
                    Çalışma Grupları
                  </Button>
                  <Button
                    component={RouterLink}
                    to={`${embedPrefix}/slides/courses/${course.id}`}
                    variant="text"
                    size="small"
                    startIcon={<AutoAwesomeOutlined />}
                    sx={{ minHeight: 36, borderRadius: 1.5, px: 1.25 }}
                  >
                    Slayt Asistanı
                  </Button>
                </Stack>
              </Stack>
            </Box>

            <Box
              sx={{
                minWidth: 0,
                p: 2,
                borderRadius: 2,
                bgcolor: "action.hover",
              }}
            >
              <Stack spacing={1.5}>
                <Box component="fieldset" sx={{ border: 0, p: 0, m: 0, minWidth: 0 }}>
                  <Typography
                    component="legend"
                    sx={{
                      p: 0,
                      mb: 0.5,
                      color: "text.secondary",
                      fontSize: 13,
                      fontWeight: 600,
                    }}
                  >
                    Şube tercihi
                  </Typography>
                  <RadioGroup
                    aria-label="Eğitmen / Şube Tercihi"
                    value={selectedCrn}
                    onChange={(event) => setSelectedCrn(event.target.value)}
                  >
                    <FormControlLabel
                      value=""
                      control={<Radio size="small" />}
                      label="Eğitmen tercihim yok"
                      sx={{
                        minHeight: 44,
                        mr: 0,
                        px: 0.5,
                        borderRadius: 1.5,
                        "&:hover": { bgcolor: "action.selected" },
                        "& .MuiFormControlLabel-label": { fontSize: 14 },
                      }}
                    />
                    {course.sections.map((section) => (
                      <FormControlLabel
                        key={section.crn}
                        value={section.crn}
                        control={
                          <Radio
                            size="small"
                            slotProps={{
                              input: {
                                "aria-label": `${section.instructor} (CRN: ${section.crn})`,
                              },
                            }}
                          />
                        }
                        label={
                          <Box
                            component="span"
                            sx={{
                              display: "inline-flex",
                              alignItems: "center",
                              gap: 0.25,
                              flexWrap: "wrap",
                              fontSize: 14,
                              fontVariantNumeric: "tabular-nums",
                            }}
                          >
                            <Box component="span">{section.instructor}</Box>
                            <Box component="span" sx={{ color: "text.secondary" }}>
                              (CRN:
                            </Box>
                            <CrnCopy crn={section.crn} prefix={false} />
                            <Box component="span" sx={{ color: "text.secondary" }}>
                              )
                            </Box>
                          </Box>
                        }
                        sx={{
                          minHeight: 44,
                          mr: 0,
                          px: 0.5,
                          borderRadius: 1.5,
                          "&:hover": { bgcolor: "action.selected" },
                          "& .MuiFormControlLabel-label": {
                            fontSize: 14,
                            fontVariantNumeric: "tabular-nums",
                          },
                        }}
                      />
                    ))}
                  </RadioGroup>
                </Box>

                {course.sections.length === 0 ? (
                  <Typography variant="caption" color="text.secondary">
                    Bu ders için aktif şube bulunmuyor; eğitmen seçmeden listenize
                    ekleyebilirsiniz.
                  </Typography>
                ) : null}

                {feedback && feedback.courseId === course.id ? (
                  <Alert
                    severity={feedback.severity}
                    role={feedback.severity === "error" ? "alert" : "status"}
                  >
                    {feedback.text}
                  </Alert>
                ) : null}

                <Stack
                  direction={{ xs: "column", sm: "row" }}
                  spacing={1}
                  useFlexGap
                  flexWrap="wrap"
                >
                  <Button
                    type="button"
                    variant="contained"
                    disabled={isMutating}
                    onClick={() => void handleSaveDemand()}
                    sx={{ minHeight: 44, borderRadius: 2, px: 2.5 }}
                  >
                    {course.my_demand ? "Tercihi güncelle" : "Almak istiyorum"}
                  </Button>

                  {course.my_demand ? (
                    <Button
                      type="button"
                      variant="outlined"
                      disabled={isMutating}
                      onClick={() => void handleRemoveDemand()}
                      sx={{
                        minHeight: 44,
                        borderRadius: 2,
                        px: 2.5,
                        color: "text.secondary",
                        borderColor: "divider",
                      }}
                    >
                      Listemden çıkar
                    </Button>
                  ) : null}
                </Stack>
              </Stack>
            </Box>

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
