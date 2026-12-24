import AddIcon from "@mui/icons-material/Add";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../../components/EmptyState";
import {
  type CourseSummary,
  PETITION_TYPE_LABELS,
  type PetitionType,
  useIsStudent,
  usePetitions,
  useSignPetition,
  useWithdrawSignature,
} from "../api";
import { CourseSearchField } from "../components/CourseSearchField";
import { PetitionCard } from "../components/PetitionCard";
import { QueryErrorAlert } from "../components/QueryErrorAlert";
import { getErrorMessage } from "../errors";
import { petitionDetailPath, usePetitionsBasePath } from "../paths";

const TYPE_FILTERS: { value: PetitionType | null; label: string }[] = [
  { value: null, label: "Tümü" },
  ...(Object.keys(PETITION_TYPE_LABELS) as PetitionType[]).map((value) => ({
    value,
    label: PETITION_TYPE_LABELS[value],
  })),
];

function parseCourseId(raw: string | null): number | null {
  if (raw === null || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

function emptyTitle(type: PetitionType | null, courseId: number | null): string {
  if (courseId !== null) return "Bu ders için henüz dilekçe açılmamış";
  if (type !== null) return "Bu türde henüz dilekçe yok";
  return "Henüz dilekçe yok";
}

function PetitionsLoading() {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
      <CircularProgress aria-label="Dilekçeler yükleniyor" />
    </Box>
  );
}

/**
 * Boş liste; dilekçe açmayı yalnızca açabilene önerir. Rol ancak liste boşken sorulur ve
 * beklenir: metin sonradan değişseydi ekran okuyucu başlığı iki kez okurdu.
 */
function EmptyPetitions({ title, newPath }: { title: string; newPath: string }) {
  const role = useIsStudent();
  // `isPending` değil: bağlantı yokken istek beklemede kalır, gösterge de takılırdı.
  if (role.isLoading) return <PetitionsLoading />;
  const isStudent = role.data === true;
  return (
    <EmptyState
      illustration="petitions"
      title={title}
      description={
        isStudent
          ? "Kontenjan, yeni şube ya da açılmayan ders için ilk dilekçeyi siz açabilirsiniz."
          : undefined
      }
      action={
        isStudent ? (
          <Button component={RouterLink} to={newPath} variant="contained">
            Dilekçe yaz
          </Button>
        ) : undefined
      }
    />
  );
}

/** Dilekçeler ana sayfası: tür filtresi, imza sayısı, tek tıkla imzala / geri çek. */
export function PetitionsPage() {
  const [type, setType] = useState<PetitionType | null>(null);
  const [searchParams, setSearchParams] = useSearchParams();
  const courseId = parseCourseId(searchParams.get("course_id"));
  const basePath = usePetitionsBasePath();
  const petitions = usePetitions(type, courseId);
  const [pickedCourse, setPickedCourse] = useState<CourseSummary | null>(null);
  const sign = useSignPetition();
  const withdraw = useWithdrawSignature();

  const busyId = sign.isPending ? sign.variables : withdraw.isPending ? withdraw.variables : null;
  const actionError = sign.error ?? withdraw.error;

  // Dersin adı adreste yok: az önce seçilen dersten, sayfa yenilendiyse listeden okunur.
  const courseCode =
    pickedCourse?.id === courseId
      ? pickedCourse?.code
      : petitions.data?.items.find((petition) => petition.course_id === courseId)?.course_code;

  const pickCourse = (course: CourseSummary | null) => {
    setPickedCourse(course);
    setSearchParams(course === null ? {} : { course_id: String(course.id) });
  };

  return (
    <Stack spacing={2} sx={{ width: "100%" }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          flexWrap: "wrap",
        }}
      >
        <Typography variant="h5" component="h1">
          Dilekçeler
        </Typography>
        <Button
          component={RouterLink}
          to={`${basePath}/new`}
          variant="contained"
          startIcon={<AddIcon />}
          sx={{ minHeight: 44 }}
        >
          Yeni dilekçe
        </Button>
      </Box>

      <Stack
        direction="row"
        spacing={1}
        useFlexGap
        role="group"
        aria-label="Dilekçe türü"
        sx={{ flexWrap: "wrap" }}
      >
        {TYPE_FILTERS.map((filter) => (
          <Chip
            key={filter.label}
            label={filter.label}
            clickable
            color={type === filter.value ? "primary" : "default"}
            variant={type === filter.value ? "filled" : "outlined"}
            aria-pressed={type === filter.value}
            onClick={() => setType(filter.value)}
            sx={{ minHeight: 44 }}
          />
        ))}
      </Stack>

      {courseId === null ? (
        <CourseSearchField value={null} onChange={pickCourse} includeUnoffered />
      ) : (
        <Alert
          severity="info"
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() => pickCourse(null)}
              sx={{ minHeight: 44 }}
            >
              Tümünü göster
            </Button>
          }
        >
          {courseCode
            ? `Yalnızca ${courseCode} dersinin dilekçeleri gösteriliyor.`
            : "Yalnızca seçili dersin dilekçeleri gösteriliyor."}
        </Alert>
      )}

      {actionError && (
        <Alert severity="error" onClose={() => (sign.error ? sign.reset() : withdraw.reset())}>
          {getErrorMessage(actionError)}
        </Alert>
      )}

      {petitions.isPending ? (
        <PetitionsLoading />
      ) : petitions.isError && !petitions.data ? (
        <QueryErrorAlert
          error={petitions.error}
          title="Dilekçeler yüklenemedi."
          onRetry={() => void petitions.refetch()}
        />
      ) : petitions.data.items.length === 0 ? (
        <EmptyPetitions
          // Boş süzgeçler arasında metin aynı kalabilir; anahtar yeniden duyurulmasını sağlar.
          key={`${type}-${courseId}`}
          title={emptyTitle(type, courseId)}
          newPath={`${basePath}/new`}
        />
      ) : (
        <Stack spacing={1.5} component="section" aria-label="Dilekçe listesi">
          {petitions.data.items.map((petition) => (
            <PetitionCard
              key={petition.id}
              petition={petition}
              detailPath={petitionDetailPath(basePath, petition.id)}
              busy={busyId === petition.id}
              onSign={(id) => sign.mutate(id)}
              onWithdraw={(id) => withdraw.mutate(id)}
            />
          ))}
        </Stack>
      )}

      {/* Yüklenmiş liste varken gelen hata listeyi silmez. */}
      {petitions.isError && petitions.data && (
        <QueryErrorAlert
          error={petitions.error}
          title={
            petitions.isFetchNextPageError
              ? "Dilekçelerin devamı yüklenemedi."
              : "Dilekçeler yenilenemedi."
          }
          onRetry={() =>
            void (petitions.isFetchNextPageError ? petitions.fetchNextPage() : petitions.refetch())
          }
        />
      )}

      {petitions.hasNextPage && !petitions.isFetchNextPageError && (
        <Button
          variant="outlined"
          // Yenileme sürerken basılırsa yenileme iptal olur ve eski imza sayıları kalırdı.
          disabled={petitions.isFetching}
          onClick={() => void petitions.fetchNextPage()}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          {petitions.isFetchingNextPage ? "Yükleniyor…" : "Daha fazla yükle"}
        </Button>
      )}
    </Stack>
  );
}
