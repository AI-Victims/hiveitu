import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Stack,
  Tab,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import type { InfiniteData, UseInfiniteQueryResult } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";

import {
  type ItemState,
  type QueueItem,
  type UncheckedItem,
  canModerate,
  useDismissItem,
  useMe,
  useQueue,
  useQueueUnchecked,
  useRemoveItem,
  useUnchecked,
} from "../api";
import { QueueFilters } from "../components/QueueFilters";
import { QueueItemCard } from "../components/QueueItemCard";
import { RemoveItemDialog } from "../components/RemoveItemDialog";
import { UncheckedItemCard } from "../components/UncheckedItemCard";
import { wrapText } from "../components/common";
import { FORBIDDEN_MESSAGE, errorMessage, isForbidden } from "../errors";
import { type QueueFilters as Filters, activeFilterCount, appliedFilters, loadFilters, saveFilters } from "../filters";

type Feedback = { severity: "success" | "error"; text: string };
type Notify = (feedback: Feedback) => void;
type StateFilter = ItemState | "all";

const STATE_FILTERS: { value: StateFilter; label: string }[] = [
  { value: "open", label: "Açık" },
  { value: "removed", label: "Kaldırılan" },
  { value: "dismissed", label: "Reddedilen" },
  { value: "all", label: "Tümü" },
];

function Loading() {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: 3 }}>
      <CircularProgress aria-label="Yükleniyor" />
    </Box>
  );
}

/** Ortak liste gövdesi: yükleniyor, yetki/hata, boş liste ve "Daha fazla yükle". */
function PagedList<T extends { id: number }>({
  query,
  empty,
  renderItem,
}: {
  query: UseInfiniteQueryResult<InfiniteData<{ items: T[] }>>;
  empty: string;
  renderItem: (item: T) => ReactNode;
}) {
  if (query.isPending) return <Loading />;
  if (query.isError && !query.data) {
    if (isForbidden(query.error)) return <Alert severity="warning">{FORBIDDEN_MESSAGE}</Alert>;
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" onClick={() => void query.refetch()}>
            Tekrar dene
          </Button>
        }
      >
        {errorMessage(query.error, "Liste yüklenemedi.")}
      </Alert>
    );
  }
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  if (items.length === 0) return <Typography color="text.secondary">{empty}</Typography>;
  return (
    <Stack spacing={2}>
      {items.map((item) => (
        <Box key={item.id}>{renderItem(item)}</Box>
      ))}
      {query.isFetchNextPageError && (
        <Alert severity="error">{errorMessage(query.error, "Sonraki sayfa yüklenemedi.")}</Alert>
      )}
      {query.hasNextPage && (
        <Button
          variant="outlined"
          onClick={() => void query.fetchNextPage()}
          disabled={query.isFetchingNextPage}
          sx={{ alignSelf: "center" }}
        >
          Daha fazla yükle
        </Button>
      )}
    </Stack>
  );
}

