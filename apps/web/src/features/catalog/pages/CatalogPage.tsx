import ClearIcon from "@mui/icons-material/Clear";
import SearchIcon from "@mui/icons-material/Search";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  IconButton,
  InputAdornment,
  Paper,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
  useMediaQuery,
  useTheme,
} from "@mui/material";
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";

import {
  type MyDemand,
  useCourses,
  useCurrentTerm,
  useMyDemands,
  useRemoveDemand,
  useSetDemand,
} from "../api";
import { AuthGate } from "../components/AuthGate";
import { CourseCard } from "../components/CourseCard";
import { CourseRow } from "../components/CourseRow";
import { MyDemandCard } from "../components/MyDemandCard";
import {
  errorMessage,
  isCatalogUnavailable,
  isForbiddenError,
} from "../errors";
import {
  type CourseFilterState,
  INITIAL_FILTER_STATE,
  SEARCH_MAX_LENGTH,
  courseDetailPath,
  filterCourses,
  isEmbedPath,
  listDepartmentCodes,
} from "../filters";

export interface CatalogPageProps {
  /** Arama girdisi gecikmesi (ms). Testlerde 0 verilebilir; varsayılan 250 ms. */
  searchDebounceMs?: number;
}

function CatalogContent({ searchDebounceMs = 250 }: CatalogPageProps) {
  const location = useLocation();
  // Telefonda ve mobil WebView'da kartlar yerine ince satırlar (#372).
  const theme = useTheme();
  const narrow = useMediaQuery(theme.breakpoints.down("sm"), { noSsr: true });
  const compact = narrow || isEmbedPath(location.pathname);
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab: "all" | "mine" =
    searchParams.get("tab") === "mine" ? "mine" : "all";

  const [searchInput, setSearchInput] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [filterState, setFilterState] =
    useState<CourseFilterState>(INITIAL_FILTER_STATE);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [pendingCourseIds, setPendingCourseIds] = useState<Set<number>>(
    () => new Set(),
  );
  const pendingRef = useRef<Set<number>>(new Set());

  useEffect(() => {
    if (searchDebounceMs <= 0) {
      setDebouncedQ(searchInput.trim());
      return;
    }
    const timer = window.setTimeout(() => {
      setDebouncedQ(searchInput.trim());
    }, searchDebounceMs);
    return () => window.clearTimeout(timer);
  }, [searchInput, searchDebounceMs]);

  const currentTermQuery = useCurrentTerm(true);
  const coursesQuery = useCourses(debouncedQ, true);
  const myDemandsQuery = useMyDemands(true);

  const setDemand = useSetDemand();
  const removeDemand = useRemoveDemand();

  const allCourses = useMemo(
    () => coursesQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [coursesQuery.data],
  );

  const myDemands = useMemo(
    () => myDemandsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [myDemandsQuery.data],
  );

  const myDemandByCourseId = useMemo(() => {
    const map = new Map<number, MyDemand>();
    for (const item of myDemands) {
      map.set(item.course_id, item);
    }
    return map;
  }, [myDemands]);

  const myDemandIds = useMemo(
    () => new Set(myDemands.map((item) => item.course_id)),
    [myDemands],
  );

  const canManageDemand = !isForbiddenError(myDemandsQuery.error);

  const departmentCodes = useMemo(() => {
    const codes = listDepartmentCodes(allCourses);
    if (filterState.department && !codes.includes(filterState.department)) {
      return [...codes, filterState.department].sort((a, b) =>
        a.localeCompare(b, "tr"),
      );
    }
    return codes;
  }, [allCourses, filterState.department]);

  const filteredCourses = useMemo(
    () => filterCourses(allCourses, filterState, myDemandIds),
    [allCourses, filterState, myDemandIds],
  );

  const hasActiveQuickFilter =
    filterState.department !== null ||
    filterState.onlyWithDemand ||
    filterState.onlyInMyList;

  const catalogUnavailable =
    isCatalogUnavailable(coursesQuery.error) ||
    (activeTab === "mine" && isCatalogUnavailable(myDemandsQuery.error)) ||
    (!coursesQuery.data && isCatalogUnavailable(currentTermQuery.error));

  function markPending(courseId: number, active: boolean) {
    if (active) {
      pendingRef.current.add(courseId);
    } else {
      pendingRef.current.delete(courseId);
    }
    setPendingCourseIds(new Set(pendingRef.current));
  }

  async function handleAddDemand(courseId: number) {
    if (pendingRef.current.has(courseId)) return;
    markPending(courseId, true);
    setMutationError(null);
    try {
      await setDemand.mutateAsync({ courseId, crn: null });
    } catch (err) {
      setMutationError(errorMessage(err, "Ders listenize eklenemedi."));
    } finally {
      markPending(courseId, false);
    }
  }

  async function handleRemoveDemand(courseId: number) {
    if (pendingRef.current.has(courseId)) return;
    markPending(courseId, true);
    setMutationError(null);
    try {
      await removeDemand.mutateAsync(courseId);
    } catch (err) {
      setMutationError(errorMessage(err, "Ders listenizden çıkarılamadı."));
    } finally {
      markPending(courseId, false);
    }
  }

  function handleSearchChange(value: string) {
    setSearchInput(value);
    if (searchDebounceMs <= 0) {
      setDebouncedQ(value.trim());
    }
  }

  function handleClearSearch() {
    setSearchInput("");
    setDebouncedQ("");
  }

  function handleTabChange(nextTab: "all" | "mine") {
    if (nextTab === "mine") {
      setSearchParams({ tab: "mine" });
    } else {
      setSearchParams({});
    }
  }

  function clearQuickFilters() {
    setFilterState(INITIAL_FILTER_STATE);
  }

  return (
    <Box sx={{ width: "100%", minWidth: 0 }}>
      <Stack spacing={2}>
        <Stack
          direction="row"
          spacing={1}
          useFlexGap
          flexWrap="wrap"
          alignItems="center"
          justifyContent="space-between"
        >
          <Typography variant="h5" component="h1" fontWeight={700}>
            Ders Kataloğu
          </Typography>
          {currentTermQuery.data ? (
            <Chip
              size="small"
              color="primary"
              variant="outlined"
              label={currentTermQuery.data.name}
            />
          ) : null}
        </Stack>

        <Tabs
          value={activeTab}
          onChange={(_event, value: "all" | "mine") => handleTabChange(value)}
          variant="fullWidth"
          aria-label="Ders kataloğu görünümleri"
        >
          <Tab value="all" label="Tüm Dersler" sx={{ minHeight: 44 }} />
          <Tab value="mine" label="Listem" sx={{ minHeight: 44 }} />
        </Tabs>

        {mutationError ? (
          <Alert severity="error" onClose={() => setMutationError(null)}>
            {mutationError}
          </Alert>
        ) : null}

        {catalogUnavailable ? (
          <Paper variant="outlined" sx={{ p: 3 }}>
            <Stack spacing={1}>
              <Alert severity="info">
                Bu dönemin ders listesi henüz yüklenmedi.
              </Alert>
              <Typography variant="body2" color="text.secondary">
                Yönetici güncel dönemin ders listesini yüklediğinde dersler
                burada görünecektir.
              </Typography>
            </Stack>
          </Paper>
        ) : activeTab === "all" ? (
          <Stack spacing={2}>
            <TextField
              label="Ders kodu veya adı ara"
              placeholder="Ör. BLG 411E veya Algoritma"
              value={searchInput}
              onChange={(event) => handleSearchChange(event.target.value)}
              fullWidth
              slotProps={{
                htmlInput: {
                  maxLength: SEARCH_MAX_LENGTH,
                },
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon fontSize="small" />
                    </InputAdornment>
                  ),
                  endAdornment: searchInput ? (
                    <InputAdornment position="end">
                      <IconButton
                        aria-label="Aramayı temizle"
                        onClick={handleClearSearch}
                        edge="end"
                        sx={{ minWidth: 44, minHeight: 44 }}
                      >
                        <ClearIcon fontSize="small" />
                      </IconButton>
                    </InputAdornment>
                  ) : null,
                },
              }}
            />

            <Stack spacing={1}>
              <Stack
                direction="row"
                spacing={1}
                useFlexGap
                flexWrap="wrap"
                alignItems="center"
                role="group"
                aria-label="Hızlı filtreler"
              >
                <Chip
                  label="Yalnızca talebi olanlar"
                  clickable
                  color={filterState.onlyWithDemand ? "primary" : "default"}
                  variant={filterState.onlyWithDemand ? "filled" : "outlined"}
                  aria-pressed={filterState.onlyWithDemand}
                  sx={{ minHeight: 44 }}
                  onClick={() =>
                    setFilterState((prev) => ({
                      ...prev,
                      onlyWithDemand: !prev.onlyWithDemand,
                    }))
                  }
                />

                {canManageDemand ? (
                  <Chip
                    label="Yalnızca listemdekiler"
                    clickable
                    color={filterState.onlyInMyList ? "primary" : "default"}
                    variant={filterState.onlyInMyList ? "filled" : "outlined"}
                    aria-pressed={filterState.onlyInMyList}
                    sx={{ minHeight: 44 }}
                    onClick={() =>
                      setFilterState((prev) => ({
                        ...prev,
                        onlyInMyList: !prev.onlyInMyList,
                      }))
                    }
                  />
                ) : null}

                {departmentCodes.length > 0 ? (
                  <Chip
                    label="Tümü"
                    clickable
                    color={
                      filterState.department === null ? "primary" : "default"
                    }
                    variant={
                      filterState.department === null ? "filled" : "outlined"
                    }
                    aria-pressed={filterState.department === null}
                    sx={{ minHeight: 44 }}
                    onClick={() =>
                      setFilterState((prev) => ({ ...prev, department: null }))
                    }
                  />
                ) : null}

                {departmentCodes.map((code) => {
                  const selected = filterState.department === code;
                  return (
                    <Chip
                      key={code}
                      label={code}
                      clickable
                      color={selected ? "primary" : "default"}
                      variant={selected ? "filled" : "outlined"}
                      aria-pressed={selected}
                      sx={{ minHeight: 44 }}
                      onClick={() =>
                        setFilterState((prev) => ({
                          ...prev,
                          department: prev.department === code ? null : code,
                        }))
                      }
                    />
                  );
                })}
              </Stack>

              {hasActiveQuickFilter && coursesQuery.hasNextPage ? (
                <Typography variant="caption" color="text.secondary">
                  Hızlı filtreler şu ana kadar yüklenen derslere uygulanır.
                </Typography>
              ) : null}
            </Stack>

            {coursesQuery.isPending ? (
              <Stack
                direction="row"
                spacing={1}
                alignItems="center"
                sx={{ py: 2 }}
              >
                <CircularProgress size={20} />
                <Typography color="text.secondary">
                  Dersler yükleniyor…
                </Typography>
              </Stack>
            ) : coursesQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button
                    color="inherit"
                    size="small"
                    onClick={() => void coursesQuery.refetch()}
                  >
                    Tekrar dene
                  </Button>
                }
              >
                {errorMessage(coursesQuery.error, "Dersler yüklenemedi.")}
              </Alert>
            ) : allCourses.length === 0 ? (
              <Paper variant="outlined" sx={{ p: 3 }}>
                <Typography color="text.secondary">
                  Aramanızla eşleşen ders bulunamadı.
                </Typography>
              </Paper>
            ) : filteredCourses.length === 0 ? (
              <Paper variant="outlined" sx={{ p: 3 }}>
                <Stack spacing={1.5} alignItems="flex-start">
                  <Typography color="text.secondary">
                    Seçilen hızlı filtrelere uyan ders bulunamadı.
                  </Typography>
                  <Button
                    type="button"
                    variant="outlined"
                    onClick={clearQuickFilters}
                  >
                    Filtreleri temizle
                  </Button>
                </Stack>
              </Paper>
            ) : (
              <Stack spacing={1.5}>
                {compact ? (
                  <Paper
                    variant="outlined"
                    component="ul"
                    aria-label="Dersler"
                    sx={{ listStyle: "none", m: 0, p: 0, overflow: "hidden" }}
                  >
                    {filteredCourses.map((course) => (
                      <CourseRow
                        key={course.id}
                        course={course}
                        inMyList={myDemandByCourseId.has(course.id)}
                        detailPath={courseDetailPath(
                          location.pathname,
                          course.id,
                        )}
                        canManageDemand={canManageDemand}
                        isMutating={pendingCourseIds.has(course.id)}
                        onAddDemand={(id) => void handleAddDemand(id)}
                        onRemoveDemand={(id) => void handleRemoveDemand(id)}
                      />
                    ))}
                  </Paper>
                ) : null}
                {compact
                  ? null
                  : filteredCourses.map((course) => (
                      <CourseCard
                        key={course.id}
                        course={course}
                        myDemand={myDemandByCourseId.get(course.id)}
                        detailPath={courseDetailPath(
                          location.pathname,
                          course.id,
                        )}
                        canManageDemand={canManageDemand}
                        isMutating={pendingCourseIds.has(course.id)}
                        onAddDemand={(id) => void handleAddDemand(id)}
                        onRemoveDemand={(id) => void handleRemoveDemand(id)}
                      />
                    ))}

                {coursesQuery.hasNextPage ? (
                  <Button
                    type="button"
                    variant="outlined"
                    fullWidth
                    disabled={coursesQuery.isFetchingNextPage}
                    onClick={() => void coursesQuery.fetchNextPage()}
                  >
                    {coursesQuery.isFetchingNextPage
                      ? "Yükleniyor…"
                      : "Daha fazla yükle"}
                  </Button>
                ) : null}
              </Stack>
            )}
          </Stack>
        ) : isForbiddenError(myDemandsQuery.error) ? (
          <Alert severity="info">
            Bu işlem yalnızca öğrenci hesapları için kullanılabilir.
          </Alert>
        ) : myDemandsQuery.isPending ? (
          <Stack direction="row" spacing={1} alignItems="center" sx={{ py: 2 }}>
            <CircularProgress size={20} />
            <Typography color="text.secondary">Listeniz yükleniyor…</Typography>
          </Stack>
        ) : myDemandsQuery.isError ? (
          <Alert
            severity="error"
            action={
              <Button
                color="inherit"
                size="small"
                onClick={() => void myDemandsQuery.refetch()}
              >
                Tekrar dene
              </Button>
            }
          >
            {errorMessage(
              myDemandsQuery.error,
              "'Almak istiyorum' listeniz yüklenemedi.",
            )}
          </Alert>
        ) : myDemands.length === 0 ? (
          <Paper variant="outlined" sx={{ p: 3 }}>
            <Stack spacing={1.5} alignItems="flex-start">
              <Typography color="text.secondary">
                Henüz &apos;almak istiyorum&apos; listenize ders eklemediniz.
              </Typography>
              <Button
                type="button"
                variant="outlined"
                onClick={() => handleTabChange("all")}
              >
                Derslere göz at
              </Button>
            </Stack>
          </Paper>
        ) : (
          <Stack spacing={1.5}>
            {myDemands.map((item) => (
              <MyDemandCard
                key={item.course_id}
                item={item}
                detailPath={courseDetailPath(location.pathname, item.course_id)}
                isMutating={pendingCourseIds.has(item.course_id)}
                onRemoveDemand={(id) => void handleRemoveDemand(id)}
              />
            ))}

            {myDemandsQuery.hasNextPage ? (
              <Button
                type="button"
                variant="outlined"
                fullWidth
                disabled={myDemandsQuery.isFetchingNextPage}
                onClick={() => void myDemandsQuery.fetchNextPage()}
              >
                {myDemandsQuery.isFetchingNextPage
                  ? "Yükleniyor…"
                  : "Daha fazla yükle"}
              </Button>
            ) : null}
          </Stack>
        )}
      </Stack>
    </Box>
  );
}

export function CatalogPage({ searchDebounceMs = 250 }: CatalogPageProps) {
  return (
    <AuthGate>
      <CatalogContent searchDebounceMs={searchDebounceMs} />
    </AuthGate>
  );
}
