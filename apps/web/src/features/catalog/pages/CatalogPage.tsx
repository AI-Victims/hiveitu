import BookmarkBorder from "@mui/icons-material/BookmarkBorder";
import ClearIcon from "@mui/icons-material/Clear";
import FilterAltOff from "@mui/icons-material/FilterAltOff";
import SearchIcon from "@mui/icons-material/Search";
import SearchOff from "@mui/icons-material/SearchOff";
import {
  Alert,
  Box,
  Button,
  Chip,
  Drawer,
  IconButton,
  InputAdornment,
  Snackbar,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
  type SxProps,
  type Theme,
} from "@mui/material";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent,
  type ReactNode,
} from "react";
import { useLocation, useSearchParams } from "react-router-dom";

import {
  fetchCourseDetail,
  type MyDemand,
  useCourses,
  useCurrentTerm,
  useMyDemands,
  useRemoveDemand,
  useSetDemand,
} from "../api";
import { AuthGate } from "../components/AuthGate";
import { CourseListSkeleton } from "../components/CatalogSkeleton";
import { CourseRow } from "../components/CourseRow";
import { MyDemandCard } from "../components/MyDemandCard";
import { errorMessage, isCatalogUnavailable, isForbiddenError } from "../errors";
import {
  type CourseFilterState,
  INITIAL_FILTER_STATE,
  SEARCH_MAX_LENGTH,
  courseDetailPath,
  filterCourses,
  listDepartmentCodes,
  normalizeSearchText,
} from "../filters";
import { CourseDetailContent } from "./CourseDetailPage";

const RECENT_SEARCHES_KEY = "hiveitu.catalog.recentSearches";
const RECENT_SEARCHES_LIMIT = 3;

export interface CatalogPageProps {
  /** Arama girdisi gecikmesi (ms). Testlerde 0 verilebilir; varsayılan 250 ms. */
  searchDebounceMs?: number;
}

const filterChipSx = (selected: boolean): SxProps<Theme> => ({
  flexShrink: 0,
  minHeight: 36,
  borderRadius: 999,
  fontWeight: 600,
  fontSize: 12.5,
  bgcolor: selected ? "primary.main" : "action.hover",
  color: selected ? "primary.contrastText" : "text.primary",
  "& .MuiChip-label": { px: 1.5 },
  "&:hover": { bgcolor: selected ? "primary.main" : "action.selected" },
});

function isCompactViewport(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(max-width:599.95px)").matches
  );
}

function isDesktopViewport(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(min-width:1200px)").matches
  );
}

function useMediaQueryFlag(query: string): boolean {
  const [matches, setMatches] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    if (typeof media.addEventListener === "function") {
      media.addEventListener("change", update);
      return () => media.removeEventListener("change", update);
    }
    media.addListener(update);
    return () => media.removeListener(update);
  }, [query]);

  return matches;
}

function readRecentSearches(): string[] {
  try {
    const stored = window.localStorage.getItem(RECENT_SEARCHES_KEY);
    if (!stored) return [];
    const parsed: unknown = JSON.parse(stored);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item): item is string => typeof item === "string" && item.trim().length > 0)
      .slice(0, RECENT_SEARCHES_LIMIT);
  } catch {
    return [];
  }
}

function CatalogEmptyState({
  icon,
  message,
  actionLabel,
  onAction,
}: {
  icon: ReactNode;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        gap: 1.5,
        py: 4,
        px: 2,
        borderRadius: 2,
        bgcolor: "action.hover",
      }}
    >
      <Box aria-hidden sx={{ color: "text.secondary", display: "flex" }}>
        {icon}
      </Box>
      <Typography color="text.secondary" sx={{ maxWidth: 360 }}>
        {message}
      </Typography>
      {actionLabel && onAction ? (
        <Button
          type="button"
          variant="outlined"
          onClick={onAction}
          sx={{ minHeight: 44, borderRadius: 2, borderColor: "divider", color: "text.primary" }}
        >
          {actionLabel}
        </Button>
      ) : null}
    </Box>
  );
}