function QueueTab({ notify, clearFeedback }: { notify: Notify; clearFeedback: () => void }) {
  const [filter, setFilter] = useState<StateFilter>("open");
  const [filters, setFilters] = useState<Filters>(loadFilters);
  const [toRemove, setToRemove] = useState<QueueItem | null>(null);
  const state = filter === "all" ? null : filter;
  const applied = appliedFilters(filters, state);
  const query = useQueue(state, applied, true);
  const remove = useRemoveItem();
  const dismiss = useDismissItem();
  const isBusy = (id: number) =>
    (remove.isPending && remove.variables === id) || (dismiss.isPending && dismiss.variables === id);

  const onError = (error: unknown) => notify({ severity: "error", text: errorMessage(error, "İşlem yapılamadı.") });

  const changeFilters = (next: Filters) => {
    setFilters(next);
    saveFilters(next);
    clearFeedback();
  };

  const confirmRemove = (item: QueueItem) => {
    setToRemove(null);
    remove.mutate(item.id, {
      onSuccess: () => notify({ severity: "success", text: "İçerik kaldırıldı." }),
      onError,
    });
  };

  const onDismiss = (item: QueueItem) =>
    dismiss.mutate(item.id, {
      onSuccess: () => notify({ severity: "success", text: "Bildirim reddedildi." }),
      onError,
    });

  return (
    <Stack spacing={2}>
      <ToggleButtonGroup
        exclusive
        size="small"
        color="primary"
        value={filter}
        onChange={(_, value: StateFilter | null) => {
          if (!value) return;
          setFilter(value);
          clearFeedback();
        }}
        aria-label="Durum filtresi"
        sx={{ flexWrap: "wrap" }}
      >
        {STATE_FILTERS.map(({ value, label }) => (
          <ToggleButton key={value} value={value} sx={{ minHeight: 44 }}>
            {label}
          </ToggleButton>
        ))}
      </ToggleButtonGroup>
      <QueueFilters filters={filters} state={state} onChange={changeFilters} />
      <PagedList<QueueItem>
        query={query}
        empty={
          activeFilterCount(applied) > 0
            ? "Seçtiğiniz filtrelere uyan öğe yok. Filtreleri değiştirebilir ya da temizleyebilirsiniz."
            : "Bu filtrede öğe yok."
        }
        renderItem={(item) => (
          <QueueItemCard
            item={item}
            busy={isBusy(item.id)}
            onRemove={setToRemove}
            onDismiss={onDismiss}
            onCommunity={(communityId) => changeFilters({ ...filters, communityId })}
          />
        )}
      />
      {toRemove && (
        <RemoveItemDialog item={toRemove} onCancel={() => setToRemove(null)} onConfirm={confirmRemove} />
      )}
    </Stack>
  );
}

function UncheckedTab({ notify }: { notify: Notify }) {
  const query = useUnchecked(true);
  const queue = useQueueUnchecked();
  const onQueue = (item: UncheckedItem) =>
    queue.mutate(item.id, {
      onSuccess: () => notify({ severity: "success", text: "İçerik kuyruğa alındı." }),
      onError: (error) => notify({ severity: "error", text: errorMessage(error, "İşlem yapılamadı.") }),
    });

  return (
    <Stack spacing={2}>
      <Typography variant="body2" color="text.secondary">
        AI'ın kontrol edemediği ve kimsenin bildirmediği içerik; en eski önce. Kuyruğa aldığınız içerik
        için kuyruktan karar verilir.
      </Typography>
      <PagedList<UncheckedItem>
        query={query}
        empty="Kontrol edilemeyen içerik yok."
        renderItem={(item) => <UncheckedItemCard item={item} busy={queue.isPending} onQueue={onQueue} />}
      />
    </Stack>
  );
}

export function ModerationPage() {
  const me = useMe();
  const [tab, setTab] = useState<"queue" | "unchecked">("queue");
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  let body: ReactNode;
  if (me.isPending) body = <Loading />;
  else if (me.isError) body = <Alert severity="error">{errorMessage(me.error, "Kullanıcı bilgileri alınamadı.")}</Alert>;
  else if (!canModerate(me.data)) body = <Alert severity="warning">{FORBIDDEN_MESSAGE}</Alert>;
  else
    body = (
      <>
        <Tabs
          value={tab}
          onChange={(_, value: "queue" | "unchecked") => {
            setTab(value);
            setFeedback(null);
          }}
          variant="scrollable"
          allowScrollButtonsMobile
          aria-label="Moderasyon görünümleri"
        >
          <Tab value="queue" label="Kuyruk" />
          <Tab value="unchecked" label="Kontrol edilemeyenler" />
        </Tabs>
        {feedback && (
          <Alert severity={feedback.severity} onClose={() => setFeedback(null)} sx={wrapText}>
            {feedback.text}
          </Alert>
        )}
        {tab === "queue" ? <QueueTab notify={setFeedback} clearFeedback={() => setFeedback(null)} /> : <UncheckedTab notify={setFeedback} />}
      </>
    );

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <Typography variant="h5" component="h1">
        Moderasyon
      </Typography>
      {body}
    </Stack>
  );
}