function CatalogContent({ searchDebounceMs = 250 }: CatalogPageProps) {
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab: "all" | "mine" = searchParams.get("tab") === "mine" ? "mine" : "all";

  const [searchInput, setSearchInput] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [filterState, setFilterState] = useState<CourseFilterState>(INITIAL_FILTER_STATE);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [pendingCourseIds, setPendingCourseIds] = useState<Set<number>>(() => new Set());
  const [detailCourseId, setDetailCourseId] = useState<number | null>(null);
  const [selectedDesktopCourseId, setSelectedDesktopCourseId] = useState<number | null>(null);
  const [desktopDetailOpen, setDesktopDetailOpen] = useState(true);
  const [searchFocused, setSearchFocused] = useState(false);
  const [recentSearches, setRecentSearches] = useState<string[]>(readRecentSearches);
  const [toast, setToast] = useState<{
    id: number;
    message: string;
    undo?: () => void;
  } | null>(null);
  const pendingRef = useRef<Set<number>>(new Set());
  const toastIdRef = useRef(0);
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const isDesktop = useMediaQueryFlag("(min-width:1200px)");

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
      return [...codes, filterState.department].sort((a, b) => a.localeCompare(b, "tr"));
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

  const hasSearch = searchInput.length > 0 || debouncedQ.length > 0;

  const catalogUnavailable =
    isCatalogUnavailable(coursesQuery.error) ||
    (activeTab === "mine" && isCatalogUnavailable(myDemandsQuery.error)) ||
    (!coursesQuery.data && isCatalogUnavailable(currentTermQuery.error));

  const activeFilterLabels = useMemo(() => {
    const labels: string[] = [];
    if (filterState.department) labels.push(filterState.department);
    if (filterState.onlyWithDemand) labels.push("Talebi olanlar");
    if (filterState.onlyInMyList) labels.push("Listemdekiler");
    return labels;
  }, [filterState]);

  const desktopCourseId = useMemo(() => {
    if (!isDesktop || activeTab !== "all" || !desktopDetailOpen) return null;
    if (
      selectedDesktopCourseId !== null &&
      filteredCourses.some((course) => course.id === selectedDesktopCourseId)
    ) {
      return selectedDesktopCourseId;
    }
    return filteredCourses[0]?.id ?? null;
  }, [
    activeTab,
    desktopDetailOpen,
    filteredCourses,
    isDesktop,
    selectedDesktopCourseId,
  ]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || document.querySelector('[aria-modal="true"]')) return;
      const target = event.target instanceof HTMLElement ? event.target : null;
      const isEditable =
        target !== null &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable ||
          target.closest('[role="combobox"], [role="listbox"]') !== null);
      const openSearch = () => {
        if (activeTab !== "all") {
          setSearchParams({});
          window.setTimeout(() => searchInputRef.current?.focus(), 0);
          return;
        }
        searchInputRef.current?.focus();
      };

      if ((event.key === "k" || event.key === "K") && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        openSearch();
        return;
      }
      if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey && !isEditable) {
        event.preventDefault();
        openSearch();
        return;
      }
      if (event.key === "Escape") {
        if (detailCourseId !== null) {
          setDetailCourseId(null);
          return;
        }
        if (isDesktop && activeTab === "all" && desktopDetailOpen) {
          setDesktopDetailOpen(false);
          return;
        }
        if (activeTab === "all" && document.activeElement === searchInputRef.current) {
          setSearchInput("");
          setDebouncedQ("");
          setSearchFocused(false);
          searchInputRef.current?.blur();
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [activeTab, detailCourseId, desktopDetailOpen, isDesktop, setSearchParams]);

  function showToast(message: string, undo?: () => void) {
    toastIdRef.current += 1;
    setToast({ id: toastIdRef.current, message, undo });
  }

  function rememberSearch(value: string) {
    const term = value.trim().replace(/\s+/g, " ");
    if (!term) return;
    setRecentSearches((prev) => {
      const next = [
        term,
        ...prev.filter((item) => normalizeSearchText(item) !== normalizeSearchText(term)),
      ].slice(0, RECENT_SEARCHES_LIMIT);
      try {
        window.localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(next));
      } catch {
        // Depolama kapalıysa son aramalar yalnızca bu oturum için tutulur.
      }
      return next;
    });
  }

  function markPending(courseId: number, active: boolean) {
    if (active) {
      pendingRef.current.add(courseId);
    } else {
      pendingRef.current.delete(courseId);
    }
    setPendingCourseIds(new Set(pendingRef.current));
  }

  async function undoAdd(courseId: number) {
    if (pendingRef.current.has(courseId)) return;
    const currentDemand = myDemandByCourseId.get(courseId);
    if (currentDemand && currentDemand.crn !== null) {
      setToast(null);
      showToast("Ders tercihi değiştiği için ekleme geri alınmadı.");
      return;
    }
    setToast(null);
    markPending(courseId, true);
    setMutationError(null);
    try {
      const currentCourse = await fetchCourseDetail(courseId);
      if (!currentCourse.my_demand) {
        showToast("Ders listenizde olmadığı için geri alma yapılmadı.");
        return;
      }
      if (currentCourse.my_demand.crn !== null) {
        showToast("Ders tercihi değiştiği için ekleme geri alınmadı.");
        return;
      }
      await removeDemand.mutateAsync(courseId);
      showToast("Geri alındı.");
    } catch (err) {
      setMutationError(errorMessage(err, "Geri alma işlemi başarısız oldu."));
    } finally {
      markPending(courseId, false);
    }
  }

  async function undoRemove(courseId: number, restoreCrn: string | null) {
    if (pendingRef.current.has(courseId)) return;
    setToast(null);
    markPending(courseId, true);
    setMutationError(null);
    try {
      await setDemand.mutateAsync({ courseId, crn: restoreCrn });
      showToast("Geri alındı.");
    } catch (err) {
      setMutationError(errorMessage(err, "Geri alma işlemi başarısız oldu."));
    } finally {
      markPending(courseId, false);
    }
  }

  async function handleAddDemand(courseId: number) {
    if (pendingRef.current.has(courseId)) return;
    markPending(courseId, true);
    setMutationError(null);
    try {
      await setDemand.mutateAsync({ courseId, crn: null });
      showToast("Ders listenize eklendi.", () => void undoAdd(courseId));
    } catch (err) {
      setMutationError(errorMessage(err, "Ders listenize eklenemedi."));
    } finally {
      markPending(courseId, false);
    }
  }

  async function handleRemoveDemand(courseId: number, restoreCrn: string | null = null) {
    if (pendingRef.current.has(courseId)) return;
    markPending(courseId, true);
    setMutationError(null);
    try {
      await removeDemand.mutateAsync(courseId);
      showToast("Ders listenizden çıkarıldı.", () => void undoRemove(courseId, restoreCrn));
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

  const openCourseDetail =
    (courseId: number) =>
    (event: MouseEvent<HTMLElement>) => {
      if (isCompactViewport()) {
        event.preventDefault();
        setDetailCourseId(courseId);
        return;
      }
      if (isDesktopViewport()) {
        event.preventDefault();
        setSelectedDesktopCourseId(courseId);
        setDesktopDetailOpen(true);
      }
    };

  return (
    <Box sx={{ width: "100%", minWidth: 0 }}>
      <Stack spacing={1.5}>
        <Box
          sx={{
            display: "flex",
            alignItems: "flex-start",
            gap: 1,
            flexWrap: "wrap",
          }}
        >
          <Typography
            component="h1"
            sx={{
              position: "absolute",
              // Sayı değil metin: sx'te `1` = %100 (#410).
              width: "1px",
              height: "1px",
              overflow: "hidden",
              clip: "rect(0 0 0 0)",
              whiteSpace: "nowrap",
            }}
          >
            Dersler
          </Typography>
          <Tabs
            value={activeTab}
            onChange={(_event, value: "all" | "mine") => handleTabChange(value)}
            variant="fullWidth"
            aria-label="Ders kataloğu görünümleri"
            sx={{
              flexGrow: 1,
              minWidth: 200,
              minHeight: 40,
              p: 0.5,
              bgcolor: "action.hover",
              borderRadius: 2,
              "& .MuiTabs-indicator": { display: "none" },
              "& .MuiTabs-flexContainer": { gap: 0.5 },
            }}
          >
            <Tab
              value="all"
              label="Tüm Dersler"
              sx={{
                minHeight: 36,
                py: 0.5,
                borderRadius: 1.5,
                "&.Mui-selected": { color: "primary.main", bgcolor: "background.default" },
              }}
            />
            <Tab
              value="mine"
              label={`Listem (${myDemandIds.size})`}
              sx={{
                minHeight: 36,
                py: 0.5,
                borderRadius: 1.5,
                "&.Mui-selected": { color: "primary.main", bgcolor: "background.default" },
              }}
            />
          </Tabs>
          {currentTermQuery.data ? (
            <Typography
              variant="body2"
              sx={{
                color: "text.secondary",
                fontWeight: 600,
                fontSize: 13,
                lineHeight: 1.2,
                whiteSpace: "nowrap",
              }}
            >
              {currentTermQuery.data.name}
            </Typography>
          ) : null}
        </Box>

        {mutationError ? (
          <Alert severity="error" onClose={() => setMutationError(null)}>
            {mutationError}
          </Alert>
        ) : null}

        <Box
          sx={{
            display: "grid",
            gridTemplateColumns:
              isDesktop && activeTab === "all" && desktopDetailOpen
                ? "minmax(0, 1fr) minmax(280px, 340px)"
                : "minmax(0, 1fr)",
            gap: 2,
            alignItems: "start",
          }}
        >
          <Box sx={{ minWidth: 0 }}>
        {catalogUnavailable ? (
          <Box sx={{ p: 2, borderRadius: 2, bgcolor: "action.hover" }}>
            <Stack spacing={1}>
              <Alert severity="info">
                Bu dönemin ders listesi henüz yüklenmedi.
              </Alert>
              <Typography variant="body2" color="text.secondary">
                Yönetici güncel dönemin ders listesini yüklediğinde dersler burada
                görünecektir.
              </Typography>
            </Stack>
          </Box>
        ) : activeTab === "all" ? (
          <Stack spacing={1.5}>
            <TextField
              placeholder="Ders kodu veya adı ara"
              value={searchInput}
              onChange={(event) => handleSearchChange(event.target.value)}
              fullWidth
              variant="filled"
              slotProps={{
                htmlInput: {
                  ref: searchInputRef,
                  maxLength: SEARCH_MAX_LENGTH,
                  "aria-label": "Ders kodu veya adı ara",
                  onFocus: () => setSearchFocused(true),
                  onBlur: () => {
                    setSearchFocused(false);
                    if (searchInputRef.current?.value.trim()) {
                      rememberSearch(searchInputRef.current.value);
                    }
                  },
                  onKeyDown: (event: ReactKeyboardEvent<HTMLInputElement>) => {
                    if (event.key === "Enter") {
                      rememberSearch(event.currentTarget.value);
                    }
                  },
                },
                input: {
                  disableUnderline: true,
                  startAdornment: (
                    <InputAdornment
                      position="start"
                      sx={{
                        alignSelf: "center",
                        height: 24,
                        maxHeight: "none",
                        mt: "0 !important",
                        mb: "0 !important",
                        color: "text.secondary",
                      }}
                    >
                      <SearchIcon fontSize="small" sx={{ display: "block" }} />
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
                  ) : (
                    <InputAdornment
                      position="end"
                      sx={{ display: { xs: "none", md: "flex" } }}
                    >
                      <Box
                        component="kbd"
                        sx={{
                          fontFamily: "inherit",
                          fontSize: 11,
                          lineHeight: 1.2,
                          color: "text.secondary",
                          px: 0.75,
                          py: 0.25,
                          borderRadius: 0.75,
                          bgcolor: "action.hover",
                          border: "1px solid",
                          borderColor: "divider",
                        }}
                      >
                        /
                      </Box>
                    </InputAdornment>
                  ),
                },
              }}
              sx={{
                "& .MuiFilledInput-root": {
                  bgcolor: "action.hover",
                  borderRadius: 2,
                  pt: 0.5,
                  pb: 0.5,
                  "&:before, &:after": { display: "none" },
                  "&:hover:not(.Mui-disabled):before": { borderBottom: 0 },
                  "&.Mui-focused": { bgcolor: "action.selected" },
                },
                "& .MuiFilledInput-input": { py: 1.25 },
              }}
            />

            {searchFocused && searchInput.length === 0 && recentSearches.length > 0 ? (
              <Stack
                direction="row"
                spacing={1}
                useFlexGap
                flexWrap="wrap"
                role="group"
                aria-label="Son aramalar"
              >
                {recentSearches.map((term) => (
                  <Chip
                    key={term}
                    label={term}
                    size="small"
                    clickable
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => {
                      handleSearchChange(term);
                      rememberSearch(term);
                      searchInputRef.current?.focus();
                    }}
                    sx={{
                      minHeight: 32,
                      borderRadius: 999,
                      bgcolor: "action.hover",
                      fontSize: 12,
                      "& .MuiChip-label": { px: 1.25 },
                      "&:hover": { bgcolor: "action.selected" },
                    }}
                  />
                ))}
              </Stack>
            ) : null}

            <Stack spacing={1}>
              <Box
                role="group"
                aria-label="Hızlı filtreler"
                sx={{
                  display: "flex",
                  flexWrap: "nowrap",
                  alignItems: "center",
                  gap: 1,
                  minWidth: 0,
                }}
              >
                {hasActiveQuickFilter ? (
                  <Stack direction="row" spacing={0.5} alignItems="center" sx={{ flexShrink: 0 }}>
                    <Chip
                      label={`Aktif: ${activeFilterLabels.join(" · ")}`}
                      size="small"
                      sx={{
                        flexShrink: 0,
                        minHeight: 32,
                        borderRadius: 999,
                        fontWeight: 600,
                        fontSize: 12,
                        bgcolor: "action.selected",
                        color: "primary.main",
                        "& .MuiChip-label": { px: 1.25 },
                      }}
                    />
                    <Button
                      type="button"
                      size="small"
                      onClick={clearQuickFilters}
                      sx={{
                        minHeight: 36,
                        borderRadius: 1.5,
                        px: 1,
                        fontSize: 12,
                        fontWeight: 600,
                        color: "primary.main",
                      }}
                    >
                      Temizle
                    </Button>
                  </Stack>
                ) : null}

                <Box
                  sx={{
                    display: "flex",
                    flexWrap: "nowrap",
                    alignItems: "center",
                    gap: 1,
                    overflowX: "auto",
                    flexGrow: 1,
                    minWidth: 0,
                    pb: 0.5,
                    scrollbarWidth: "none",
                    "&::-webkit-scrollbar": { display: "none" },
                  }}
                >
                  <Chip
                    label="Yalnızca talebi olanlar"
                    clickable
                    variant="filled"
                    aria-pressed={filterState.onlyWithDemand}
                    sx={filterChipSx(filterState.onlyWithDemand)}
                    onClick={() =>
                      setFilterState((prev) => ({
                        ...prev,
                        onlyWithDemand: !prev.onlyWithDemand,
                      }))
                    }
                  />

                  {departmentCodes.length > 0 ? (
                    <Chip
                      label="Tümü"
                      clickable
                      variant="filled"
                      aria-pressed={filterState.department === null}
                      sx={filterChipSx(filterState.department === null)}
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
                        variant="filled"
                        aria-pressed={selected}
                        sx={filterChipSx(selected)}
                        onClick={() =>
                          setFilterState((prev) => ({
                            ...prev,
                            department: prev.department === code ? null : code,
                          }))
                        }
                      />
                    );
                  })}
                </Box>
              </Box>

              {hasActiveQuickFilter && coursesQuery.hasNextPage ? (
                <Typography variant="caption" color="text.secondary">
                  Hızlı filtreler şu ana kadar yüklenen derslere uygulanır.
                </Typography>
              ) : null}
            </Stack>

            {coursesQuery.isPending ? (
              <CourseListSkeleton />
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
              <CatalogEmptyState
                icon={<SearchOff aria-hidden sx={{ fontSize: 32 }} />}
                message="Aramanızla eşleşen ders bulunamadı."
                actionLabel={
                  hasSearch
                    ? "Aramayı temizle"
                    : hasActiveQuickFilter
                      ? "Filtreleri temizle"
                      : undefined
                }
                onAction={
                  hasSearch
                    ? handleClearSearch
                    : hasActiveQuickFilter
                      ? clearQuickFilters
                      : undefined
                }
              />
            ) : filteredCourses.length === 0 ? (
              <CatalogEmptyState
                icon={<FilterAltOff aria-hidden sx={{ fontSize: 32 }} />}
                message={
                  hasSearch && hasActiveQuickFilter
                    ? "Aramanız ve seçilen filtrelere uyan ders bulunamadı."
                    : hasSearch
                      ? "Aramanızla eşleşen ders bulunamadı."
                      : "Seçilen hızlı filtrelere uyan ders bulunamadı."
                }
                actionLabel={
                  hasActiveQuickFilter ? "Filtreleri temizle" : "Aramayı temizle"
                }
                onAction={hasActiveQuickFilter ? clearQuickFilters : handleClearSearch}
              />
            ) : (
              <Stack spacing={1}>
                <Box
                  component="ul"
                  aria-label="Dersler"
                  sx={{
                    listStyle: "none",
                    m: 0,
                    p: 0,
                    display: "flex",
                    flexDirection: "column",
                    gap: 1,
                  }}
                >
                  {filteredCourses.map((course) => (
                    <CourseRow
                      key={course.id}
                      course={course}
                      inMyList={myDemandByCourseId.has(course.id)}
                      detailPath={courseDetailPath(location.pathname, course.id)}
                      canManageDemand={canManageDemand}
                      isMutating={pendingCourseIds.has(course.id)}
                      onAddDemand={(id) => void handleAddDemand(id)}
                      onRemoveDemand={(id) => void handleRemoveDemand(id)}
                      onOpen={openCourseDetail(course.id)}
                    />
                  ))}
                </Box>

                {coursesQuery.hasNextPage ? (
                  <Button
                    type="button"
                    variant="outlined"
                    fullWidth
                    disabled={coursesQuery.isFetchingNextPage}
                    onClick={() => void coursesQuery.fetchNextPage()}
                    sx={{
                      minHeight: 44,
                      borderRadius: 2,
                      borderColor: "divider",
                      color: "text.primary",
                    }}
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
          <CourseListSkeleton count={2} />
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
          <CatalogEmptyState
            icon={<BookmarkBorder aria-hidden sx={{ fontSize: 32 }} />}
            message="Henüz 'almak istiyorum' listenize ders eklemediniz."
            actionLabel="Derslere göz at"
            onAction={() => handleTabChange("all")}
          />
        ) : (
          <Stack spacing={1}>
            <Box
              component="ul"
              aria-label="Listemdeki dersler"
              sx={{
                listStyle: "none",
                m: 0,
                p: 0,
                display: "flex",
                flexDirection: "column",
                gap: 1,
              }}
            >
              {myDemands.map((item) => (
                <MyDemandCard
                  key={item.course_id}
                  item={item}
                  detailPath={courseDetailPath(location.pathname, item.course_id)}
                  isMutating={pendingCourseIds.has(item.course_id)}
                  onRemoveDemand={(id, restoreCrn) =>
                    void handleRemoveDemand(id, restoreCrn ?? null)
                  }
                  onOpen={openCourseDetail(item.course_id)}
                />
              ))}
            </Box>

            {myDemandsQuery.hasNextPage ? (
              <Button
                type="button"
                variant="outlined"
                fullWidth
                disabled={myDemandsQuery.isFetchingNextPage}
                onClick={() => void myDemandsQuery.fetchNextPage()}
                sx={{
                  minHeight: 44,
                  borderRadius: 2,
                  borderColor: "divider",
                  color: "text.primary",
                }}
              >
                {myDemandsQuery.isFetchingNextPage
                  ? "Yükleniyor…"
                  : "Daha fazla yükle"}
              </Button>
            ) : null}
          </Stack>
        )}
          </Box>

          {isDesktop && activeTab === "all" && desktopDetailOpen ? (
            <Box
              component="aside"
              aria-label="Ders detayı"
              sx={{ position: "sticky", top: 16, minWidth: 0 }}
            >
              <Box sx={{ borderRadius: 2, bgcolor: "action.hover", p: 1.75 }}>
                {desktopCourseId !== null ? (
                  <CourseDetailContent
                    courseIdOverride={desktopCourseId}
                    onBack={() => setDesktopDetailOpen(false)}
                    onDemandChange={() => setToast(null)}
                  />
                ) : (
                  <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>
                    Ayrıntıları görmek için bir ders seçin.
                  </Typography>
                )}
              </Box>
            </Box>
          ) : null}
        </Box>
      </Stack>

      <Drawer
        anchor="bottom"
        open={detailCourseId !== null}
        onClose={() => setDetailCourseId(null)}
        slotProps={{
          paper: {
            sx: {
              width: "100%",
              maxWidth: { sm: 560 },
              mx: "auto",
              maxHeight: "88dvh",
              overflow: "hidden",
              borderRadius: "16px 16px 0 0",
              borderTop: 1,
              borderColor: "divider",
              bgcolor: "background.default",
              backgroundImage: "none",
            },
          },
        }}
      >
        {detailCourseId !== null ? (
          <Box sx={{ maxHeight: "88dvh", overflowY: "auto", px: 2, py: 1.5 }}>
            <CourseDetailContent
              courseIdOverride={detailCourseId}
              onClose={() => setDetailCourseId(null)}
              onDemandChange={() => setToast(null)}
            />
          </Box>
        ) : null}
      </Drawer>

      <Snackbar
        key={toast?.id}
        open={toast !== null}
        autoHideDuration={4000}
        onClose={(_event, reason) => {
          if (reason === "clickaway") return;
          setToast(null);
        }}
        message={toast?.message ?? ""}
        action={
          toast?.undo ? (
            <Button
              color="inherit"
              size="small"
              onClick={() => {
                const undo = toast?.undo;
                setToast(null);
                undo?.();
              }}
            >
              Geri al
            </Button>
          ) : undefined
        }
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
        sx={{ bottom: { xs: 72, sm: 24 } }}
      />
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
